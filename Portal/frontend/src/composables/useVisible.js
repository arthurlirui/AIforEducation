/**
 * 可见性 composable: IntersectionObserver + scroll/resize 手动矩形计算双通道。
 * 双通道的原因: 某些内嵌 WebView (如 IAB guest) 不派发后续 IO 回调,
 * 仅靠 IO 会导致滚动进入视口的懒加载演示永不启动; rect 计算兜底保证任何环境可用。
 * demo 组件据此挂起/恢复渲染循环, 保证同一时刻只有视口内的 WebGL 上下文在跑。
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'

export function useVisible(rootRef, { threshold = 0.12 } = {}) {
  const visible = ref(false)
  let observer = null
  let timer = null
  let pending = false

  const check = () => {
    if (pending) return
    pending = true
    // setTimeout 而非 rAF: 隐藏页 rAF 被无限期节流, 会卡死初始可见性计算
    setTimeout(() => {
      pending = false
      const el = rootRef.value
      if (!el) return
      const rect = el.getBoundingClientRect()
      const vh = window.innerHeight || document.documentElement.clientHeight
      const overlap = rect.height > 0
        ? (Math.min(rect.bottom, vh) - Math.max(rect.top, 0)) / rect.height
        : 0
      visible.value = overlap >= threshold
    }, 0)
  }

  onMounted(() => {
    check() // 初始状态 (首屏组件直接可见)
    window.addEventListener('scroll', check, { passive: true })
    window.addEventListener('resize', check, { passive: true })
    // 兜底轮询: 部分嵌入式 WebView 不产帧时 IO/scroll 均不派发, 定时器仍工作;
    // 页面正常时 IO/scroll 先行命中, 轮询只是廉价冗余 (每秒一次 rect 读取)
    timer = setInterval(check, 800)
    if (typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver(
        (entries) => { visible.value = entries[0].isIntersecting },
        { threshold },
      )
      if (rootRef.value) observer.observe(rootRef.value)
    }
  })

  onBeforeUnmount(() => {
    window.removeEventListener('scroll', check)
    window.removeEventListener('resize', check)
    clearInterval(timer)
    observer?.disconnect()
    observer = null
  })

  return visible
}
