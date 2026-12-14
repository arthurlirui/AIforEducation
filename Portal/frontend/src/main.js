import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router/index.js'
import { i18nInstance } from './i18n.js'
import { useUiStore } from './stores/ui.js'
import './styles/tokens.css'
import './styles/base.css'
import './styles/demos.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(i18nInstance)

// 主题初始应用 (store 在 pinia 装载后可用)
const ui = useUiStore()
ui.init()

// URL 参数覆盖 (方便分享指定主题/语言的链接): ?theme=light|dark & ?lang=zh|en
{
  const q = new URLSearchParams(location.search)
  const theme = q.get('theme')
  if (theme === 'light' || theme === 'dark') {
    ui.theme = theme
    localStorage.setItem('portal-theme', theme)
    document.documentElement.dataset.theme = theme
  }
  const lang = q.get('lang')
  if (lang === 'zh' || lang === 'en') {
    i18nInstance.global.locale.value = lang
    localStorage.setItem('portal-lang', lang)
    document.documentElement.lang = lang
  }
}

/**
 * v-reveal: 滚动进场淡入。IO 驱动 + 3s 定时器兜底
 * (部分隐藏 WebView 不派发 IO 回调, 不能让内容永远隐身)。
 */
app.directive('reveal', {
  mounted(el) {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return
    el.classList.add('reveal')
    let done = false
    const show = () => {
      if (done) return
      done = true
      el.classList.add('reveal-in')
    }
    if (typeof IntersectionObserver !== 'undefined') {
      const ob = new IntersectionObserver(
        (entries) => { if (entries[0].isIntersecting) { show(); ob.disconnect() } },
        { threshold: 0.08 },
      )
      ob.observe(el)
      setTimeout(() => { show(); ob.disconnect() }, 3000)
    } else {
      show()
    }
  },
})

app.mount('#app')
