<img src="docs/banner.svg" width="100%" alt="Site Deploy: one click to switch, one click to go back">

# Site Deploy

[简体中文](README.md) | English

[![Version](https://img.shields.io/github/v/release/eavekit/eavekit-plugin-deploy?label=Version)](https://github.com/eavekit/eavekit-plugin-deploy/releases/latest)
[![Tests](https://img.shields.io/github/actions/workflow/status/eavekit/eavekit-plugin-deploy/check.yml?event=pull_request&label=Tests)](https://github.com/eavekit/eavekit-plugin-deploy/actions/workflows/check.yml)
[![Framework](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-deploy%2Fmain%2Fpyproject.toml&search=eavekit%3E%3D%28%5B0-9.%5D%2B%29&replace=%E2%89%A5%20$1&label=Framework&color=blue)](https://github.com/eavekit/eavekit/releases)
[![Python](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Feavekit%2Feavekit-plugin-deploy%2Fmain%2Fpyproject.toml&label=Python)](https://www.python.org/downloads/)
[![License](https://img.shields.io/github/license/eavekit/eavekit-plugin-deploy?label=License)](LICENSE)

Deploy new versions of your website from the admin panel, and roll back.

## What it does

For static websites. Deploy a new version from the admin panel, or roll back to the previous one.

- Available in Simplified Chinese and English.

1. Your repository's automated checks build the site, pack it as `site.tar.gz` and put it in that repository's Releases.
2. The admin panel lists new versions. When you click “Deploy”, it downloads the package, checks its hash, puts it in the folder you chose and writes a request file.
3. Your web server looks for a request file every minute, switches versions with its own command, and writes back the result.

The admin panel's program can't change the site's folder, and GitHub doesn't need a key to your server. Only one job runs at a time.

- A scheduled task does the download. If it's interrupted, it's tried up to 3 times, for up to 10 minutes each.
- If nobody picks up a request file within 10 minutes, it's taken back and the job counts as failed. If switching fails, the site stays on the version it had.
- With “Deploy automatically after a build” on, a new version goes live as soon as it's built. Versions that were already deployed, failed to deploy, or were built before a rollback aren't deployed automatically again.

It doesn't generate the site, manage more than one site, or roll back to an arbitrary old version.

## Install and turn on

Requires protocol 0.1 and framework 0.1.32. Supports SQLite, PostgreSQL, MySQL and MariaDB. Creating the plugin takes no arguments.

```python
kit = Kit(Site(), [Publish(), Deploy()])
```

It's on once both `deploy_out` and `deploy_status` are filled in.

To stop using it, remove the plugin from the list and restart.

### Show the page

On a site with Plugin Manager, install it from the admin panel and it's ready to use. To add it yourself:

```js
import deploy from 'eavekit-deploy-web/page.js'
```

Put `deploy(host)` in the `plugins` of `createKit`.

“New version ready to deploy” can go at the top of the posts, profile and writing pages, and on the home page, in the notice bar or in the sidebar. Choose the place in your site.

### Set up the repository

Create a Release after each build:

- The tag is `site-` plus the 40-character commit ID. The name is a short description, shown in the admin panel.
- The attachment is called `site.tar.gz`, with `index.html` at its top level.
- Don't create one if the checks fail. Clean up old Releases yourself. The admin panel reads the latest 30.

### Set up the server

Put `eavekit_deploy/asked.sh` on the server, and have an account that may change the site's folder run it every minute:

```
* * * * * root /opt/deploy-asked requests-folder results-folder site-folder switch-command
```

- Requests folder: the admin panel can write to it. It's owned by the account the admin panel runs as, which can't be root.
- Results folder: read-only for the admin panel. Don't give it write access.
- Switch command: `up` reads a `tar.gz` from standard input and switches to it, `back` goes back to the previous version, and both return a non-zero code on failure. `now` in the site's folder is a link to the version in use.

The script accepts only request files in a fixed format. It reads files as the admin panel's account, copies the package to a place the admin panel can't change, checks it, and only then switches. Packages may contain only regular files and folders, with no links or special permission bits. When the switch command unpacks, it needs `--no-same-owner --no-same-permissions`.

So even if the admin panel is broken into, it can't be used to read other files on the server or leave a program that runs as root. It could still put up a fake site, which is the same risk as someone being able to change the site's repository.

## Dependencies

- Works better with: [Publish](https://github.com/eavekit/eavekit-plugin-publish).
- Required: the site provides `step_up`. Deploying and rolling back need a recent identity check.
- Optional: the `github` capability from the Publish plugin, with `repo`, `api`, `token()` and `call(method, path)`. Without it you can't see new versions, but you can still roll back. The token needs only read access to “Contents”, and isn't sent when a download redirects to another domain.
- For other plugins: `monitor.checks` reports when the last job failed or new versions can't be read. `deploy.asked` is sent when a job starts.

## Settings

| Key | Name | Default | Description |
|---|---|---|---|
| `deploy_out` | Folder for site packages and requests | Empty | Needs write access. Leave empty to turn this off |
| `deploy_status` | Results folder | Empty | Written by the server. The admin panel only reads it |
| `deploy_auto` | Deploy automatically after a build | Off | When this is off, you deploy by hand |

Change the two folders only on the server. If your site has a settings page, don't show them there.

## Permissions

| Key | What it allows | Suggested for |
|---|---|---|
| `deploy:manage` | Deploy and roll back the site | Administrators |

## API

| Route | Who can call it | What it does |
|---|---|---|
| `GET /deploy` | `deploy:manage` | Returns the live version `online`, the versions already built `builds`, and the latest job `job`. `builds` is `null` if it hasn't checked yet |
| `POST /deploy/up` | `deploy:manage` | Deploys the version given by `{commit}`. Returns 404 if it doesn't exist and 409 if a job isn't finished |
| `POST /deploy/back` | `deploy:manage` | Rolls back to the previous version |

Values of `job.state`: `fetch` is waiting to download, `asked` is waiting for the server to switch, `done` is finished and `failed` has failed, with the reason in `text`.

Versions that weren't deployed from the admin panel can't be recognized. `online.commit` is then empty and there's only `place`.

## Tables

| Table | What it stores | Personal data |
|---|---|---|
| `deploy_job` | The version, result and time of each deployment and rollback | No |

## Disable and remove

Disabling it doesn't affect your website, and you can deploy the way you did before. Delete the scheduled task on the server yourself. If you no longer need it, back up first, then drop the `deploy_job` table.

## Upgrade notes

For what changed in each version, how to upgrade and whether you can roll back, see [CHANGELOG.md](CHANGELOG.md) (Chinese).

## Development

```bash
pip install vendor/*.whl
pip install --find-links vendor -e '.[dev]'
pytest && (cd web && node --test)
```

Testing on PostgreSQL, MySQL or MariaDB wipes the target database, so point it only at an empty one kept for testing:

```bash
EAVEKIT_TEST_DB=postgresql+psycopg://user:password@127.0.0.1/empty pytest
```

[Testing](https://github.com/eavekit/eavekit/blob/main/docs/en/test-a-plugin.md) · [Releasing](https://github.com/eavekit/eavekit/blob/main/docs/release.md) (Chinese)

## License

[Apache-2.0](LICENSE)
