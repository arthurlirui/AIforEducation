<script setup>
/**
 * DemoThree — Three.js demo 通用包装: 可见性驱动的引擎生命周期。
 * preset: 'oil' | 'artrealm' | 'terrain'
 */
import { onBeforeUnmount, onMounted, ref } from 'vue'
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

// 可见性变化 → 创建/启动 或 暂停 (引擎保留, 恢复时免重建)
import { watch } from 'vue'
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
.demo-stage {
  position: relative;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-soft);
  overflow: hidden;
  aspect-ratio: 16 / 10;
}
.demo-canvas { position: absolute; inset: 0; cursor: grab; }
.demo-canvas :deep(canvas) { display: block; }
.demo-badge {
  position: absolute; top: 10px; left: 12px;
  font-size: 11px; letter-spacing: 0.08em;
  color: var(--text-dim);
  background: rgba(10, 10, 15, 0.6);
  border: 1px solid var(--line-soft);
  border-radius: 999px;
  padding: 2px 10px;
  pointer-events: none;
  backdrop-filter: blur(4px);
}
</style>
