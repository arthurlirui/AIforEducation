<script setup>
/** DemoDotArt — DotArtKit 交互缩影: 流派/配色切换 + 重新生成 + 指针扰动。 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { DotArtDemo } from '../../demos/DotArtDemo.js'
import { t } from '../../i18n.js'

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
import { i18n } from '../../i18n.js'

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
    <div class="controls" @pointerdown.stop>
      <label>
        <span class="lbl">{{ t('demo.dotart.style') }}</span>
        <select v-model="style">
          <option v-for="s in DotArtDemo.styles" :key="s" :value="s">
            {{ STYLE_LABELS[i18n.lang][s] }}
          </option>
        </select>
      </label>
      <label>
        <span class="lbl">{{ t('demo.dotart.palette') }}</span>
        <select v-model="palette">
          <option v-for="p in DotArtDemo.palettes" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
      <button class="btn" @click="regenerate">{{ t('demo.reload') }}</button>
    </div>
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
.demo-canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
.demo-badge {
  position: absolute; top: 10px; left: 12px;
  font-size: 11px; letter-spacing: 0.08em; color: var(--text-dim);
  background: rgba(10, 10, 15, 0.6); border: 1px solid var(--line-soft);
  border-radius: 999px; padding: 2px 10px; pointer-events: none;
}
.controls {
  position: absolute; left: 12px; bottom: 12px; right: 12px;
  display: flex; gap: 14px; align-items: center; flex-wrap: wrap;
}
.controls label { display: flex; align-items: center; gap: 6px; }
.lbl { font-size: 11px; color: var(--text-dim); }
select, .btn {
  background: rgba(10, 10, 15, 0.72);
  color: var(--text);
  border: 1px solid var(--line);
  border-radius: 6px;
  font-size: 12px;
  padding: 4px 10px;
  cursor: pointer;
  backdrop-filter: blur(4px);
}
select:hover, .btn:hover { border-color: var(--gold); }
.btn { color: var(--gold); }
</style>
