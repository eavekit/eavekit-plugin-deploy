"""假的 GitHub：只有 Releases，下载会跳到别的地方。"""
import hashlib
import io
import tarfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def pack(text="新", names=("index.html", "404.html"), extra=None) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name in names:
            it = tarfile.TarInfo(f"./{name}")
            it.size = len(text.encode())
            tar.addfile(it, io.BytesIO(text.encode()))
        if extra:
            it = tarfile.TarInfo("./x")
            for key, value in extra.items():
                setattr(it, key, value)
            tar.addfile(it)
    return out.getvalue()


class Trouble(Exception):
    status = 502


class Hub:
    """也当发布插件给的能力 github 用。"""

    repo, branch = "me/site", "main"

    def __init__(self):
        self.releases, self.files, self.asked, self.down, self.cut = [], {}, [], False, False
        hub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                hub.asked.append((self.path, self.headers.get("Authorization")))
                if "/releases/assets/" in self.path:
                    self.send_response(302)
                    self.send_header("Location", f"{hub.api}/store/{self.path.rsplit('/')[-1]}")
                    self.end_headers()
                    return
                body = hub.files[int(self.path.rsplit("/")[-1])]
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body[: len(body) // 2] if hub.cut else body)

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.api = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def token(self):
        return "secret-token"

    def call(self, method, path, body=None):
        if self.down:
            raise Trouble("连不上 GitHub")
        assert method == "GET" and path.startswith("/releases?")
        return self.releases

    def add(self, letter, title="", body=None, **more):
        body, n = body or pack(letter), len(self.releases) + 1
        self.files[n] = body
        digest = f"sha256:{hashlib.sha256(body).hexdigest()}"
        file = {"id": n, "name": "site.tar.gz", "state": "uploaded", "size": len(body), "digest": digest, "created_at": f"2026-12-25T00:{n:02}:00Z"} | more
        self.releases.append({"tag_name": f"site-{letter * 40}", "name": title or f"第 {n} 版", "draft": False, "assets": [file]})
        return letter * 40
