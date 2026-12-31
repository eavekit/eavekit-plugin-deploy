// 现成的网站上线页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h, reactive } from 'vue'
import { createDeploy, deployPlugin } from './index.js'
import { ago, inZone, page, size } from './parts.js'

/** 几块共用的一份：一处点了上线，别处跟着变。都不在页面上了才停下 */
export const createStore = host => {
  inZone(host)
  const saying = new Set()
  const ended = j => {
    const text = j.state === 'failed' ? `失败：${j.text}` : j.what === 'up' ? '网站已上线' : '网站已回退到上一版本'
    if (host.say) host.say(text); else if (j.state !== 'failed') for (const say of saying) say(text)
  }
  const deploy = createDeploy(host, { reactive, ended })
  return { ...deploy, enter: say => saying.add(say), leave: say => { saying.delete(say); if (!saying.size) deploy.stop() } }
}

/** 做好了还没上线的，放在文章页上面这些地方。没有新的就不出现 */
export const createFresh = (host, deploy = createStore(host)) => {
  const { s, busy, fresh } = deploy
  return page('deploy', '网站上线', {
    small: true, load: deploy.load, fresh: true, every: 60e3, again: () => host.changed?.('/publish'), enter: k => deploy.enter(k.say), leave: k => deploy.leave(k.say),
    view: k => {
      const now = s.box.on && fresh(), { job } = s.box
      if (s.box.on && busy()) return h('ul', { class: { asks: k.strip } }, k.row('job', job.what === 'up' ? '网站正在上线' : '网站正在回退', job.title || '上一版本'))
      if (now) return h('ul', { class: { asks: k.strip } }, k.row(now.commit, '新版本待上线', now.title, [k.main('上线', () => deploy.up(now.commit))]))
      return !k.strip && k.none('线上已是最新版本')
    }
  })
}

export const createPage = (host, deploy = createStore(host)) => {
  const { s, busy, fresh } = deploy
  const doing = j => j.state === 'asked' ? '等待服务器处理，最长 1 分钟' : j.state === 'failed' ? `上次失败：${j.text}` : j.state !== 'fetch' ? '' : j.text ? `${j.text}，正在重试` : j.what === 'up' ? '正在从 GitHub 下载' : '即将开始'
  return page('deploy', '网站上线', {
    load: deploy.load, fresh: true, enter: k => deploy.enter(k.say), leave: k => deploy.leave(k.say),
    view: k => {
      const { on, auto, online, builds, job, trouble } = s.box, now = fresh(), off = { disabled: busy() }
      if (!on) return k.none('未启用，请先在服务器配置中填写两个文件夹')
      return [
        h('ul', [
          now && k.row(now.commit, now.title, `构建于 ${ago(now.at)}，${size(now.size)}，未上线`, [k.main('上线', () => deploy.up(now.commit), off)]),
          k.row('now', online.title || '当前线上版本', online.at ? `${ago(online.at)}上线` : online.place ? '非后台发布' : '版本未知', [k.sure('back', '回退到上一版本', '网站将显示上一版本，文章内容不变', '回退', deploy.back, off)])
        ]),
        h('p', { class: job?.state === 'failed' ? 'bad' : '', role: 'status' }, job ? doing(job) : ''),
        trouble && h('p', { class: 'bad' }, trouble),
        !now && !busy() && !trouble && k.none(builds ? '暂无新版本' : '尚未检查更新，请等待 1 分钟'),
        auto && k.none('新版本构建完成后自动上线')
      ]
    }
  })
}

export default host => {
  const deploy = createStore(host)
  return deployPlugin({
    blocks: [
      { id: 'all', path: '/deploy', title: '网站上线', component: createPage(host, deploy), fits: ['page', 'settings'], perm: 'deploy:manage' },
      { id: 'fresh', title: '网站上线', component: createFresh(host, deploy), fits: ['posts.start', 'data.start', 'writing.start', 'home', 'notice', 'side'], at: ['posts.start', 'data.start', 'writing.start'], perm: 'deploy:manage', order: 30 }
    ]
  })
}
