<script setup>
/** DemoDotSculpt — 3D 波点实验台: 模式 (浮雕/球面/体云/镜屋) × 配色, 拖拽环绕 + 指针扰动。 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { DotSculptDemo } from '../../three/DotSculptDemo.js'
import { i18n, t } from '../../i18n.js'

const rootEl = ref(null)
const visible = useVisible(rootEl)
let engine = null

const mode = ref('relief')
const palette = ref('night')

const MODE_LABELS = {
  zh: { relief: '2.5D 浮雕', sphere: '球面叶序', cloud: '体波点云', room: '无限镜屋' },
  en: { relief: '2.5D relief', sphere: 'Phyllotaxis sphere', cloud: 'Volumetric cloud', room: 'Infinity room' },
}

function ensureEngine() {
  if (engine || !rootEl.value) return
  engine = new DotSculptDemo(rootEl.value)
  engine.setMode(mode.value)
  engine.setPalette(palette.value)
}

onMounted(() => { if (visible.value) { ensureEngine(); engine?.start() } })
onBeforeUnmount(() => { engine?.dispose(); engine = null })
watch(visible, (v) => {
  if (v) { ensureEngine(); engine?.resize(); engine?.start() }
  else engine?.stop()
})
watch(mode, (m) => engine?.setMode(m))
watch(palette, (p) => engine?.setPalette(p))

const regenerate = () => engine?.regenerate()
</script>

<template>
  <div ref="rootEl" class="sculpt-root">
    <div class="demo-badge">{{ t('demo.sculpt.hint') }}</div>
    <div class="toolbar" @pointerdown.stop>
      <label>
        <span class="lbl">{{ t('demo.dotart.style') }}</span>
        <select v-model="mode" :aria-label="t('demo.dotart.style')">
          <option v-for="m in DotSculptDemo.modes" :key="m" :value="m">{{ MODE_LABELS[i18n.lang][m] }}</option>
        </select>
      </label>
      <label>
        <span class="lbl">{{ t('demo.dotart.palette') }}</span>
        <select v-model="palette" :aria-label="t('demo.dotart.palette')">
          <option v-for="p in DotSculptDemo.palettes" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
      <button type="button" class="btn" @click="regenerate">{{ t('demo.reload') }}</button>
    </div>
  </div>
</template>

<style scoped>
.sculpt-root { position: absolute; inset: 0; cursor: grab; }
.sculpt-root :deep(canvas) { display: block; }
</style>
