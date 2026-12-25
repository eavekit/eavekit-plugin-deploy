import assert from 'node:assert/strict'
import { register } from 'node:module'
import { test } from 'node:test'

// 检查时不装 eavekit-web，给最小的替身。认不认得由框架那边拿真的再查一遍
const stub = 'data:text/javascript,' + encodeURIComponent('export const definePlugin = x => x')
register('data:text/javascript,' + encodeURIComponent(`export const resolve = (name, at, next) => name === 'eavekit-web' ? { url: ${JSON.stringify(stub)}, shortCircuit: true } : next(name, at)`))
const { createDeploy, deployPlugin } = await import('./index.js')

test('报名字、版本和菜单', () => {
  assert.deepEqual(deployPlugin(), { name: 'deploy', protocol: '0.1', blocks: [] })
})
test('点了上线就一直看到做完，只说一次', async () => {
  const states = ['fetch', 'asked', 'done', 'done'], sent = [], said = []
  const box = state => ({ online: { commit: state === 'done' ? 'b' : 'a' }, builds: [{ commit: 'b' }], job: { id: '1', state } })
  const api = { get: async () => box(states.shift()), post: async (path, body) => { sent.push([path, body]); return box('fetch') } }
  const done = new Promise(ok => { const d = createDeploy({ api }, { wait: 1, ended: job => { said.push(job.state); setTimeout(() => ok(d), 20) } }); d.up('b') })
  const d = await done
  assert.deepEqual([sent, said, d.busy(), d.fresh()], [[['/deploy/up', { commit: 'b' }]], ['done'], false, null])
})
test('有新的才提示', async () => {
  const d = createDeploy({ api: { get: async () => ({ online: { commit: 'a' }, builds: [{ commit: 'c' }, { commit: 'a' }], job: null }) } })
  await d.load(); assert.equal(d.fresh().commit, 'c')
})
