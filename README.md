<img src="docs/banner.svg" width="100%" alt="网站上线：点一下换上，不好就退回">

# 网站上线

简体中文 | [English](README.en.md)

[![版本](https://img.shields.io/github/v/release/eavekit/eavekit-plugin-deploy?label=%E7%89%88%E6%9C%AC)](https://github.com/eavekit/eavekit-plugin-deploy/releases/latest)
[![测试](https://img.shields.io/github/actions/workflow/status/eavekit/eavekit-plugin-deploy/check.yml?event=pull_request&label=%E6%B5%8B%E8%AF%95)](https://github.com/eavekit/eavekit-plugin-deploy/actions/workflows/check.yml)
[![框架](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-deploy%2Fmain%2Fpyproject.toml&search=eavekit%3E%3D%28%5B0-9.%5D%2B%29&replace=%E2%89%A5%20$1&label=%E6%A1%86%E6%9E%B6&color=blue)](https://github.com/eavekit/eavekit/releases)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-deploy%2Fmain%2Fpyproject.toml&label=Python)](https://www.python.org/downloads/)
[![许可证](https://img.shields.io/github/license/eavekit/eavekit-plugin-deploy?label=%E8%AE%B8%E5%8F%AF%E8%AF%81)](LICENSE)

在后台发布网站新版本，支持回退。

## 做什么

用于静态网站，在后台发布新版本，也可以回退到上一个版本。
- 界面支持简体中文和英文。

1. 仓库的自动检查构建网站，打包为 `site.tar.gz`，放进该仓库的 Release。
2. 后台列出新版本。点击“上线”后，后台下载安装包并核对哈希，放入指定文件夹，同时写入请求文件。
3. 网站服务器每分钟检查一次请求文件，用自己的命令更换版本，再写回结果。

后台程序无法修改网站文件夹，GitHub 也不需要服务器的密钥。同一时间只处理一个任务。

- 下载由定时任务执行，中断后最多尝试 3 次，每次最多 10 分钟。
- 请求文件 10 分钟无人处理时收回，视为失败。更换失败时，线上仍为原来的版本。
- 启用“构建完成后自动上线”后，新版本构建完成即自动更换。已更换过的、更换失败的，以及回退之前构建的版本，不会自动再次更换。

不支持：生成网站、管理多个网站、回退到任意旧版本。

## 安装和开关

需要协议 0.1、框架 0.1.32，支持 SQLite、PostgreSQL、MySQL 和 MariaDB，创建插件时无需参数。

```python
kit = Kit(Site(), [Publish(), Deploy()])
```

`deploy_out` 和 `deploy_status` 都填写后启用。

停用：从清单中移除插件，然后重启。

### 显示页面

安装了插件管理的站点，在后台安装后即可使用。自行接入时：

```js
import deploy from 'eavekit-deploy-web/page.js'
```

将 `deploy(host)` 放进 `createKit` 的 `plugins`。

“新版本待上线”可放在文章、资料、写作三个页面的上方，以及首页、提示条和侧边栏，位置在站点中调整。

### 配置仓库

每次构建完成后创建一个 Release：

- 标签为 `site-` 加 40 位提交号，名称为一句说明，显示在后台。
- 附件名为 `site.tar.gz`，解压后最外层就是 `index.html`。
- 未通过检查时不要创建。旧的 Release 需要自行清理，后台读取最近 30 个。

### 配置服务器

将 `eavekit_deploy/asked.sh` 放到服务器上，由有权修改网站文件夹的账号每分钟运行一次：

```
* * * * * root /opt/deploy-asked 请求文件夹 结果文件夹 网站文件夹 更换版本的命令
```

- 请求文件夹：后台有写入权限，所有者为后台使用的账号，不能是 root。
- 结果文件夹：后台只读，不要授予写入权限。
- 更换版本的命令：`up` 从标准输入读取 `tar.gz` 并更换，`back` 回退到上一个版本，失败时返回非 0。网站文件夹中的 `now` 是链接，指向当前使用的版本。

脚本只接受固定格式的请求文件，以后台账号的身份读取文件，将安装包复制到后台无法修改的位置，核对后再更换。安装包中只允许普通文件和文件夹，不允许链接和特殊权限位。更换版本的命令解压时需要添加 `--no-same-owner --no-same-permissions`。

因此，即使后台被入侵，也无法借此读取服务器上的其他文件或留下以 root 运行的程序，但仍可以换上伪造的网站，影响与能够修改网站仓库相同。

## 依赖

- 一起装更好：[发布](https://github.com/eavekit/eavekit-plugin-publish)。
- 必需：站点提供 `step_up`，上线和回退之前需要最近验证过身份。
- 可选：能力 `github`，由发布插件提供，包括 `repo`、`api`、`token()` 和 `call(方法, 路径)`。没有时无法查看新版本，仍可以回退。令牌只需要“内容”的读取权限，下载跳转到其他域名时不携带令牌。
- 提供给其他插件：上次任务失败或无法查看新版本时，在 `monitor.checks` 中报告；开始任务时发送 `deploy.asked`。

## 设置

| 键 | 名称 | 默认 | 说明 |
|---|---|---|---|
| `deploy_out` | 网站包和请求文件夹 | 空 | 需要写入权限。留空则不启用 |
| `deploy_status` | 结果文件夹 | 空 | 由服务器写入，后台只读 |
| `deploy_auto` | 构建完成后自动上线 | 关 | 关闭时需要手动上线 |

两个文件夹只应在服务器上修改，站点有设置页面时不要放上去。

## 权限

| 键 | 能做什么 | 建议给谁 |
|---|---|---|
| `deploy:manage` | 发布网站、回退版本 | 管理员 |

## 接口

| 接口 | 谁能调 | 做什么 |
|---|---|---|
| `GET /deploy` | `deploy:manage` | 返回线上版本 `online`、已构建的版本 `builds` 和最近一次任务 `job`。`builds` 为 `null` 表示尚未检查 |
| `POST /deploy/up` | `deploy:manage` | 上线指定版本，传入 `{commit}`。版本不存在时返回 404，有任务未完成时返回 409 |
| `POST /deploy/back` | `deploy:manage` | 回退到上一个版本 |

`job.state` 的取值：`fetch` 等待下载，`asked` 等待服务器更换，`done` 完成，`failed` 失败，原因在 `text` 中。

不是从后台更换的版本无法识别，此时 `online.commit` 为空，只有 `place`。

## 数据表

| 表 | 存什么 | 有没有个人信息 |
|---|---|---|
| `deploy_job` | 每次上线和回退的版本、结果和时间 | 没有 |

## 停用和移除

停用后网站不受影响，可用原来的方式上线。服务器上的定时任务需要自行删除。不再使用时，先备份，再删除 `deploy_job` 表。

## 升级记录

### 0.1.8

各版本的更新内容、升级方法和能否回退，见 [CHANGELOG.md](CHANGELOG.md)。

## 开发

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

使用 PostgreSQL、MySQL 或 MariaDB 测试时，会清空目标数据库，只能指向专用的空库：

```bash
EAVEKIT_TEST_DB=postgresql+psycopg://用户:密码@127.0.0.1/空库 pytest
```

[测试方法](https://github.com/eavekit/eavekit/blob/main/docs/test-a-plugin.md) · [发版方法](https://github.com/eavekit/eavekit/blob/main/docs/release.md)

## 许可证

[Apache-2.0](LICENSE)
