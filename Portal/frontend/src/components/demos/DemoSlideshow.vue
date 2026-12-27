<script setup>
/** DemoSlideshow — a compact Hyperframe-inspired sequence, advanced only while visible. */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useVisible } from '../../composables/useVisible.js'

const rootEl = ref(null)
const visible = useVisible(rootEl)
const frame = ref(0)
const { t } = useI18n()
let timer = null

const frames = computed(() => [
  { code: ['pip install dotartkit', '$ dotart demo --style kusama', t('demo.slideshow.rendered')], note: t('demo.slideshow.cliNote') },
  { code: ['def stipple(image, n):', '    pts = secord(image, n)', '    return render(pts)'], note: t('demo.slideshow.codeNote') },
  { code: [t('demo.slideshow.quizTitle'), t('demo.slideshow.quizA'), t('demo.slideshow.quizB'), t('demo.slideshow.quizAnswer')], note: t('demo.slideshow.quizNote') },
  { code: ['$ frames validate frames.json', t('demo.slideshow.validated'), t('demo.slideshow.sandboxRunning')], note: t('demo.slideshow.sandboxNote') },
])

onMounted(() => {
  timer = setInterval(() => { if (visible.value) frame.value = (frame.value + 1) % frames.value.length }, 2800)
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
          <pre class="code"><code><template v-for="(line, i) in frames[frame].code" :key="i"><span class="ln">{{ line }}</span>
</template></code></pre>
          <div class="note">{{ frames[frame].note }}</div>
        </div>
      </Transition>
    </div>
    <div class="progress">
      <div v-for="(f, i) in frames" :key="i" class="seg" :class="{ done: i < frame, active: i === frame }"></div>
    </div>
    <div class="demo-badge">{{ t('demo.hint') }}</div>
  </div>
</template>

<style scoped>
.demo-stage { display: flex; flex-direction: column; }
.slide-wrap { flex: 1; min-height: 0; padding: 64px 16px 16px; }
.slide { height: 100%; display: flex; flex-direction: column; border-radius: 20px; background: #111318; overflow: hidden; }
.titlebar { display: flex; align-items: center; gap: 6px; padding: 17px 16px 10px; }
.dot { width: 8px; height: 8px; flex-shrink: 0; border-radius: 50%; }
.dot.r { background: #f5b2d2; } .dot.y { background: #f5d58a; } .dot.g { background: #4fd8ec; }
.fname { margin-inline-start: 8px; color: #a8aab5; font-family: var(--font-mono); font-size: 10px; direction: ltr; }
.code { flex: 1; margin: 0; padding: 12px 18px; overflow: hidden; font-family: var(--font-mono); font-size: 13px; line-height: 1.9; direction: ltr; text-align: start; }
.ln { display: block; color: #b8c9f2; white-space: pre-wrap; unicode-bidi: plaintext; }
.note { padding: 13px 18px; color: #c5c6d0; border-top: 1px solid rgba(197, 198, 208, 0.12); font-size: 12px; }
.progress { display: flex; gap: 6px; padding: 0 16px 14px; }
.seg { flex: 1; height: 4px; border-radius: 3px; background: var(--surface-highest); transition: background-color 0.3s; }
.seg.active { background: var(--primary); }
.seg.done { background: color-mix(in srgb, var(--primary) 45%, transparent); }
.slide-enter-active, .slide-leave-active { transition: opacity 0.28s, transform 0.28s; }
.slide-enter-from { opacity: 0; transform: translateX(18px); }
.slide-leave-to { opacity: 0; transform: translateX(-18px); }
:dir(rtl) .slide-enter-from { transform: translateX(-18px); }
:dir(rtl) .slide-leave-to { transform: translateX(18px); }
@media (max-width: 640px) { .code { font-size: 11px; } .slide-wrap { padding: 56px 12px 12px; } }
</style>
