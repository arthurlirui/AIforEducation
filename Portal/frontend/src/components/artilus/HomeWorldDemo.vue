<script setup>
/**
 * HomeWorldDemo — 首页内嵌的星月夜三维画境交互演示。
 * 进入视口才创建 WebGL 上下文并加载 GLB (6MB+), 离屏自动停渲染;
 * 键鼠交互: 拖动旋转 · 滚轮缩放 · 聚焦画布后 WASD/方向键漫游。
 */
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useVisible } from '../../composables/useVisible.js'
import SceneLoader from './SceneLoader.vue'
import { PaintingWorldScene } from '../../three/PaintingWorldScene.js'

const props = defineProps({
  model: { type: String, required: true },
  poster: { type: String, required: true },
})
const { locale } = useI18n()
const stage = ref(null)
const visible = useVisible(stage)
const scene = shallowRef(null)
const status = ref('loading')
const errorMessage = ref('')
const hint = computed(() => locale.value === 'zh'
  ? '拖动旋转 · 滚轮缩放 · 点击画布后 WASD / 方向键漫游'
  : 'Drag to orbit · Scroll to zoom · Click the canvas, then WASD / arrow keys to fly')

function changeStatus(value, message = '') { status.value = value; errorMessage.value = message }
function init() {
  if (scene.value || !stage.value) return
  try {
    scene.value = new PaintingWorldScene(stage.value, { model: props.model, keyboard: true, onStatus: changeStatus })
    scene.value.start()
  } catch (error) { changeStatus('error', error.message) }
}
function retry() { scene.value?.dispose(); scene.value = null; changeStatus('loading'); init() }
watch(visible, value => {
  if (value) { init(); scene.value?.start() }
  else scene.value?.stop()
})
onBeforeUnmount(() => { scene.value?.dispose(); scene.value = null })
</script>

<template>
  <div class="home-world">
    <div ref="stage" class="world-stage" tabindex="0" role="img" :aria-label="hint"></div>
    <SceneLoader :status="status" :poster="poster" :error="errorMessage" @retry="retry" />
    <p v-if="status === 'ready'" class="world-hint" aria-hidden="true">{{ hint }}</p>
  </div>
</template>

<style scoped>
.home-world { position: relative; overflow: hidden; aspect-ratio: 16 / 10; background: #112c48; }
.world-stage { position: absolute; inset: 0; outline: none; cursor: grab; }
.world-stage:active { cursor: grabbing; }
.world-stage:focus-visible { outline: 2px solid var(--primary); outline-offset: -2px; }
.world-stage :deep(canvas) { display: block; width: 100%; height: 100%; }
.world-hint { position: absolute; left: 12px; bottom: 11px; margin: 0; padding: 6px 11px; border-radius: 999px; background: rgba(7, 26, 32, .62); color: #e8f4ef; font-size: 10.5px; letter-spacing: .02em; pointer-events: none; }
</style>
