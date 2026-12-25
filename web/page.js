// 现成的网站上线页，在后台安装时由插件管理加载。站点也可以不用它，照 index.js 自己写
import { h, reactive } from 'vue'
import { definePlugin } from 'eavekit-web'
import { createDeploy, deployPlugin } from './index.js'
import { ago, page, size } from './parts.js'

export const createPage = host => {
  let say = () => {}
  const ended = j => { if (j.state !== 'failed') say(j.what === 'up' ? '网站换上新的了' : '网站退回上一版了') }
  const deploy = createDeploy(host, { reactive, ended }), { s, busy, fresh } = deploy
  const doing = j => j.state === 'asked' ? '等服务器换上，最多一分钟' : j.state === 'failed' ? `上次没成：${j.text}` : j.state !== 'fetch' ? '' : j.text ? `${j.text}，正在再试` : j.what === 'up' ? '正在从 GitHub 下载' : '马上开始'
  return page('deploy', '网站上线', {
    load: k => { say = k.say; return deploy.load() }, fresh: true, leave: deploy.stop,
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

export default host => definePlugin(deployPlugin({ menus: [{ path: '/deploy', title: '网站上线', component: createPage(host) }] }))
