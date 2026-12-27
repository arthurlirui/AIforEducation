<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { loadCurated } from '../../artilus/content.js'
import { artilusText } from '../../artilus/text.js'
import { useVisible } from '../../composables/useVisible.js'
import ExperienceShell from '../../components/artilus/ExperienceShell.vue'
import SceneLoader from '../../components/artilus/SceneLoader.vue'
import { PaintingWorldScene } from '../../three/PaintingWorldScene.js'

const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const stage = ref(null)
const visible = useVisible(stage)
const catalog = ref(null)
const scene = shallowRef(null)
const status = ref('loading')
const errorMessage = ref('')
const mode = ref('world')
const view = ref('overview')
const style = ref('original')
const starry = computed(() => catalog.value?.artworks.find(a => a.id === 'starry-night'))
const palettes = ['#0B1B3F', '#163B46', '#4A7FB5', '#98BFCC', '#F5D76E']
const views = computed(() => [
  { id: 'overview', label: text.value.overview }, { id: 'cypress', label: text.value.cypress },
  { id: 'village', label: text.value.village }, { id: 'sky', label: text.value.sky },
  { id: 'expanded', label: text.value.expanded },
])
function changeStatus(value, message = '') { status.value = value; errorMessage.value = message }
function init() {
  if (scene.value || !catalog.value || !stage.value) return
  try {
    scene.value = new PaintingWorldScene(stage.value, { model: catalog.value.scenes.world.model, onStatus: changeStatus })
    scene.value.setStyle(style.value)
    scene.value.start()
  } catch (error) { changeStatus('error', error.message) }
}
function setMode(value) {
  mode.value = value
  if (value === 'expanded') setView('expanded')
  if (value === 'world') { view.value = 'overview'; scene.value?.setView('overview') }
}
function setView(value) {
  view.value = value
  scene.value?.setView(value)
  if (mode.value === 'original') mode.value = 'world'
}
function setStyle(value) { style.value = value; scene.value?.setStyle(value) }
function retry() { if (scene.value) scene.value.dispose(); scene.value = null; init() }
onMounted(async () => {
  try {
    catalog.value = await loadCurated()
    await nextTick()
    if (visible.value) init()
  } catch (error) { changeStatus('error', error.message) }
})
watch(visible, value => {
  if (value) { init(); scene.value?.start() }
  else scene.value?.stop()
})
watch(mode, value => {
  if (value === 'original') scene.value?.stop()
  else { init(); scene.value?.start() }
})
onBeforeUnmount(() => { scene.value?.dispose(); scene.value = null })
</script>

<template>
  <ExperienceShell :step="text.reimagineStep" :title="text.reimagineTitle" :subtitle="text.reimagineSubtitle">
    <template #stage>
      <section class="world-layout">
        <div>
          <div class="world-stage">
            <div v-show="mode !== 'original'" ref="stage" class="scene-canvas"></div>
            <div v-if="mode === 'original' && starry" class="original-image"><img :src="starry.image" :alt="locale === 'zh' ? starry.title_zh : starry.title_en" /><span>{{ text.original }} · VINCENT VAN GOGH, 1889</span></div>
            <SceneLoader v-if="mode !== 'original'" :status="status" :poster="catalog?.scenes.world.poster || '/artilus/assets/world-poster.png'" :error="errorMessage" @retry="retry" />
          </div>
          <div class="scene-info"><span class="live-dot"></span>{{ text.orbitHelp }}<span class="render-label">{{ text.reinterpretation }}</span></div>
        </div>
        <aside class="world-controls">
          <div class="control-section">
            <span class="control-label">{{ text.sceneLegend }}</span>
            <div class="mode-tabs">
              <button v-for="value in ['original', 'world', 'expanded']" :key="value" :class="{ active: mode === value }" @click="setMode(value)">{{ text[value] }}</button>
            </div>
          </div>
          <div class="control-section">
            <span class="control-label">{{ text.sceneViews }}</span>
            <div class="view-list">
              <button v-for="(item, index) in views" :key="item.id" :class="{ active: view === item.id && mode !== 'original' }" @click="setView(item.id)"><span>0{{ index + 1 }}</span>{{ item.label }}<i>↗</i></button>
            </div>
          </div>
          <div class="control-section">
            <span class="control-label">VIEW PRESET / 视图预设</span>
            <div class="preset-buttons"><button v-for="preset in ['original', 'warm', 'moonlit']" :key="preset" :class="{ active: style === preset }" @click="setStyle(preset)">{{ preset.toUpperCase() }}</button></div>
          </div>
          <div class="control-section color-language">
            <span class="control-label">{{ text.palette }}</span>
            <div class="palette"><span v-for="color in palettes" :key="color" :style="{ background: color }" :title="color"></span></div>
            <p>THE STARRY NIGHT / 1889<br />{{ locale === 'zh' ? '取自画面参考的观察色板' : 'A reference palette from the painting' }}</p>
          </div>
        </aside>
      </section>
      <section class="spatial-story">
        <div class="story-intro"><span class="section-label">SPATIAL READING</span><h2>{{ text.layers }}</h2><p>{{ locale === 'zh' ? '把传统构图知识变成可操作的空间探索，观察因此不再停留在“这幅画里有什么”。' : 'Turn the spatial language of painting into an explorable, three-dimensional landscape.' }}</p></div>
        <div class="layer-grid">
          <article><span>01</span><h3>{{ text.layerForeground }}</h3><p>{{ locale === 'zh' ? '深色、向上、充满力量。它把大地的生命感伸向天空。' : 'Dark, ascending and full of life, the cypress connects the earth with the restless sky.' }}</p><button @click="setView('cypress')">{{ text.cypress }} ↗</button></article>
          <article><span>02</span><h3>{{ text.layerMiddle }}</h3><p>{{ locale === 'zh' ? '秩序、灯光与人间的宁静，和天空形成柔和而有力的对照。' : 'Order, warm light and quiet human presence contrast with the tumultuous sky.' }}</p><button @click="setView('village')">{{ text.village }} ↗</button></article>
          <article><span>03</span><h3>{{ text.layerBackground }}</h3><p>{{ locale === 'zh' ? '旋转的笔触不只表现星空，也让时间、空间和情绪彼此交织。' : 'Moving brushstrokes make the sky a place where time, space and emotion intertwine.' }}</p><button @click="setView('sky')">{{ text.sky }} ↗</button></article>
        </div>
      </section>
      <section class="artifact-row">
        <div><span class="artifact-icon">⬡</span><strong>{{ text.trueModel }}</strong><small>{{ text.reinterpretation }}</small></div>
        <div class="artifact-actions"><a :href="catalog?.scenes.world.model" download class="button-tonal">{{ text.downloadModel }} ↗</a><a :href="catalog?.scenes.world.blender" download class="button-tonal">{{ text.downloadBlend }} ↗</a></div>
      </section>
      <footer class="next-station"><span>02 / 03</span><router-link to="/experience/animation">{{ text.animation }} <strong>↗</strong></router-link></footer>
    </template>
  </ExperienceShell>
</template>

<style scoped>
.world-layout { display: grid; grid-template-columns: minmax(0, 1fr) 298px; gap: 25px; }
.world-stage { position: relative; height: clamp(420px, 52vw, 650px); border-radius: 18px; overflow: hidden; background: #112c48; box-shadow: 0 18px 50px rgba(9,32,48,.22); }
.scene-canvas { position: absolute; inset: 0; }
.scene-canvas :deep(canvas) { display: block; width: 100%; height: 100%; }
.original-image { display: flex; align-items: center; flex-direction: column; justify-content: center; height: 100%; gap: 14px; padding: 25px; background: #102c32; }
.original-image img { max-width: 100%; max-height: calc(100% - 27px); border: 9px solid #a7935c; box-shadow: 0 3px 16px #0c212b; }
.original-image > span { color: #d2c7a1; font-family: var(--font-mono); font-size: 9px; letter-spacing: .1em; }
.scene-info { display: flex; align-items: center; flex-wrap: wrap; gap: 9px; margin-top: 14px; color: var(--text-faint); font-size: 11px; }
.live-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--primary); }
.render-label { margin-left: auto; font-size: 9px; }
.world-controls { padding-top: 6px; }
.control-section { margin-bottom: 25px; }
.control-label { display: block; margin-bottom: 12px; color: var(--text-faint); font-size: 10px; letter-spacing: .09em; }
.mode-tabs { display: grid; grid-template-columns: repeat(3, 1fr); border: 1px solid var(--line-soft); border-radius: 9px; overflow: hidden; }
.mode-tabs button { min-height: 40px; padding: 7px 7px; border: 0; background: transparent; color: var(--text-faint); cursor: pointer; font-size: 11px; }
.mode-tabs button.active { background: var(--primary-container); color: var(--on-primary-container); }
.view-list { display: flex; flex-direction: column; gap: 3px; }
.view-list button { display: flex; align-items: center; gap: 12px; padding: 12px 10px; border: 0; border-bottom: 1px solid var(--line-soft); background: transparent; color: var(--text-dim); cursor: pointer; font-size: 12px; text-align: left; }
.view-list button > span { color: var(--text-faint); font-family: var(--font-mono); font-size: 9px; }
.view-list button > i { margin-left: auto; color: var(--primary); font-style: normal; }
.view-list button.active { color: var(--primary); background: var(--primary-soft); }
.preset-buttons { display: flex; gap: 5px; }
.preset-buttons button { padding: 7px 8px; border: 1px solid var(--line-soft); border-radius: 5px; background: transparent; color: var(--text-faint); cursor: pointer; font-size: 9px; }
.preset-buttons button.active { color: var(--primary); border-color: var(--primary); }
.palette { display: flex; gap: 10px; margin: 15px 0; }
.palette > span { width: 29px; height: 29px; border: 2px solid var(--surface-low); border-radius: 50%; box-shadow: 0 0 0 1px var(--line-soft); }
.color-language p { margin: 0; color: var(--text-faint); font-size: 9px; line-height: 1.8; }
.spatial-story { display: grid; grid-template-columns: .78fr 1.75fr; gap: 32px; align-items: start; margin-top: 54px; padding: 35px 0; border-top: 1px solid var(--line-soft); }
.section-label { color: var(--secondary); font-size: 9px; letter-spacing: .13em; }
.story-intro h2 { margin: 13px 0 12px; font-size: 26px; letter-spacing: -.03em; }
.story-intro p { margin: 0; color: var(--text-dim); font-size: 13px; line-height: 1.8; }
.layer-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; }
.layer-grid article > span { color: var(--primary); font-family: var(--font-mono); font-size: 10px; }
.layer-grid h3 { margin: 15px 0 10px; font-size: 16px; }
.layer-grid p { color: var(--text-dim); font-size: 12px; line-height: 1.9; }
.layer-grid button { margin-top: 10px; padding: 0; border: 0; background: transparent; color: var(--primary); font-size: 11px; cursor: pointer; }
.artifact-row { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 22px 24px; border-radius: 14px; background: var(--surface-low); }
.artifact-row > div:first-child { display: grid; grid-template-columns: 37px 1fr; gap: 3px 12px; align-items: center; }
.artifact-icon { grid-row: 1 / 3; font-size: 30px; color: var(--primary); }
.artifact-row strong { font-size: 13px; }
.artifact-row small { color: var(--text-faint); font-size: 10px; }
.artifact-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.artifact-actions a { min-height: 36px; padding: 8px 12px; font-size: 11px; }
.next-station { display: flex; align-items: center; justify-content: space-between; margin: 38px 0 32px; padding-top: 24px; border-top: 1px solid var(--line-soft); }
.next-station > span { color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.next-station a { display: flex; align-items: center; gap: 20px; font-size: 15px; color: var(--text); }
.next-station a:hover { color: var(--primary); text-decoration: none; }
.next-station a strong { color: var(--primary); font-weight: 400; font-size: 23px; }
@media (max-width: 1100px) { .world-layout { grid-template-columns: minmax(0, 1fr) 250px; gap: 20px; } .spatial-story { grid-template-columns: 1fr; } }
@media (max-width: 790px) { .world-layout { grid-template-columns: 1fr; } .world-stage { height: clamp(350px, 70vw, 560px); } .world-controls { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; } .control-section { margin: 0; } .layer-grid { gap: 18px; } .scene-info { display: block; } .render-label { display: block; margin: 7px 0 0; } }
@media (max-width: 500px) { .world-stage { height: 440px; border-radius: 12px; } .world-controls { gap: 12px; } .mode-tabs button { font-size: 10px; padding: 4px; } .layer-grid { grid-template-columns: 1fr; } .layer-grid h3 { margin: 8px 0; } .layer-grid p { margin: 7px 0; } .layer-grid button { margin: 0; } .artifact-row { display: block; padding: 17px; } .artifact-actions { margin-top: 18px; } .preset-buttons { flex-wrap: wrap; } }
</style>
