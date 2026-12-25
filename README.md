# 网站上线

## 做什么

静态网站做好以后，在后台点一下换上，也能退回上一版。

1. 仓库自己的自动检查把网站做好，打成 `site.tar.gz`，放进这个仓库的一个 Release。
2. 后台看到新的就列出来。点“上线”，后台下载、核对哈希，放进一个文件夹，留张条子。
3. 网站的服务器每分钟看一次条子，用它自己的命令换上，再把结果写回来。

后台这个程序改不了网站的文件夹，GitHub 也不用拿服务器的钥匙。同时只做一件。

下载在定时任务里做，断了最多试 3 次，每次最多 10 分钟。条子留了 10 分钟没人来拿就收回，算没成。网站没换成时，线上还是原来那版。

打开“做好了就自动上线”，新的一做好就换。换过的、没换成的、退回以前做好的，不会自动再换。

不做的：生成网站、同时管几个网站、挑任意一个旧版本退回。

## 安装和开关

需要协议 0.1，数据库用 SQLite 或 PostgreSQL 都行，不用参数。

```python
kit = Kit(Site(), [Publish(), Deploy()])
```

`deploy_out` 和 `deploy_status` 都填了才开。不要它：从清单里去掉，重启。

页面用现成的：`import deploy from 'eavekit-deploy-web/page.js'`，把 `deploy(host)` 放进 `createKit` 的 `plugins`。装了插件管理的站点，在后台装上就有。

### 仓库这边

每次做好就建一个 Release：

- 标签是 `site-` 加 40 位的提交号，名字写给人看的一句话，后台显示它。
- 附件叫 `site.tar.gz`，解开最外面就是 `index.html`。
- 没通过检查就不要建。旧的自己清理，后台看最近 30 个。

### 服务器这边

`eavekit_deploy/asked.sh` 放到服务器上，由能改网站文件夹的账号每分钟跑一次：

```
* * * * * root /opt/deploy-asked 放条子的文件夹 写结果的文件夹 网站的文件夹 换版本的命令
```

- 放条子的文件夹：后台能写，主人是后台用的那个账号，不能是 root。
- 写结果的文件夹：后台只读，不要让它能写。
- 换版本的命令：`up` 从标准输入收 `tar.gz` 换上去，`back` 退回上一版，没成就返回非 0。网站的文件夹里 `now` 是个链接，指着正在用的那一版。

脚本只认固定写法的条子，用后台那个账号的身份去读文件，包抄到后台改不了的地方查过再换，只收普通文件和文件夹，不收链接和带特殊权限位的。换版本的命令解包时要加 `--no-same-owner --no-same-permissions`。所以就算后台被人拿下，也不能借它读服务器上别的文件，或者留下 root 的程序。但能换上一份假网站，和能改网站仓库是一回事。

## 依赖

- 一起装更好：[发布](https://github.com/eavekit/eavekit-plugin-publish)。

要站点提供 `step_up`：上线和退回之前要最近验证过身份。

用能力 `github`，由发布插件提供：`repo`、`api`、`token()`、`call(方法, 路径)`。没有它就看不到新做好的，退回还能用。令牌只要“内容”这一项的读权限，下载跳到别的域名时不带令牌。

往 `monitor.checks` 放了上一次没成、看不到新做好的。做事时发 `deploy.asked`。

## 设置

| 键 | 名字 | 默认 | 说明 |
|---|---|---|---|
| `deploy_out` | 放包和条子的文件夹 | 空 | 要能写。空着就是没开 |
| `deploy_status` | 服务器写结果的文件夹 | 空 | 这边只读 |
| `deploy_auto` | 做好了就自动上线 | 关 | 关着就要自己点 |

两个文件夹只该在服务器上改，站点有设置页的话不要放上去。

## 权限

| 键 | 能做什么 | 建议给谁 |
|---|---|---|
| `deploy:manage` | 换上新网站、退回上一版 | 管理员 |

## 接口

| 接口 | 谁能调 | 做什么 |
|---|---|---|
| `GET /deploy` | `deploy:manage` | 线上是哪一版 `online`，做好的 `builds`，最近一次 `job`。`builds` 是 `null` 表示还没看过 |
| `POST /deploy/up` | `deploy:manage` | 换上一版，送 `{commit}`。没有这一版回 404，有一件没做完回 409 |
| `POST /deploy/back` | `deploy:manage` | 退回上一版 |

`job.state`：`fetch` 等着下载，`asked` 等服务器换，`done` 好了，`failed` 没成，原因在 `text`。

不是从后台换的，认不出是哪一版，`online.commit` 是空的，只有 `place`。

## 数据表

| 表 | 存什么 | 有没有个人信息 |
|---|---|---|
| `deploy_job` | 每次上线和退回：哪一版、成没成、什么时候 | 没有 |

## 停用和移除

去掉插件后网站照常，用原来的办法上线。服务器上那条定时任务要自己删。不再要了，先备份，再删 `deploy_job` 表。

## 升级记录

### 0.1.3

后台有现成的一页：新做好的点一下换上，也能退回上一版。没有升级步骤，能直接退回 0.1.2。

### 0.1.2

写明了自己是哪个项目。要框架 0.1.10。没有升级步骤，能直接退回 0.1.1。

### 0.1.1

代码没变。写上入口点，能在后台安装；说明搬到仓库最外层；要框架 0.1.5 以上。没有升级步骤，能直接退回 0.1.0。

### 0.1.0

第一版，没有升级步骤。

## 动手改

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

换成 PostgreSQL 再测一遍。它会清空那个库的 `public`，只能指向空库：

```bash
EAVEKIT_TEST_DB=postgresql+psycopg://用户:密码@127.0.0.1/空库 pytest
```

[怎么测](https://github.com/eavekit/eavekit/blob/main/docs/test-a-plugin.md) · [怎么发版](https://github.com/eavekit/eavekit/blob/main/docs/release.md)
