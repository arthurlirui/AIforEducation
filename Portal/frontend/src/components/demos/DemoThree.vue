<script setup>
/** DemoThree — shared Three.js wrapper with visibility-driven engine lifecycle. */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { LayeredPaintingDemo } from '../../three/LayeredPaintingDemo.js'
import { TerrainDemo } from '../../three/TerrainDemo.js'
import { t } from '../../i18n.js'

const props = defineProps({ preset: { type: String, default: 'oil' } })

const rootEl = ref(null)
const visible = useVisible(rootEl)
let engine = null

function ensureEngine() {
  if (engine || !rootEl.value) return
  engine = props.preset === 'terrain'
    ? new TerrainDemo(rootEl.value)
    : new LayeredPaintingDemo(rootEl.value, { preset: props.preset })
}

onMounted(() => { if (visible.value) ensureEngine(), engine?.start() })
onBeforeUnmount(() => { engine?.dispose(); engine = null })
watch(visible, (v) => {
  if (v) { ensureEngine(); engine?.start() }
  else engine?.stop()
})
</script>

<template>
  <div class="demo-stage">
    <div ref="rootEl" class="demo-canvas"></div>
    <div class="demo-badge">{{ t('demo.hint') }}</div>
  </div>
</template>

<style scoped>
.demo-canvas { position: absolute; inset: 0; cursor: grab; }
.demo-canvas :deep(canvas) { display: block; }
</style>
