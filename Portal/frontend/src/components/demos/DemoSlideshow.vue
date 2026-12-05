<script setup>
/**
 * DemoSlideshow — TechLearnStudio 缩影: 自研 HyperframeEngine 风格的
 * 自动翻页帧卡片 (纯 CSS/JS, 每 2.8s 前进一格, 底部进度条)。
 */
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
  // 计时器常驻但仅在可见时推进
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
      <div
        v-for="(f, i) in FRAMES" :key="i" class="seg"
        :class="{ done: i < frame, active: i === frame }"
      ></div>
    </div>
    <div class="demo-badge">{{ t('demo.hint') }}</div>
  </div>
</template>

<style scoped>
.demo-stage {
  position: relative;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-soft);
  overflow: hidden;
  aspect-ratio: 16 / 10;
  display: flex; flex-direction: column;
}
.slide-wrap { flex: 1; padding: 14px; min-height: 0; }
.slide {
  height: 100%; display: flex; flex-direction: column;
  border: 1px solid var(--line-soft); border-radius: 8px;
  background: #0c0c14; overflow: hidden;
}
.titlebar {
  display: flex; align-items: center; gap: 6px;
  padding: 8px 12px; border-bottom: 1px solid var(--line-soft);
  background: #10101a;
}
.dot { width: 9px; height: 9px; border-radius: 50%; }
.dot.r { background: #d4403a; } .dot.y { background: #e8b04b; } .dot.g { background: #4ecdc4; }
.fname { margin-left: 8px; font-family: var(--font-mono); font-size: 11px; color: var(--text-faint); }
.code {
  flex: 1; margin: 0; padding: 14px 16px; overflow: hidden;
  font-family: var(--font-mono); font-size: 13px; line-height: 1.9;
}
.ln { display: block; color: #b8d8e8; white-space: pre; }
.note {
  padding: 8px 14px; font-size: 12px; color: var(--text-dim);
  border-top: 1px solid var(--line-soft);
}
.progress { display: flex; gap: 6px; padding: 0 14px 12px; }
.seg {
  flex: 1; height: 3px; border-radius: 2px; background: var(--line);
  transition: background 0.3s;
}
.seg.active { background: var(--gold); }
.seg.done { background: rgba(232, 176, 75, 0.45); }
.slide-enter-active, .slide-leave-active { transition: opacity 0.28s, transform 0.28s; }
.slide-enter-from { opacity: 0; transform: translateX(18px); }
.slide-leave-to { opacity: 0; transform: translateX(-18px); }
.demo-badge {
  position: absolute; top: 10px; left: 12px;
  font-size: 11px; letter-spacing: 0.08em; color: var(--text-dim);
  background: rgba(10, 10, 15, 0.6); border: 1px solid var(--line-soft);
  border-radius: 999px; padding: 2px 10px; pointer-events: none;
}
</style>
