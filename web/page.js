// 现成的网站上线页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h, reactive } from 'vue'
import { definePlugin } from 'eavekit-web'
import { createDeploy, deployPlugin } from './index.js'
import { ago, page, size } from './parts.js'

/** 几块共用的一份：一处点了上线，别处跟着变。都不在页面上了才停下 */
export const createStore = host => {
  const saying = new Set()
  const ended = j => {
    const text = j.state === 'failed' ? `没成：${j.text}` : j.what === 'up' ? '网站换上新的了' : '网站退回上一版了'
    if (host.say) host.say(text); else if (j.state !== 'failed') for (const say of saying) say(text)
  }
  const deploy = createDeploy(host, { reactive, ended })
  return { ...deploy, enter: say => saying.add(say), leave: say => { saying.delete(say); if (!saying.size) deploy.stop() } }
}

/** 做好了还没上线的，放在文章页上面这些地方。没有新的就不出现 */
export const createFresh = (host, deploy = createStore(host)) => {
  const { s, busy, fresh } = deploy
  return page('deploy', '新网站', {
    small: true, load: deploy.load, fresh: true, every: 60e3, again: () => host.changed?.('/publish'), enter: k => deploy.enter(k.say), leave: k => deploy.leave(k.say),
    view: k => {
      const now = s.box.on && fresh(), { job } = s.box
      if (s.box.on && busy()) return h('ul', { class: 'asks' }, k.row('job', job.what === 'up' ? '网站正在上线' : '网站正在退回', job.title || '上一版'))
      if (now) return h('ul', { class: 'asks' }, k.row(now.commit, '新网站做好了', now.title, [k.main('上线', () => deploy.up(now.commit))]))
      return !k.strip && k.none('线上已经是最新的')
    }
  })
}

export const createPage = (host, deploy = createStore(host)) => {
  const { s, busy, fresh } = deploy
  const doing = j => j.state === 'asked' ? '等服务器换上，最多一分钟' : j.state === 'failed' ? `上次没成：${j.text}` : j.state !== 'fetch' ? '' : j.text ? `${j.text}，正在再试` : j.what === 'up' ? '正在从 GitHub 下载' : '马上开始'
  return page('deploy', '网站上线', {
    load: deploy.load, fresh: true, enter: k => deploy.enter(k.say), leave: k => deploy.leave(k.say),
    view: k => {
      const { on, auto, online, builds, job, trouble } = s.box, now = fresh(), off = { disabled: busy() }
      if (!on) return k.none('还没开，先在服务器的配置里写上两个文件夹')
      return [
        h('ul', [
          now && k.row(now.commit, now.title, `${ago(now.at)}做好，${size(now.size)}，还没上线`, [k.main('上线', () => deploy.up(now.commit), off)]),
          k.row('now', online.title || '线上这版', online.at ? `${ago(online.at)}换上的` : online.place ? '不是从后台换的' : '还不知道是哪一版', [k.sure('back', '退回上一版', '文章不变，网站先显示上一版', '退回', deploy.back, off)])
        ]),
        h('p', { class: job?.state === 'failed' ? 'bad' : '', role: 'status' }, job ? doing(job) : ''),
        trouble && h('p', { class: 'bad' }, trouble),
        !now && !busy() && !trouble && k.none(builds ? '没有新做好的' : '还没看过有没有新的，等一分钟'),
        auto && k.none('新的做好就自动换上')
      ]
    }
  })
}

export default host => {
  const deploy = createStore(host)
  return definePlugin({
    ...deployPlugin({ menus: [{ path: '/deploy', title: '网站上线', component: createPage(host, deploy) }] }),
    blocks: [
      { id: 'all', path: '/deploy', fits: ['page', 'settings'], perm: 'deploy:manage' },
      { id: 'fresh', title: '新网站', component: createFresh(host, deploy), fits: ['posts.start', 'data.start', 'writing.start', 'home', 'notice', 'side'], at: ['posts.start', 'data.start', 'writing.start'], perm: 'deploy:manage', order: 30 }
    ]
  })
}
