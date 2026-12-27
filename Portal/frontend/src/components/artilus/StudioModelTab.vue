<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { ReliefScene } from '../../three/ReliefScene.js'
import { buildCaption, downloadBlob, local } from '../../artilus/studio.js'
import SceneLoader from './SceneLoader.vue'

const props = defineProps({
  source: { type: Object, required: true },
  text: { type: Object, required: true },
  locale: { type: String, default: 'zh' },
})
const emit = defineEmits(['publish'])

const stage = ref(null)
const visible = useVisible(stage, { threshold: .05 })
const scene = shallowRef(null)
const status = ref('loading')
const errorMessage = ref('')
const depth = ref(0.78)
const detail = ref(96)
const style = ref('original')
const busy = ref(false)
const message = ref('')
const lastBlob = ref(null)
const lastFilename = ref('')
const exportingPNG = ref(false)

const styleOptions = computed(() => [
  { id: 'original', label: props.text.studioStyleOriginal },
  { id: 'impasto', label: props.text.studioStyleImpasto },
  { id: 'moonlit', label: props.text.studioStyleMoonlit },
])
const detailOptions = [
  { value: 64, label: props.locale === 'zh' ? '64 · 轻量' : '64 · Light' },
  { value: 96, label: props.locale === 'zh' ? '96 · 标准' : '96 · Standard' },
  { value: 144, label: props.locale === 'zh' ? '144 · 精细' : '144 · Fine' },
]

function onStatus(value, messageText = '') {
  status.value = value
  errorMessage.value = messageText
}
function disposeScene() {
  if (scene.value) { scene.value.dispose(); scene.value = null }
}
async function initScene() {
  disposeScene()
  if (!props.source?.image || !stage.value) return
  lastBlob.value = null
  try {
    scene.value = new ReliefScene(stage.value, {
      image: props.source.image,
      depth: depth.value,
      detail: detail.value,
      style: style.value,
      onStatus,
    })
    scene.value.start()
  } catch (error) { onStatus('error', error.message) }
}
function applyConfigure() {
  scene.value?.configure({ depth: depth.value, detail: detail.value, style: style.value })
  lastBlob.value = null
}
async function makeGLB() {
  if (!scene.value) throw new Error(props.text.studioPreparing)
  return scene.value.exportGLB()
}
async function exportGLB() {
  busy.value = true
  message.value = ''
  errorMessage.value = ''
  try {
    const blob = await makeGLB()
    lastBlob.value = blob
    lastFilename.value = `artilus-${props.source.id || 'custom'}-relief.glb`
    downloadBlob(blob, lastFilename.value)
    message.value = `${props.locale === 'zh' ? 'GLB 已生成并下载' : 'GLB generated and downloaded'} · ${(blob.size / 1024).toFixed(0)} KB`
  } catch (error) { errorMessage.value = error.message } finally { busy.value = false }
}
async function exportPNG() {
  if (!scene.value) return
  exportingPNG.value = true
  errorMessage.value = ''
  try {
    const blob = await scene.value.exportPNG()
    if (blob) downloadBlob(blob, `artilus-${props.source.id || 'custom'}-relief-preview.png`)
  } catch (error) { errorMessage.value = error.message } finally { exportingPNG.value = false }
}
async function publish() {
  busy.value = true
  message.value = ''
  errorMessage.value = ''
  try {
    let blob = lastBlob.value
    if (!blob) {
      blob = await makeGLB()
      lastBlob.value = blob
      lastFilename.value = `artilus-${props.source.id || 'custom'}-relief.glb`
    }
    const caption = buildCaption(props.source, { kind: 'model3d', style: style.value, locale: props.locale })
    emit('publish', {
      kind: 'model3d',
      title: `${local(props.source, 'title', props.locale)} · ${props.text.studioTab3d}`,
      style: style.value,
      caption: caption.caption,
      hashtags: caption.hashtags,
      platform: 'xiaohongshu',
      blob,
      mime: 'model/gltf-binary',
      filename: lastFilename.value,
      agency: 'algorithmic-local',
      meta: { depth: depth.value, detail: detail.value, style: style.value },
    })
  } catch (error) { errorMessage.value = error.message } finally { busy.value = false }
}

onMounted(async () => {
  await nextTick()
  if (visible.value) await initScene()
})
watch(visible, value => {
  if (value) { initScene(); scene.value?.start() } else scene.value?.stop()
})
watch(() => props.source.image, () => { if (visible.value) initScene() })
onBeforeUnmount(disposeScene)
</script>

<template>
  <div class="tool-layout">
    <div class="tool-stage-wrap">
      <div class="tool-stage model-stage">
        <div ref="stage" class="scene-canvas"></div>
        <div class="stage-tag"><span></span>3D RELIEF · {{ source.id || 'custom' }}</div>
        <SceneLoader :status="status" :poster="source.image" :error="errorMessage" @retry="initScene" />
      </div>
      <div class="stage-caption">
        <span>{{ text.studio3dHint }}</span>
        <span class="mono">{{ text.studioAgencyLocal }} · luminance displacement</span>
      </div>
    </div>

    <aside class="tool-controls">
      <section class="control-card">
        <span class="control-label">{{ text.studioDepth }} · {{ Number(depth).toFixed(2) }}</span>
        <input v-model.number="depth" class="range" type="range" min="0.2" max="1.5" step="0.02" @change="applyConfigure" />
        <span class="control-label">{{ text.studioDetailLevel }}</span>
        <div class="chip-row">
          <button v-for="item in detailOptions" :key="item.value" type="button" :class="{ active: detail === item.value }" @click="detail = item.value; applyConfigure()">{{ item.label }}</button>
        </div>
        <span class="control-label">{{ text.studioStyle }}</span>
        <div class="chip-row">
          <button v-for="item in styleOptions" :key="item.id" type="button" :class="{ active: style === item.id }" @click="style = item.id; applyConfigure()">{{ item.label }}</button>
        </div>
      </section>

      <section class="control-card action-card">
        <div class="action-row">
          <button type="button" class="button-primary" :disabled="busy || status !== 'ready'" @click="exportGLB">{{ text.studioExportGLB }} ↓</button>
          <button type="button" class="button-tonal" :disabled="exportingPNG || status !== 'ready'" @click="exportPNG">{{ text.studioExportPNG }} ↓</button>
        </div>
        <button type="button" class="button-tonal publish-link" :disabled="busy || status !== 'ready'" @click="publish">{{ text.studioSaveDraft }} ↗</button>
        <p v-if="message" class="control-note success" role="status">{{ message }}</p>
        <p v-if="errorMessage && status !== 'error'" class="control-note error" role="alert">{{ errorMessage }}</p>
        <p class="control-note">{{ locale === 'zh' ? '拖动旋转 · 滚轮缩放；导出的 GLB 含浮雕网格、表面纹理与实体画框，可在 Blender 中继续编辑。' : 'Drag to orbit · scroll to zoom. The exported GLB includes the relief mesh, surface texture and solid frame for further editing in Blender.' }}</p>
      </section>
    </aside>
  </div>
</template>

<style scoped>
.tool-layout { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 22px; align-items: start; }
.tool-stage-wrap { min-width: 0; }
.tool-stage { position: relative; height: clamp(420px, 52vw, 600px); overflow: hidden; border-radius: 16px; background: #0f2b34; box-shadow: 0 16px 46px rgba(0,0,0,.22); }
.scene-canvas { position: absolute; inset: 0; }
.scene-canvas :deep(canvas) { display: block; width: 100%; height: 100%; cursor: grab; }
.stage-tag { position: absolute; top: 14px; left: 14px; z-index: 3; display: inline-flex; align-items: center; gap: 7px; padding: 7px 11px; border: 1px solid rgba(227,237,237,.17); border-radius: 7px; background: rgba(8,28,34,.62); color: #eef4ec; font-family: var(--font-mono); font-size: 9px; letter-spacing: .05em; pointer-events: none; }
.stage-tag span { width: 5px; height: 5px; border-radius: 50%; background: var(--artilus-aqua); }
.stage-caption { display: flex; justify-content: space-between; gap: 18px; margin-top: 11px; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.mono { font-family: var(--font-mono); white-space: nowrap; }
.tool-controls { display: flex; flex-direction: column; gap: 12px; }
.control-card { padding: 15px; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); }
.control-label { display: block; margin: 12px 0 7px; color: var(--text-faint); font-size: 10px; letter-spacing: .06em; }
.control-label:first-child { margin-top: 0; }
.range { width: 100%; accent-color: var(--primary); cursor: pointer; }
.chip-row { display: flex; flex-wrap: wrap; gap: 6px; }
.chip-row button { padding: 6px 10px; border: 1px solid var(--line-soft); border-radius: 7px; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.chip-row button.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.action-row { display: flex; flex-direction: column; gap: 8px; }
.action-row button, .publish-link { width: 100%; min-height: 38px; padding: 8px 12px; border-radius: 9px; font-size: 11px; }
.publish-link { margin-top: 8px; }
.control-note { margin: 10px 0 0; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.control-note.success { color: var(--primary); }
.control-note.error { color: var(--secondary); }
@media (max-width: 920px) { .tool-layout { grid-template-columns: 1fr; } .tool-controls { display: grid; grid-template-columns: 1fr 1fr; } }
@media (max-width: 560px) { .tool-controls { grid-template-columns: 1fr; } .tool-stage { height: 360px; border-radius: 12px; } .stage-caption { display: block; } .mono { display: block; margin-top: 4px; } }
</style>
