"""上线的每一步。网页进程碰不到网站的文件夹：这里只下载、核对、留条子，换由服务器上的 asked.sh 做，再把结果写回来。"""

import logging
import os
import secrets
import threading
import time
from pathlib import Path

from eavekit import Refuse
from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError

from .shelf import Build, Stuck, fetch, listed
from .store import job
from .text import T, again, told

log = logging.getLogger("eavekit.deploy")
TRIES = 3
# asked.sh 会写回来的几句，认出来才能换语言。别的原样显示
SERVER = {str(x): x for x in (T("server.bad"), T("server.read"), T("server.large"), T("server.open"), T("server.unsafe"))}
LONG = 10 * 60_000  # 留了条子，这么久没人理就算没成


def now_ms() -> int:
    return int(time.time() * 1000)


def why(e: Exception, other: str) -> str:
    """给人看的原因。GitHub 那边抛的是发布插件自己的错，文字也能给人看。"""
    if isinstance(e, Stuck) or hasattr(e, "status"):
        return getattr(e, "why", "") or next((x for x in e.args if isinstance(x, str)), "") or str(e)
    return other


def short(text: str) -> dict:
    """存的是中文，其他语言放在旁边。截过的只剩中文。"""
    text = text if len(text) <= 300 else text[:300]
    return {"text": text, "said": told(text)}


class Deploy:
    def __init__(self, kit):
        self.kit, self.one = kit, threading.Lock()
        self.builds: list[Build] | None = None  # 只在内存里，重启后重新看
        self.trouble = ""

    # ---------- 设置和文件夹 ----------
    @property
    def out(self) -> Path:
        """放包和条子的，能写。"""
        return Path(self.kit.host.setting("deploy_out"))

    @property
    def on(self) -> bool:
        return bool(self.kit.host.setting("deploy_out") and self.kit.host.setting("deploy_status"))

    def _said(self, name: str) -> str:
        """服务器写回来的，只读。"""
        try:
            return (Path(self.kit.host.setting("deploy_status")) / name).read_text("utf-8", "replace")[:1000].strip()
        except OSError:
            return ""

    # ---------- 页面上的 ----------
    def look(self, db) -> dict:
        place, last = self._said("now"), db.execute(select(job).order_by(job.c.at.desc()).limit(1)).first()
        here = db.execute(select(job).where(job.c.place == place, job.c.what == "up").order_by(job.c.at.desc()).limit(1)).first() if place else None
        return {
            "on": self.on, "trouble": self.trouble, "auto": self.kit.host.setting("deploy_auto"),
            "online": {"place": place, "commit": here.commit if here else "", "title": here.title if here else "", "at": here.ended if here else None},
            "builds": None if self.builds is None else [{"commit": b.commit, "title": b.title, "at": b.at, "size": b.size} for b in self.builds],
            "job": last and {"id": last.id, "what": last.what, "commit": last.commit, "title": last.title, "state": last.state, "text": again(last.text, last.said), "at": last.at},
        }

    def start(self, db, what: str, commit: str = "") -> str:
        """记下要做的，不提交。已经有一件在做就不让。"""
        if not self.on:
            raise Refuse(T("off"), 422)
        title = ""
        if what == "up":
            build = next((b for b in self.builds or () if b.commit == commit), None)
            if not build:
                raise Refuse(T("gone"), 404)
            title = build.title
        jid = secrets.token_hex(6)
        try:
            with db.begin_nested():
                db.execute(insert(job).values(id=jid, what=what, commit=commit, title=title, state="fetch", text="", place="", tries=0, at=now_ms(), turn=1))
        except IntegrityError:
            raise Refuse(T("busy"), 409) from None
        return jid

    # ---------- 后台做的 ----------
    def work(self) -> None:
        """有件事没做完就往下做一步，没有就看看有没有新做好的。每一步自己提交，断了下次接着做。"""
        if not self.on or not self.one.acquire(blocking=False):
            return
        try:
            self._collect()
            self._fetch()
            self._refresh()
        finally:
            self.one.release()

    def _current(self, state: str):
        with self.kit.host.background() as db:
            return db.execute(select(job).where(job.c.turn == 1, job.c.state == state)).first()

    def _mark(self, it, **values) -> bool:
        """只有它还在原来那一步才改，返回改到没有。"""
        if values.get("state") in ("done", "failed"):
            values |= {"ended": now_ms(), "turn": None}
        with self.kit.host.background() as db:
            got = db.execute(update(job).where(job.c.id == it.id, job.c.state == it.state).values(**values)).rowcount
            db.commit()
        return got == 1

    def _collect(self) -> None:
        if not (it := self._current("asked")):
            return
        head, _, text = self._said("answer").partition("\n")
        if head.split(" ")[0] == it.id:
            good = head == f"{it.id} ok"
            self._mark(it, state="done" if good else "failed", **short(SERVER.get(text, text) or ("" if good else T("switch"))), place=self._said("now")[:200] if good else "")
            self._clear()
        elif it.at < now_ms() - LONG and self._take_back():
            self._mark(it, state="failed", **short(T("idle")))
            self._clear()
        elif it.at < now_ms() - 6 * LONG:  # 条子拿走了却一直没回话
            self._mark(it, state="failed", **short(T("silent")))
            self._clear()

    def _take_back(self) -> bool:
        """收回条子。已经被拿走的收不回来，那就接着等结果，不能说没成又忽然换了。"""
        try:
            (self.out / "ask").unlink()
        except FileNotFoundError:
            return False
        return True

    def _clear(self) -> None:
        for old in (*self.out.glob("*.tar.gz"), self.out / "taken"):
            old.unlink(missing_ok=True)

    def _fetch(self) -> None:
        if not (it := self._current("fetch")):
            return
        file = "-"
        try:
            if it.what == "up":
                if self.builds is None:
                    self._refresh()
                build = next((b for b in self.builds or () if b.commit == it.commit), None)
                if not build:
                    raise Stuck(T("removed"))
                file = fetch(self._github(), build, self.out)
            # 先记下再留条子：反过来的话，断在中间会再留一次，网站就被换两遍
            if not self._mark(it, state="asked", text="", said=None, at=now_ms()):
                return
            part = self.out / "ask.part"
            part.write_text(f"{it.what} {it.id} {file}\n", "utf-8")
            os.replace(part, self.out / "ask")
        except Exception as e:
            log.warning("网站上线失败：%s", type(e).__name__)
            text = why(e, T("write") if isinstance(e, OSError) else T("error"))
            now = self._current("asked") or it  # 已经记成留了条子、却没放进去
            self._mark(now, tries=it.tries + 1, **short(text), state="failed" if it.tries + 1 >= TRIES else "fetch")

    def _github(self):
        if not (github := self.kit.service("github")):
            raise Stuck(T("github"))
        return github

    def _refresh(self) -> None:
        try:
            self.builds, self.trouble = listed(self._github().call("GET", "/releases?per_page=30")), ""
        except Exception as e:
            self.trouble = why(e, T("read"))
            log.warning("没看到新做好的包：%s", type(e).__name__)
            return
        if self.builds and self.kit.host.setting("deploy_auto"):
            self._auto(self.builds[0])

    def _auto(self, newest: Build) -> None:
        """自动换上最新的。换过、退回过、没成过的不再自动换，不然刚退回又被换上去。"""
        with self.kit.host.background() as db:
            if db.scalar(select(job.c.id).where(job.c.commit == newest.commit).limit(1)):
                return
            # 退回以后，比退回更早做好的也不自动换
            back = db.scalar(select(job.c.at).where(job.c.what == "back").order_by(job.c.at.desc()).limit(1))
            if back and newest.at < back:
                return
            try:
                self.start(db, "up", newest.commit)
            except Refuse:
                return
            self.kit.host.audit(db, None, "deploy.up", newest.commit[:7], newest.title)
            db.commit()

    def checks(self, db) -> dict[str, str]:
        last = db.execute(select(job).where(job.c.ended.is_not(None)).order_by(job.c.at.desc()).limit(1)).first()
        found = {"deploy job": T("check.job", what=last.what, text=again(last.text, last.said))} if last and last.state == "failed" else {}
        return found | ({"deploy shelf": T("check.shelf", text=self.trouble)} if self.trouble else {})
