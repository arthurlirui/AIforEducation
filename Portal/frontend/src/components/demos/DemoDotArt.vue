<script setup>
/**
 * DemoDotArt — DotArtKit 在线实验台: 三个标签页。
 *   2d    浏览器内 Canvas 波点生成器 (5 流派 × 4 配色, 指针扰动)
 *   3d    Three.js 波点雕塑 (浮雕 / 球面叶序 / 体波点云 / 无限镜屋)
 *   cloud 云端高清生成 (上传图片 → 后端真跑 DotArtKit → 展示/下载)
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { DotArtDemo } from '../../demos/DotArtDemo.js'
import DemoDotSculpt from './DemoDotSculpt.vue'
import DotArtCloudPanel from './DotArtCloudPanel.vue'
import { i18n, t } from '../../i18n.js'

const rootEl = ref(null)
const visible = useVisible(rootEl)
const canvasEl = ref(null)
let demo = null

const tab = ref('2d')
const TABS = ['2d', '3d', 'cloud']

const style = ref('stipple')
const palette = ref('night')

const STYLE_LABELS = {
  zh: { seurat: '点彩派', stipple: 'Secord 点绘', vogel: '黄金叶序', benday: 'Ben-Day 网点', polka: '草间弥生' },
  en: { seurat: 'Seurat', stipple: 'Secord stipple', vogel: 'Vogel phyllotaxis', benday: 'Ben-Day', polka: 'Kusama polka' },
}

// 2D 引擎只在实际可见 (标签激活 + 区块进入视口) 时运转
function ensure2d() {
  if (demo || !canvasEl.value) return
  demo = new DotArtDemo(canvasEl.value)
  demo.setStyle(style.value)
  demo.setPalette(palette.value)
}

onMounted(() => { if (visible.value && tab.value === '2d') { ensure2d(); demo?.start() } })
onBeforeUnmount(() => { demo?.dispose(); demo = null })

watch(visible, (v) => { if (!v) demo?.stop() })
watch(tab, (now) => {
  if (now === '2d' && visible.value) { ensure2d(); demo?.resize(); demo?.start() }
  else demo?.stop()
})

watch(style, (s) => demo?.setStyle(s))
watch(palette, (p) => demo?.setPalette(p))

const regenerate = () => demo?.regenerate()
</script>

<template>
  <div ref="rootEl" class="demo-stage dotart-lab">
    <div class="lab-tabs" @pointerdown.stop>
      <button
        v-for="x in TABS" :key="x" type="button"
        :class="{ active: tab === x }" @click="tab = x"
      >{{ t(`demo.dotart.tab_${x}`) }}</button>
    </div>

    <!-- 2D 波点画布 -->
    <div v-show="tab === '2d'" class="lab-pane">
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

    <!-- 3D 波点雕塑 -->
    <div v-show="tab === '3d'" class="lab-pane">
      <DemoDotSculpt />
    </div>

    <!-- 云端高清生成 -->
    <div v-show="tab === 'cloud'" class="lab-pane">
      <DotArtCloudPanel />
    </div>
  </div>
</template>

<style scoped>
.dotart-lab { background: var(--surface-low); }
.lab-pane { position: absolute; inset: 0; }
.lab-pane .demo-canvas { position: absolute; inset: 0; width: 100%; height: 100%; }

.lab-tabs {
  position: absolute;
  z-index: 4;
  top: 14px;
  left: 50%;
  display: flex;
  gap: 4px;
  padding: 4px;
  border-radius: 999px;
  background: rgba(30, 32, 37, 0.86);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
  transform: translateX(-50%);
}
.lab-tabs button {
  min-height: 34px;
  padding: 6px 16px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: #c5c6d0;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
.lab-tabs button.active { background: var(--primary); color: var(--on-primary); }
.lab-tabs button:not(.active):hover { color: #ffffff; background: rgba(255, 255, 255, 0.08); }

@media (max-width: 640px) {
  .lab-tabs { top: auto; bottom: 12px; }
  .lab-pane :deep(.toolbar) { bottom: 64px; }
  .cloud-panel { padding-bottom: 72px; }
}
</style>
