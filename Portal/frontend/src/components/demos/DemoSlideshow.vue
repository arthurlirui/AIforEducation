<script setup>
/** DemoSlideshow — a compact Hyperframe-inspired sequence, advanced only while visible. */
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { t } from '../../i18n.js'

const rootEl = ref(null)
const visible = useVisible(rootEl)
const frame = ref(0)
let timer = null

const FRAMES = [
  { code: ['pip install dotartkit', '$ dotart demo --style kusama', '✓ rendered in 1.2s'], note: 'CLI 教学帧' },
  { code: ['def stipple(image, n):', '    pts = secord(image, n)', '    return render(pts)'], note: '代码 + 高亮讲解' },
  { code: ['quiz: WCVT 收敛条件是?', '  A. 能量函数最小', '  B. 迭代次数上限', '→ 内嵌测验帧'], note: '随堂测验帧' },
  { code: ['$ frames validate frames.json', '✓ 4 frames, 0 errors', '沙箱运行中…'], note: '沙箱演示帧' },
]

onMounted(() => {
  timer = setInterval(() => { if (visible.value) frame.value = (frame.value + 1) % FRAMES.length }, 2800)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <div ref="rootEl" class="demo-stage">
    <div class="slide-wrap">
      <Transition name="slide" mode="out-in">
        <div :key="frame" class="slide">
          <div class="titlebar">
            <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
            <span class="fname">frame_{{ frame }}.json</span>
          </div>
          <pre class="code"><code><template v-for="(line, i) in FRAMES[frame].code" :key="i"><span class="ln">{{ line }}</span>
</template></code></pre>
          <div class="note">{{ FRAMES[frame].note }}</div>
        </div>
      </Transition>
    </div>
    <div class="progress">
      <div v-for="(f, i) in FRAMES" :key="i" class="seg" :class="{ done: i < frame, active: i === frame }"></div>
    </div>
    <div class="demo-badge">{{ t('demo.hint') }}</div>
  </div>
</template>

<style scoped>
.demo-stage { display: flex; flex-direction: column; }
.slide-wrap { flex: 1; min-height: 0; padding: 64px 16px 16px; }
.slide { height: 100%; display: flex; flex-direction: column; border-radius: 20px; background: #111318; overflow: hidden; }
.titlebar { display: flex; align-items: center; gap: 6px; padding: 17px 16px 10px; }
.dot { width: 8px; height: 8px; border-radius: 50%; }
.dot.r { background: #f5b2d2; } .dot.y { background: #f5d58a; } .dot.g { background: #4fd8ec; }
.fname { margin-left: 8px; color: #a8aab5; font-family: var(--font-mono); font-size: 10px; }
.code { flex: 1; margin: 0; padding: 12px 18px; overflow: hidden; font-family: var(--font-mono); font-size: 13px; line-height: 1.9; }
.ln { display: block; color: #b8c9f2; white-space: pre; }
.note { padding: 13px 18px; color: #c5c6d0; border-top: 1px solid rgba(197, 198, 208, 0.12); font-size: 12px; }
.progress { display: flex; gap: 6px; padding: 0 16px 14px; }
.seg { flex: 1; height: 4px; border-radius: 3px; background: var(--surface-highest); transition: background-color 0.3s; }
.seg.active { background: var(--primary); }
.seg.done { background: color-mix(in srgb, var(--primary) 45%, transparent); }
.slide-enter-active, .slide-leave-active { transition: opacity 0.28s, transform 0.28s; }
.slide-enter-from { opacity: 0; transform: translateX(18px); }
.slide-leave-to { opacity: 0; transform: translateX(-18px); }
@media (max-width: 640px) { .code { font-size: 11px; } .slide-wrap { padding: 56px 12px 12px; } }
</style>
