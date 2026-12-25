// 网站上线的前端：只有逻辑，页面由站点写。界面上的几块由站点传进来
import { definePlugin } from 'eavekit-web'

export const deployPlugin = ({ blocks = [] } = {}) => definePlugin({ name: 'deploy', protocol: '0.1', blocks })

const BUSY = ['fetch', 'asked']

// 用 Vue 的站点把 reactive 传进来。ended(job) 在一件事做完时叫一次；wait 是正在换的时候隔几毫秒再看，测试里换掉
export const createDeploy = ({ api, oops = () => {} }, { reactive = x => x, ended = () => {}, wait = 5000 } = {}) => {
  const s = reactive({ box: null })
  let timer
  const busy = () => BUSY.includes(s.box?.job?.state)
  const take = box => {
    const was = busy() && s.box.job.id
    s.box = box
    if (was && was === box.job?.id && !busy()) ended(box.job)
    clearTimeout(timer)
    if (busy()) timer = setTimeout(() => load().catch(e => { oops(e); if (busy()) timer = setTimeout(() => load().catch(oops), wait * 6) }), wait)
  }
  const load = async () => take(await api.get('/deploy'))
  return {
    s, load, busy,
    /** 最新的一版还没上线就给出它 */
    fresh: () => { const b = s.box?.builds?.[0]; return b && b.commit !== s.box.online.commit ? b : null },
    up: async commit => take(await api.post('/deploy/up', { commit })),
    back: async () => take(await api.post('/deploy/back')),
    stop: () => clearTimeout(timer)
  }
}
