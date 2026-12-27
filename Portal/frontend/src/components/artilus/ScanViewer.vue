<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  image: { type: String, required: true },
  alt: { type: String, default: '' },
  hotspots: { type: Array, default: () => [] },
  activeHotspotId: { type: String, default: '' },
  numbered: { type: Boolean, default: true },
})
const emit = defineEmits(['select'])

const viewport = ref(null)
const imageEl = ref(null)
const natural = ref({ width: 1, height: 1 })
const viewSize = ref({ width: 1, height: 1 })
const scale = ref(1)
const pan = ref({ x: 0, y: 0 })
const dragging = ref(false)
const loaded = ref(false)
const smooth = ref(false)
let drag = null
let observer = null
let smoothTimer = null

const fitScale = computed(() => {
  const sx = viewSize.value.width / natural.value.width
  const sy = viewSize.value.height / natural.value.height
  return Math.max(0.02, Math.min(sx, sy))
})
const zoomPercent = computed(() => Math.round((scale.value / fitScale.value) * 100))
const minScale = computed(() => fitScale.value * 0.85)
const maxScale = computed(() => fitScale.value * 14)

function pauseSmooth() {
  smooth.value = false
  if (smoothTimer) { clearTimeout(smoothTimer); smoothTimer = null }
}
function withSmooth(fn) {
  smooth.value = true
  fn()
  if (smoothTimer) clearTimeout(smoothTimer)
  smoothTimer = setTimeout(() => { smooth.value = false; smoothTimer = null }, 360)
}
function measure() {
  const el = viewport.value
  if (!el) return
  viewSize.value = { width: el.clientWidth || 1, height: el.clientHeight || 1 }
}
function reset() {
  pauseSmooth()
  const fit = fitScale.value
  scale.value = fit
  pan.value = {
    x: (viewSize.value.width - natural.value.width * fit) / 2,
    y: (viewSize.value.height - natural.value.height * fit) / 2,
  }
}
function onImageLoad() {
  const img = imageEl.value
  if (!img) return
  natural.value = { width: img.naturalWidth || 1, height: img.naturalHeight || 1 }
  loaded.value = true
  measure()
  reset()
}
function clampPan() {
  const w = natural.value.width * scale.value
  const h = natural.value.height * scale.value
  const vw = viewSize.value.width
  const vh = viewSize.value.height
  const margin = Math.min(vw, vw * 0.22)
  const minX = vw - w - margin
  const maxX = margin
  const minY = vh - h - margin
  const maxY = margin
  pan.value = {
    x: w <= vw ? (vw - w) / 2 : Math.min(maxX, Math.max(minX, pan.value.x)),
    y: h <= vh ? (vh - h) / 2 : Math.min(maxY, Math.max(minY, pan.value.y)),
  }
}
function zoomAt(factor, clientX, clientY) {
  pauseSmooth()
  const rect = viewport.value.getBoundingClientRect()
  const cx = clientX == null ? rect.left + rect.width / 2 : clientX
  const cy = clientY == null ? rect.top + rect.height / 2 : clientY
  const localX = cx - rect.left
  const localY = cy - rect.top
  const imgX = (localX - pan.value.x) / scale.value
  const imgY = (localY - pan.value.y) / scale.value
  const next = Math.min(maxScale.value, Math.max(minScale.value, scale.value * factor))
  scale.value = next
  pan.value = { x: localX - imgX * next, y: localY - imgY * next }
  clampPan()
}
function zoomIn() { zoomAt(1.45) }
function zoomOut() { zoomAt(1 / 1.45) }
function focusRect(rect, targetFactor = 2.6) {
  if (!rect || rect.length !== 4) return
  pauseSmooth()
  withSmooth(() => {
    const [rx, ry, rw, rh] = rect
    const cx = (rx + rw / 2) * natural.value.width
    const cy = (ry + rh / 2) * natural.value.height
    const desired = Math.min(maxScale.value, Math.max(scale.value, fitScale.value * targetFactor))
    scale.value = desired
    pan.value = {
      x: viewSize.value.width / 2 - cx * desired,
      y: viewSize.value.height / 2 - cy * desired,
    }
    clampPan()
  })
}
function focusHotspot(spot) {
  if (spot?.rect) focusRect(spot.rect, 2.8)
}
function hotspotStyle(spot) {
  const [rx, ry, rw, rh] = spot.rect || [0, 0, 0, 0]
  const x = pan.value.x + rx * natural.value.width * scale.value
  const y = pan.value.y + ry * natural.value.height * scale.value
  return {
    left: `${x}px`,
    top: `${y}px`,
    width: `${rw * natural.value.width * scale.value}px`,
    height: `${rh * natural.value.height * scale.value}px`,
  }
}
function onPointerDown(event) {
  if (event.button !== 0) return
  pauseSmooth()
  dragging.value = true
  drag = { x: event.clientX, y: event.clientY, panX: pan.value.x, panY: pan.value.y }
  event.currentTarget.setPointerCapture?.(event.pointerId)
}
function onPointerMove(event) {
  if (!drag) return
  pan.value = { x: drag.panX + (event.clientX - drag.x), y: drag.panY + (event.clientY - drag.y) }
  clampPan()
}
function onPointerUp(event) {
  dragging.value = false
  drag = null
  event.currentTarget.releasePointerCapture?.(event.pointerId)
}
function onDoubleClick(event) {
  // Double click resets when already at a high zoom, otherwise enlarges.
  if (scale.value > fitScale.value * 5) reset()
  else zoomAt(1.9, event.clientX, event.clientY)
}
function onWheel(event) {
  event.preventDefault()
  zoomAt(event.deltaY < 0 ? 1.16 : 1 / 1.16, event.clientX, event.clientY)
}
function onKey(event) {
  if (event.key === '+' || event.key === '=') { event.preventDefault(); zoomIn() }
  else if (event.key === '-') { event.preventDefault(); zoomOut() }
  else if (event.key === '0') { event.preventDefault(); reset() }
}
function pickHotspot(spot) {
  focusHotspot(spot)
  emit('select', spot)
}

watch(() => props.image, async () => {
  loaded.value = false
  await nextTick()
  if (imageEl.value?.complete && imageEl.value.naturalWidth) onImageLoad()
})
watch(() => props.hotspots, () => { /* layout reacts through reactive rects */ })

onMounted(() => {
  measure()
  observer = new ResizeObserver(() => {
    measure()
    if (loaded.value) { clampPan() }
  })
  if (viewport.value) observer.observe(viewport.value)
  if (imageEl.value?.complete && imageEl.value.naturalWidth) onImageLoad()
})
onBeforeUnmount(() => {
  observer?.disconnect()
  if (smoothTimer) clearTimeout(smoothTimer)
})
defineExpose({ zoomIn, zoomOut, reset, focusHotspot })
</script>

<template>
  <div
    ref="viewport" class="scan-viewer" :class="{ dragging, loaded }" tabindex="0"
    role="application" aria-label="Deep zoom artwork viewer"
    @wheel.prevent="onWheel" @pointerdown="onPointerDown" @pointermove="onPointerMove"
    @pointerup="onPointerUp" @pointercancel="onPointerUp" @dblclick="onDoubleClick" @keydown="onKey"
  >
    <div class="scan-layer" :class="{ smooth }" :style="{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${scale})` }">
      <img ref="imageEl" :src="image" :alt="alt" draggable="false" @load="onImageLoad" @dragstart.prevent />
    </div>
    <button
      v-for="(spot, index) in hotspots" :key="spot.id" type="button" class="hotspot"
      :class="{ active: spot.id === activeHotspotId }" :style="hotspotStyle(spot)"
      :aria-label="spot.title || spot.title_zh" @pointerdown.stop @click.stop="pickHotspot(spot)"
    >
      <span v-if="numbered" class="hotspot-pin">{{ index + 1 }}</span>
      <span class="hotspot-corner tl"></span><span class="hotspot-corner tr"></span>
      <span class="hotspot-corner bl"></span><span class="hotspot-corner br"></span>
    </button>
    <div v-if="!loaded" class="viewer-loading">···</div>
    <div class="viewer-controls" @pointerdown.stop>
      <button type="button" aria-label="Zoom out" @click="zoomOut">−</button>
      <span class="zoom-readout">{{ zoomPercent }}%</span>
      <button type="button" aria-label="Zoom in" @click="zoomIn">+</button>
      <button type="button" class="reset" aria-label="Fit to frame" @click="reset">⤢</button>
    </div>
  </div>
</template>

<style scoped>
.scan-viewer { position: relative; width: 100%; height: 100%; overflow: hidden; background: radial-gradient(circle at 50% 45%, #173e46 0%, #0c252d 68%); cursor: grab; touch-action: none; user-select: none; }
.scan-viewer.dragging { cursor: grabbing; }
.scan-viewer:focus-visible { outline: 3px solid var(--primary); outline-offset: 2px; }
.scan-layer { position: absolute; inset: 0; transform-origin: 0 0; will-change: transform; }
.scan-layer.smooth { transition: transform .34s cubic-bezier(.22,.7,.25,1); }
.scan-layer img { display: block; width: auto; height: auto; max-width: none; pointer-events: none; box-shadow: 0 20px 70px rgba(0,0,0,.45); }
.hotspot { position: absolute; padding: 0; border: 1px solid rgba(244, 240, 215, .85); border-radius: 2px; background: rgba(244, 240, 215, .06); cursor: pointer; transition: background-color .2s, border-color .2s; }
.hotspot:hover { background: rgba(244, 240, 215, .14); border-color: #fff7d6; }
.hotspot.active { border-color: var(--secondary); box-shadow: 0 0 0 1px var(--secondary), 0 0 26px rgba(219, 138, 109, .45); background: rgba(219, 138, 109, .12); }
.hotspot-pin { position: absolute; top: 8px; left: 8px; display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; border-radius: 50%; background: var(--artilus-shell); color: #173e46; font-family: var(--font-mono); font-size: 11px; font-weight: 700; box-shadow: 0 3px 10px rgba(0,0,0,.35); }
.hotspot.active .hotspot-pin { background: var(--secondary); color: #fffaf2; }
.hotspot-corner { position: absolute; width: 12px; height: 12px; border: 2px solid currentColor; color: var(--artilus-shell); }
.hotspot-corner.tl { top: -1px; left: -1px; border-right: 0; border-bottom: 0; }
.hotspot-corner.tr { top: -1px; right: -1px; border-left: 0; border-bottom: 0; }
.hotspot-corner.bl { bottom: -1px; left: -1px; border-right: 0; border-top: 0; }
.hotspot-corner.br { bottom: -1px; right: -1px; border-left: 0; border-top: 0; }
.viewer-controls { position: absolute; right: 12px; bottom: 12px; z-index: 4; display: flex; align-items: center; gap: 3px; padding: 4px; border: 1px solid rgba(227, 237, 237, .18); border-radius: 10px; background: rgba(8, 28, 34, .78); -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px); }
.viewer-controls button { width: 32px; height: 32px; border: 0; border-radius: 7px; background: transparent; color: #eef4ec; font-size: 17px; cursor: pointer; }
.viewer-controls button:hover { background: rgba(148, 201, 189, .18); }
.viewer-controls .reset { font-size: 14px; }
.zoom-readout { min-width: 46px; text-align: center; color: #d5e3dd; font-family: var(--font-mono); font-size: 10px; }
.viewer-loading { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: #c7d8d2; font-size: 24px; letter-spacing: .3em; }
</style>
