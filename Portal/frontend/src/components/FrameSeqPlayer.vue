<script setup>
/**
 * FrameSeqPlayer — PNG 帧序列播放器 (Canvas3D 管线的 121 帧真实产物)。
 * 可见时才按需加载帧 (fetch → objectURL 缓存), RAF 按 fps 推进;
 * 手动播放/暂停; 加载进度显示。
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../composables/useVisible.js'
import { t } from '../i18n.js'

const props = defineProps({
  urls: { type: Array, required: true },
  fps: { type: Number, default: 12 },
})

const rootEl = ref(null)
const canvasEl = ref(null)
const visible = useVisible(rootEl, { threshold: 0.25 })
const playing = ref(true)
const loadedCount = ref(0)

const frames = []          // HTMLImageElement 缓存
let loadIdx = 0            // 顺序预加载游标
let raf = null
let lastT = 0
let frameT = 0
let current = 0

function loadNext() {
  if (loadIdx >= props.urls.length) return
  const img = new Image()
  img.onload = () => {
    loadedCount.value++
    if (current === loadIdx && canvasEl.value) drawFrame(loadIdx)
    loadIdx++
    loadNext()
  }
  img.onerror = () => { loadIdx++; loadNext() }
  img.src = props.urls[loadIdx]
  frames.push(img)
}

function drawFrame(i) {
  const cv = canvasEl.value
  const img = frames[i]
  if (!cv || !img || !img.complete) return
  const ctx = cv.getContext('2d')
  ctx.drawImage(img, 0, 0, cv.width, cv.height)
}

function fitCanvas() {
  const cv = canvasEl.value
  if (!cv) return
  const img = frames[0]
  const maxW = rootEl.value.clientWidth
  const maxH = rootEl.value.clientHeight
  if (img?.complete && img.naturalWidth) {
    const k = Math.min(maxW / img.naturalWidth, maxH / img.naturalHeight)
    cv.width = img.naturalWidth * k
    cv.height = img.naturalHeight * k
  } else {
    cv.width = maxW
    cv.height = maxH
  }
  drawFrame(current)
}

function loop(ts) {
  raf = requestAnimationFrame(loop)
  // 不可见或手动暂停时不推进 (避免滚出视口后空转解码绘制)
  if (!playing.value || !visible.value) { lastT = ts; return }
  if (!lastT) lastT = ts
  frameT += (ts - lastT)
  lastT = ts
  const step = 1000 / props.fps
  let advanced = false
  while (frameT >= step && frames.length) {
    frameT -= step
    current = (current + 1) % Math.max(frames.length, props.urls.length)
    advanced = true
  }
  if (advanced) drawFrame(current)
}

onMounted(() => {
  loadNext()
  raf = requestAnimationFrame(loop)
})
onBeforeUnmount(() => { if (raf) cancelAnimationFrame(raf) })

watch(visible, (v) => {
  if (v) { fitCanvas(); lastT = 0 }
})
watch(loadedCount, () => { if (loadedCount.value === 1) fitCanvas() })

const toggle = () => { playing.value = !playing.value }
</script>

<template>
  <div ref="rootEl" class="player">
    <canvas ref="canvasEl" class="screen"></canvas>
    <div v-if="loadedCount < urls.length" class="loading">
      {{ loadedCount }} / {{ urls.length }} frames
    </div>
    <button v-else class="ctrl" @click="toggle">
      {{ playing ? t('media.frames.pause') : t('media.frames.play') }}
    </button>
  </div>
</template>

<style scoped>
.player { position: relative; display: flex; align-items: center; justify-content: center; aspect-ratio: 16 / 9; background: var(--surface-lowest); overflow: hidden; }
.screen { display: block; max-width: 100%; max-height: 100%; }
.loading {
  position: absolute; right: 12px; bottom: 12px;
  padding: 7px 11px; border-radius: 999px;
  background: rgba(30, 32, 37, 0.86); color: #c5c6d0;
  font-family: var(--font-mono); font-size: 11px;
}
.ctrl {
  position: absolute; top: 12px; right: 12px;
  min-height: 44px; padding: 8px 16px;
  border: 0; border-radius: 13px;
  background: rgba(30, 32, 37, 0.86); color: #e2e2e9;
  font-size: 12px; font-weight: 500;
  cursor: pointer;
  -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px);
}
.ctrl:hover { background: var(--primary); color: var(--on-primary); }
</style>
