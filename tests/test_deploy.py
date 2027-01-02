import gzip
import os
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path

import pytest
from hub import Hub, pack
from sqlalchemy import select, update

from eavekit_deploy import service, shelf, store

HERE = Path(__file__).parent


class Place:
    """后台、假的 GitHub 和假的服务器放在一起。"""

    def __init__(self, kit, site, client, hub, folder):
        self.kit, self.site, self.client, self.hub, self.folder = kit, site, client, hub, folder
        for name in ("out", "status", "www"):
            (folder / name).mkdir()
        if os.getuid() == 0:  # 真的服务器上也是这样：脚本是 root，条子是后台的账号写的
            os.chown(folder / "out", 10001, 10001)
        site.stored |= {"deploy_out": str(folder / "out"), "deploy_status": str(folder / "status"), "deploy_auto": False}
        kit.provide("github", hub)
        self.deploy = kit.plugins[0].deploy

    def server(self):
        line = [HERE.parent / "eavekit_deploy/asked.sh", *(self.folder / x for x in ("out", "status", "www")), HERE / "switch.sh"]
        done = subprocess.run(line, env=os.environ | {"SITE": str(self.folder / "www")}, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr

    def look(self):
        return self.client.get("/deploy").json()

    def up(self, commit):
        return self.client.post("/deploy/up", json={"commit": commit})

    def round(self):
        self.deploy.work()
        self.server()
        self.deploy.work()
        return self.look()

    def page(self):
        return (self.folder / "www/now/index.html").read_text()

    def older(self, minutes):
        with self.site.session() as db:
            db.execute(update(store.job).values(at=store.job.c.at - minutes * 60_000))
            db.commit()


@pytest.fixture
def place(kit, site, client):
    hub = Hub()
    kit.plugins[0].after = {}  # 点了马上去做的那一次关掉，由测试说什么时候做
    with tempfile.TemporaryDirectory() as folder:  # 不用 tmp_path，它只有 root 进得去
        os.chmod(folder, 0o755)
        yield Place(kit, site, client, hub, Path(folder))
    hub.close()


def test_up_and_back(place):
    a, b = place.hub.add("a", "第一版"), place.hub.add("b", "第二版")
    place.deploy.work()
    assert [x["title"] for x in place.look()["builds"]] == ["第二版", "第一版"]
    assert place.up(a).json()["job"]["state"] == "fetch"
    got = place.round()
    assert place.page() == "a" and got["job"]["state"] == "done" and got["online"]["commit"] == a
    place.up(b)
    assert place.round()["online"]["title"] == "第二版" and place.page() == "b"
    assert place.client.post("/deploy/back").status_code == 200
    got = place.round()
    assert place.page() == "a" and got["online"]["commit"] == a and got["job"]["what"] == "back"
    place.client.post("/deploy/back")
    got = place.round()
    assert got["job"]["state"] == "failed" and "没有更早的" in got["job"]["text"] and place.page() == "a"
    assert list((place.folder / "out").iterdir()) == []


def test_starts_right_after_the_click(place):
    """点了上线，不等定时任务就开始下载。"""
    a = place.hub.add("a")
    place.deploy.work()
    del place.kit.plugins[0].after  # 放回真的那一份
    assert place.up(a).status_code == 200
    until = time.monotonic() + 10
    while (state := place.look()["job"]["state"]) == "fetch" and time.monotonic() < until:
        time.sleep(0.05)
    assert state == "asked"


def test_token_stays_with_github(place):
    a = place.hub.add("a")
    place.up(a)
    place.deploy.work()
    place.up(a)
    place.deploy.work()
    assert [who for _, who in place.hub.asked] == ["Bearer secret-token", None]


def test_one_at_a_time(place):
    a = place.hub.add("a")
    place.deploy.work()
    assert place.up(a).status_code == 200
    assert place.up(a).status_code == 409 and place.client.post("/deploy/back").status_code == 409


def test_wrong_bytes_never_reach_the_server(place):
    a = place.hub.add("a", digest="sha256:" + "0" * 64)
    place.deploy.work()
    place.up(a)
    for _ in range(3):
        place.deploy.work()
    job = place.look()["job"]
    assert job["state"] == "failed" and "不一致" in job["text"]
    assert not list((place.folder / "out").iterdir())
    with place.site.session() as db:
        assert "不一致" in place.kit.plugins[0].checks(db)["deploy job"]


def test_broken_download_tries_again(place):
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    place.hub.cut = True
    place.deploy.work()
    assert place.look()["job"]["state"] == "fetch"
    place.hub.cut = False
    assert place.round()["job"]["state"] == "done"


def test_bad_package_changes_nothing(place):
    a, b = place.hub.add("a"), place.hub.add("b", body=pack("坏", names=("index.html",)))
    place.deploy.work()
    place.up(a)
    place.round()
    place.up(b)
    got = place.round()
    assert got["job"]["state"] == "failed" and "不完整" in got["job"]["text"] and got["online"]["commit"] == a and place.page() == "a"


def test_server_never_comes(place):
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    place.deploy.work()
    place.older(11)
    place.deploy.work()
    assert place.look()["job"]["state"] == "failed" and not (place.folder / "out/ask").exists()
    place.server()  # 收回了，后来也不会再换
    assert not (place.folder / "www/now").exists()


def test_taken_but_no_answer(place):
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    place.deploy.work()
    (place.folder / "out/ask").unlink()
    place.older(11)
    place.deploy.work()
    assert place.look()["job"]["state"] == "asked"  # 可能正在换，不能说没成
    place.older(60)
    place.deploy.work()
    assert "未返回结果" in place.look()["job"]["text"]


def test_auto(place):
    a = place.hub.add("a")
    place.site.stored["deploy_auto"] = True
    place.deploy.work()
    place.round()
    assert place.page() == "a"
    b = place.hub.add("b")
    place.deploy.work()
    place.round()
    assert place.look()["online"]["commit"] == b
    place.client.post("/deploy/back")
    place.round()
    place.round()
    assert place.look()["online"]["commit"] == a and place.page() == "a"  # 退回了不会又自动换上


def test_changed_on_the_server(place):
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    place.round()
    subprocess.run([HERE / "switch.sh", "up"], input=pack("手"), env=os.environ | {"SITE": str(place.folder / "www")}, check=True)
    place.server()
    online = place.look()["online"]
    assert online["commit"] == "" and online["place"].startswith("all/")


@pytest.mark.parametrize("note", [
    "up aaaaaaaaaaaa ../../etc/passwd", "up aaaaaaaaaaaa $(touch hacked).tar.gz", "rm aaaaaaaaaaaa -", "up", "", "up ../../../../x a.tar.gz", "* * *",
])
def test_server_does_not_trust_the_note(place, note):
    (place.folder / "out/ask").write_text(note + "\n")
    place.server()
    assert not (place.folder / "www/now").exists() and not list(place.folder.rglob("hacked"))
    assert sorted(p.name for p in (place.folder / "status").iterdir() if p.name != ".lock") in ([], ["answer"])


def leave(place, body: bytes):
    """后台被拿下了，自己塞一个包。"""
    file = place.folder / "out" / f"{'c' * 40}.tar.gz"
    file.write_bytes(body)
    (place.folder / "out/ask").write_text(f"up aaaaaaaaaaaa {file.name}\n")
    place.server()
    assert not (place.folder / "www/now").exists()
    return (place.folder / "status/answer").read_text()


@pytest.mark.parametrize("wrong", [
    {"type": tarfile.SYMTYPE, "linkname": "/etc/passwd"}, {"type": tarfile.LNKTYPE, "linkname": "index.html"}, {"type": tarfile.FIFOTYPE}, {"mode": 0o4755}, {"mode": 0o2755},
])
def test_server_does_not_trust_the_package(place, wrong):
    assert "不允许的文件" in leave(place, pack(extra=wrong))


@pytest.mark.parametrize("who", ["u", "u x", "1 2 3"])
def test_unpacked_too_big(place, who):
    """压着只有一两兆，解开 1.6 GB。用户名带空格也骗不过去。"""
    it = tarfile.TarInfo("./big")
    it.uname = it.gname = who
    piece = gzip.compress(bytes(10 << 20))
    it.size = 160 * (10 << 20)
    body = gzip.compress(it.tobuf(tarfile.GNU_FORMAT)) + piece * 160 + gzip.compress(bytes(1024))
    assert len(body) < 3e6 and "不允许的文件" in leave(place, body)


def test_not_a_package(place):
    assert "无法打开" in leave(place, b"no" * 100)


def test_package_is_a_link(place):
    """换成指向别的文件的链接，用后台的身份读不到。"""
    if os.getuid():
        pytest.skip("要 root 才测得出")
    secret = place.folder / "secret"
    secret.write_bytes(pack("偷"))
    secret.chmod(0o600)
    (place.folder / "out" / f"{'c' * 40}.tar.gz").symlink_to(secret)
    (place.folder / "out/ask").write_text(f"up aaaaaaaaaaaa {'c' * 40}.tar.gz\n")
    place.server()
    assert not (place.folder / "www/now").exists()


def test_taken_back_just_in_time(place):
    """后台收回了条子，脚本就拿不到，什么都不换。"""
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    place.deploy.work()
    assert place.deploy._take_back()
    place.server()
    assert not (place.folder / "www/now").exists() and not (place.folder / "status/answer").exists()


def test_two_programs_leave_one_note(place):
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    it = place.deploy._current("fetch")
    assert place.deploy._mark(it, state="asked") and not place.deploy._mark(it, state="asked")


def test_needs_a_fresh_check(place):
    assert place.client.post("/deploy/back", headers={"x-old": "1"}).status_code == 428


def test_too_slow(place, monkeypatch):
    monkeypatch.setattr(shelf, "LONG", -1)
    a = place.hub.add("a")
    place.deploy.work()
    place.up(a)
    place.deploy.work()
    assert "下载超时" in place.look()["job"]["text"] and not list((place.folder / "out").iterdir())


def test_not_set_up(place):
    place.site.stored["deploy_out"] = ""
    assert place.look()["on"] is False and place.client.post("/deploy/back").status_code == 422
    place.deploy.work()


def test_hub_is_down(place):
    place.hub.down = True
    place.deploy.work()
    assert place.look()["trouble"] == "连不上 GitHub" and place.look()["builds"] is None
    assert place.up("a" * 40).status_code == 404 and place.up("../x").status_code == 422


def test_listed_skips_other_releases(place):
    place.hub.add("a", state="starter")
    place.hub.releases.append({"tag_name": "v1.0", "name": "别的", "draft": False, "assets": []})
    assert service.listed(place.hub.releases) == []


def test_needs_permission(place):
    assert place.client.get("/deploy", headers={"x-can": ""}).status_code == 403
    with place.site.session() as db:
        assert db.execute(select(store.job)).all() == []


def test_in_english(place):
    """存的是中文，英文放在旁边。服务器脚本写回来的几句也认得。"""
    place.site.languages = ("zh-CN", "en")
    def said():
        return [place.client.get("/deploy", headers={"accept-language": x}).json()["job"]["text"] for x in ("zh-CN", "en")]
    a = place.hub.add("a", digest="sha256:" + "0" * 64)
    place.deploy.work()
    place.up(a)
    for _ in range(3):
        place.deploy.work()
    assert said() == ["下载的文件与仓库不一致", "The downloaded file doesn't match the repository"]
    with place.site.session() as db:
        found = place.kit.plugins[0].checks(db)["deploy job"]
    assert found.to("en") == "Couldn't deploy the site: The downloaded file doesn't match the repository"
    b = place.hub.add("b", body=b"not a package")
    place.deploy.work()
    place.up(b)
    place.round()
    assert said() == ["无法打开安装包，文件可能已损坏", "Couldn't open the package. The file may be damaged"]
