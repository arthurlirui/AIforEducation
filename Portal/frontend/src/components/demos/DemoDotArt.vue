<script setup>
/** DemoDotArt — DotArtKit style/palette controls, pointer perturbation and regeneration. */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { DotArtDemo } from '../../demos/DotArtDemo.js'
import { i18n, t } from '../../i18n.js'

const rootEl = ref(null)
const visible = useVisible(rootEl)
const canvasEl = ref(null)
let demo = null

const style = ref('stipple')
const palette = ref('night')

const STYLE_LABELS = {
  zh: { seurat: '点彩派', stipple: 'Secord 点绘', vogel: '黄金叶序', benday: 'Ben-Day 网点', polka: '草间弥生' },
  en: { seurat: 'Seurat', stipple: 'Secord stipple', vogel: 'Vogel phyllotaxis', benday: 'Ben-Day', polka: 'Kusama polka' },
}

onMounted(() => { if (visible.value && canvasEl.value) { demo = new DotArtDemo(canvasEl.value); demo.start() } })
onBeforeUnmount(() => { demo?.dispose(); demo = null })

watch(visible, (v) => {
  if (v) {
    if (!demo && canvasEl.value) { demo = new DotArtDemo(canvasEl.value) }
    demo?.resize(); demo?.start()
  } else demo?.stop()
})
watch(style, (s) => demo?.setStyle(s))
watch(palette, (p) => demo?.setPalette(p))

const regenerate = () => demo?.regenerate()
</script>

<template>
  <div ref="rootEl" class="demo-stage">
    <canvas ref="canvasEl" class="demo-canvas"></canvas>
    <div class="demo-badge">{{ t('demo.hint') }}</div>
    <div class="toolbar" @pointerdown.stop>
      <label>
        <span class="lbl">{{ t('demo.dotart.style') }}</span>
        <select v-model="style" :aria-label="t('demo.dotart.style')">
          <option v-for="s in DotArtDemo.styles" :key="s" :value="s">{{ STYLE_LABELS[i18n.lang][s] }}</option>
        </select>
      </label>
      <label>
        <span class="lbl">{{ t('demo.dotart.palette') }}</span>
        <select v-model="palette" :aria-label="t('demo.dotart.palette')">
          <option v-for="p in DotArtDemo.palettes" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
      <button type="button" class="btn" @click="regenerate">{{ t('demo.reload') }}</button>
    </div>
  </div>
</template>

<style scoped>
.demo-canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
</style>
