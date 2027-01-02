// 现成的网站上线页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h, reactive } from 'vue'
import { createDeploy, deployPlugin } from './index.js'
import { ago, inZone, page, size, t } from './parts.js'
import { words } from './text.js'

/** 几块共用的一份：一处点了上线，别处跟着变。都不在页面上了才停下 */
export const createStore = host => {
  inZone(host)
  const saying = new Set()
  const ended = j => {
    const text = j.state === 'failed' ? t('failed', { why: j.text }) : j.what === 'up' ? t('done.up') : t('done.back')
    if (host.say) host.say(text); else if (j.state !== 'failed') for (const say of saying) say(text)
  }
  const deploy = createDeploy(host, { reactive, ended })
  return { ...deploy, enter: say => saying.add(say), leave: say => { saying.delete(say); if (!saying.size) deploy.stop() } }
}

/** 做好了还没上线的，放在文章页上面这些地方。没有新的就不出现 */
export const createFresh = (host, deploy = createStore(host)) => {
  const { s, busy, fresh } = deploy
  return page('deploy', () => t('page.title'), {
    small: true, load: deploy.load, fresh: true, every: 60e3, again: () => host.changed?.('/publish'), enter: k => deploy.enter(k.say), leave: k => deploy.leave(k.say),
    view: k => {
      const now = s.box.on && fresh(), { job } = s.box
      if (s.box.on && busy()) return h('ul', { class: { asks: k.strip } }, k.row('job', job.what === 'up' ? t('now.up') : t('now.back'), job.title || t('previous')))
      if (now) return h('ul', { class: { asks: k.strip } }, k.row(now.commit, t('fresh'), now.title, [k.main(t('up'), () => deploy.up(now.commit))]))
      return !k.strip && k.none(t('latest'))
    }
  })
}

export const createPage = (host, deploy = createStore(host)) => {
  const { s, busy, fresh } = deploy
  const doing = j => j.state === 'asked' ? t('wait') : j.state === 'failed' ? t('last.failed', { why: j.text }) : j.state !== 'fetch' ? '' : j.text ? t('again', { why: j.text }) : j.what === 'up' ? t('download') : t('soon')
  return page('deploy', () => t('page.title'), {
    load: deploy.load, fresh: true, enter: k => deploy.enter(k.say), leave: k => deploy.leave(k.say),
    view: k => {
      const { on, auto, online, builds, job, trouble } = s.box, now = fresh(), off = { disabled: busy() }
      if (!on) return k.none(t('off'))
      return [
        h('ul', [
          now && k.row(now.commit, now.title, t('built', { ago: ago(now.at), size: size(now.size) }), [k.main(t('up'), () => deploy.up(now.commit), off)]),
          k.row('now', online.title || t('online'), online.at ? t('online.at', { ago: ago(online.at) }) : online.place ? t('online.other') : t('online.unknown'), [k.sure('back', t('back'), t('back.why'), t('back.do'), deploy.back, off)])
        ]),
        h('p', { class: job?.state === 'failed' ? 'bad' : '', role: 'status' }, job ? doing(job) : ''),
        trouble && h('p', { class: 'bad' }, trouble),
        !now && !busy() && !trouble && k.none(builds ? t('none') : t('unchecked')),
        auto && k.none(t('auto'))
      ]
    }
  })
}

// 下面的 title 给旧版框架看，新版用 label，跟着语言变
export default host => {
  const deploy = createStore(host)
  return deployPlugin({
    blocks: [
      { id: 'all', path: '/deploy', title: '网站上线', label: () => words(host)('page.title'), // i18n: 旧版框架只认 title
        component: createPage(host, deploy), fits: ['page', 'settings'], perm: 'deploy:manage' },
      { id: 'fresh', title: '网站上线', label: () => words(host)('page.title'), // i18n: 同上
        component: createFresh(host, deploy), fits: ['posts.start', 'data.start', 'writing.start', 'home', 'notice', 'side'], at: ['posts.start', 'data.start', 'writing.start'], perm: 'deploy:manage', order: 30 }
    ]
  })
}
