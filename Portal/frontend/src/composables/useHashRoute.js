/**
 * 极简 hash 路由 (模块级单例)。
 * 用 hash 而非 history 路由的原因: 后端 StaticFiles(html=True) 托管无 history
 * fallback, hash 路由在单进程部署下零配置可用。
 * 路由表:
 *   '' / '#xxx'      → home (锚点滚动)
 *   '#/demo/<id>'    → 演示独立页
 */
import { ref } from 'vue'

function parse() {
  const m = location.hash.match(/^#\/demo\/([\w-]+)/)
  return m ? { name: 'demo', project: m[1] } : { name: 'home' }
}

const route = ref(parse())

window.addEventListener('hashchange', () => {
  route.value = parse()
})

export function useHashRoute() {
  return route
}
