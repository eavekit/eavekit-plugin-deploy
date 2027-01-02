"""做好的网站放在仓库的 Releases 里，这里看有哪些，下载并核对。"""

import hashlib
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from .text import T

TAG = re.compile(r"site-([0-9a-f]{40})")
FILE = "site.tar.gz"
MOST = 300_000_000  # 再大就不下了，asked.sh 里也有一个
LONG = 600  # 最多下这么多秒


class Stuck(Exception):
    """没成，文字直接给人看，不含地址和令牌。"""


@dataclass(frozen=True)
class Build:
    commit: str
    title: str
    at: int
    size: int
    asset: int
    digest: str


def listed(releases: list[dict]) -> list[Build]:
    """新的在前。没传完的、不是网站的不要。"""
    out = []
    for r in releases:
        tag, file = TAG.fullmatch(r["tag_name"]), next((a for a in r["assets"] if a["name"] == FILE and a["state"] == "uploaded"), None)
        if tag and file and not r["draft"]:
            at = int(datetime.fromisoformat(file["created_at"]).timestamp() * 1000)
            out.append(Build(tag[1], (r["name"] or tag[1][:7])[:200], at, file["size"], file["id"], file.get("digest") or ""))
    return sorted(out, key=lambda b: -b.at)


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None  # 跳转自己处理：文件在别的域名，不能把令牌带过去


def _open(github, asset: int):
    stay, url = urllib.request.build_opener(_Stay), f"{github.api}/repos/{github.repo}/releases/assets/{asset}"
    head = {"Authorization": f"Bearer {github.token()}", "Accept": "application/octet-stream", "User-Agent": "eavekit-deploy"}
    try:
        return stay.open(urllib.request.Request(url, headers=head), timeout=30)
    except urllib.error.HTTPError as e:
        to = e.headers.get("Location", "")
        e.close()
        if e.code not in (301, 302, 303, 307, 308) or urlsplit(to).scheme not in ("https", urlsplit(github.api).scheme):
            raise Stuck(T("fetch.code", code=e.code)) from None
        return stay.open(urllib.request.Request(to, headers={"User-Agent": "eavekit-deploy"}), timeout=30)


def fetch(github, build: Build, folder: Path) -> str:
    """下载到 folder，哈希对上才算数，返回文件名。以前下的都清掉。"""
    if not build.digest.startswith("sha256:"):
        raise Stuck(T("fetch.hash"))
    if build.size > MOST or build.size * 1.2 > shutil.disk_usage(folder).free:
        raise Stuck(T("fetch.large"))
    for old in (*folder.glob("*.tar.gz"), *folder.glob("*.part")):
        old.unlink(missing_ok=True)
    part, done, got, end = folder / f"{build.commit}.part", hashlib.sha256(), 0, time.monotonic() + LONG
    try:
        with _open(github, build.asset) as coming, part.open("wb") as f:
            while block := coming.read(1 << 18):
                got += len(block)
                if time.monotonic() > end:
                    raise Stuck(T("fetch.slow"))
                if got > build.size:
                    raise Stuck(T("fetch.size"))
                done.update(block)
                f.write(block)
        if got != build.size:
            raise Stuck(T("fetch.cut"))
        if f"sha256:{done.hexdigest()}" != build.digest:
            raise Stuck(T("fetch.differs"))
        name = f"{build.commit}.tar.gz"
        os.replace(part, folder / name)
        return name
    except (OSError, urllib.error.URLError) as e:
        raise Stuck(T("fetch.lost")) from e
    finally:
        part.unlink(missing_ok=True)
