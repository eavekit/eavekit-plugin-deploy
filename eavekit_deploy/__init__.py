"""网站上线。看有哪些在 shelf.py，每一步在 service.py，服务器上换的是 asked.sh。声明和接线放这里。"""

from eavekit import Permission, Plugin, Setting, Task, i18n
from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from . import service, store
from .text import T


class Up(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commit: str = Field(pattern=r"^[0-9a-f]{40}$")


class Deploy(Plugin):
    name = "deploy"
    title = "网站上线"
    tags = ("网站",)
    protocol = "0.1"
    version = "0.1.8"
    project = "eavekit/eavekit-plugin-deploy"
    suggests = ("eavekit/eavekit-plugin-publish >=0.2,<0.3",)
    needs = ("step_up",)
    uses = ("github",)
    metadata = store.meta
    permissions = (Permission("deploy:manage", T("perm.manage"), T("plugin.title")),)
    settings = (
        Setting("deploy_out", T("set.out"), "", T("set.out.help")),
        Setting("deploy_status", T("set.status"), "", T("set.status.help")),
        Setting("deploy_auto", T("set.auto"), False, T("set.auto.help")),
    )
    tasks = (Task("网站上线", "work", 1, title=T("plugin.title")),)
    emits = ("deploy.asked",)
    after = {"deploy.asked": "soon"}
    slots = {"monitor.checks": "checks"}

    def setup(self, kit):
        self.kit, self.deploy = kit, service.Deploy(kit)

    def soon(self, db):
        """马上叫醒定时任务。不在这里直接做：下载慢，会堵住别的插件提交后的事。"""
        self.kit.wake("网站上线")  # i18n: 定时任务的名字

    def work(self, db):
        self.kit.host.release(db)  # 下载要好一会儿，先把数据库连接还掉
        self.deploy.work()

    def checks(self, db):
        return self.deploy.checks(db) if self.deploy.on else {}

    def routers(self):
        host, api = self.kit.host, APIRouter(prefix="/deploy")

        def go(db, me, request, what, commit=""):
            host.step_up(db, request, me, T("plugin.title"))
            self.deploy.start(db, what, commit)
            host.audit(db, me, f"deploy.{what}", commit[:7])
            self.kit.after(db, "deploy.asked")
            db.commit()
            return i18n.local(self.deploy.look(db))

        @api.get("")
        def look(me=host.user("deploy:manage"), db=host.db()):
            """线上是哪一版，有哪些做好的，正在做什么"""
            return i18n.local(self.deploy.look(db))

        @api.post("/up")
        def up(body: Up, request: Request, me=host.user("deploy:manage"), db=host.db()):
            """换上这一版"""
            return go(db, me, request, "up", body.commit)

        @api.post("/back")
        def back(request: Request, me=host.user("deploy:manage"), db=host.db()):
            """退回上一版"""
            return go(db, me, request, "back")

        return [api]
