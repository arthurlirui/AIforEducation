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
const catalog = ref(null)
const stage = ref(null)
const visible = useVisible(stage)
const scene = shallowRef(null)
const video = ref(null)
const mediaTab = ref('film')
const status = ref('loading')
const errorMessage = ref('')
const playing = ref(false)
const videoError = ref('')
const currentTime = ref(0)
const duration = ref(8)
const shot = ref(0)
const activeView = ref('overview')
const style = ref('original')
const videoSrc = computed(() => catalog.value?.scenes.world.video || '/artilus/assets/starry-world.mp4')
const webmVideoSrc = computed(() => catalog.value?.scenes.world.webm || '/artilus/assets/starry-world.webm')
const shots = computed(() => [text.value.cameraOne, text.value.cameraTwo, text.value.cameraThree])
function changeStatus(value, message = '') { status.value = value; errorMessage.value = message }
function init() {
  if (scene.value || !catalog.value || !stage.value) return
  try {
    scene.value = new PaintingWorldScene(stage.value, { model: catalog.value.scenes.world.model, onStatus: changeStatus })
    scene.value.start()
  } catch (error) { changeStatus('error', error.message) }
}
function retry() { scene.value?.dispose(); scene.value = null; init() }
function switchMedia(value) {
  mediaTab.value = value
  if (value === 'film') { scene.value?.stop() }
  else { video.value?.pause(); playing.value = false; init(); scene.value?.start() }
}
async function togglePlay() {
  if (!video.value) return
  videoError.value = ''
  try {
    if (video.value.paused || video.value.ended) {
      if (video.value.ended) video.value.currentTime = 0
      await video.value.play()
    } else video.value.pause()
  } catch (error) {
    playing.value = false
    videoError.value = locale.value === 'zh' ? '视频未能播放，请重新尝试或切换到实时交互场景。' : 'The video could not play. Retry or switch to the interactive scene.'
  }
}
function onMetadata() { duration.value = video.value?.duration || 8 }
function updateProgress() {
  currentTime.value = video.value?.currentTime || 0
  playing.value = Boolean(video.value && !video.value.paused && !video.value.ended)
  shot.value = currentTime.value >= 5.4 ? 2 : currentTime.value >= 2.6 ? 1 : 0
}
function seek() { if (video.value) video.value.currentTime = Number(currentTime.value) }
function setShot(index) { shot.value = index; if (video.value) { video.value.currentTime = [0, 3.92, 7.82][index]; updateProgress() } }
function setView(value) { activeView.value = value; scene.value?.setView(value) }
function setStyle(value) { style.value = value; scene.value?.setStyle(value) }
function formatSeconds(seconds) { return `${Math.floor(seconds / 60)}:${Math.floor(seconds % 60).toString().padStart(2, '0')}` }
onMounted(async () => {
  try {
    catalog.value = await loadCurated()
    await nextTick()
    if (visible.value && mediaTab.value === 'interactive') init()
  } catch (error) { changeStatus('error', error.message) }
})
watch(visible, value => { if (value && mediaTab.value === 'interactive') { init(); scene.value?.start() } else scene.value?.stop() })
watch(mediaTab, async () => { await nextTick(); if (visible.value && mediaTab.value === 'interactive') init() })
onBeforeUnmount(() => { scene.value?.dispose(); video.value?.pause() })
</script>

<template>
  <ExperienceShell :step="text.animationStep" :title="text.animationTitle" :subtitle="text.animationSubtitle">
    <template #stage>
      <section class="animation-layout">
        <div>
          <div class="film-stage" :class="{ interactive: mediaTab === 'interactive' }">
            <video v-show="mediaTab === 'film'" ref="video" :poster="catalog?.scenes.world.poster" preload="metadata" playsinline controlslist="nodownload" @loadedmetadata="onMetadata" @timeupdate="updateProgress" @play="playing = true" @pause="playing = false" @ended="playing = false" @error="playing = false; videoError = locale === 'zh' ? '本地视频加载失败，请重新尝试。' : 'The local video could not be loaded.';"><source :src="webmVideoSrc" type="video/webm" /><source :src="videoSrc" type="video/mp4" /></video>
            <div v-show="mediaTab === 'interactive'" ref="stage" class="scene-canvas"></div>
            <div class="film-tag"><span :class="{ live: mediaTab === 'interactive' }"></span>{{ mediaTab === 'film' ? text.rendered : text.interactive }}</div>
            <SceneLoader v-if="mediaTab === 'interactive'" :status="status" :poster="catalog?.scenes.world.poster || '/artilus/assets/world-poster.png'" :error="errorMessage" @retry="retry" />
          </div>
          <div class="media-tabs">
            <button :class="{ active: mediaTab === 'film' }" @click="switchMedia('film')">{{ text.rendered }}</button>
            <button :class="{ active: mediaTab === 'interactive' }" @click="switchMedia('interactive')">{{ text.interactive }}</button>
          </div>
          <div class="video-controls" :inert="mediaTab !== 'film'">
            <button class="play-button" :aria-label="playing ? text.pauseVideo : text.play" @click="togglePlay">{{ playing ? 'Ⅱ' : '▶' }}</button>
            <button class="restart-button" @click="video.currentTime = 0; togglePlay">{{ text.restart }}</button>
            <span class="time">{{ formatSeconds(currentTime) }} / {{ formatSeconds(duration) }}</span>
            <input v-model="currentTime" type="range" :aria-label="text.scrub" min="0" :max="duration" step="0.01" @change="seek" />
            <a class="download" :href="videoSrc" download :title="text.downloadVideo">↓</a>
          </div>
          <p class="pipeline-note">{{ text.canvasNote }}</p>
          <p v-if="videoError" class="video-error" role="alert">{{ videoError }}</p>
        </div>
        <aside class="timeline-panel">
          <span class="control-label">{{ text.shot }}</span>
          <div class="shot-list">
            <button v-for="(label, index) in shots" :key="label" :class="{ active: shot === index }" @click="setShot(index)">
              <span class="shot-thumb"><img :src="`/artilus/assets/world-${['village', 'sky', 'expanded'][index]}.png`" :alt="label" /></span>
              <span><strong>{{ label }}</strong><small>{{ ['00:00', '00:04', '00:08'][index] }}</small></span>
            </button>
          </div>
          <div class="story-caption"><span class="section-label">{{ text.story }}</span><p>{{ locale === 'zh' ? '构图不是固定的答案，而是一次寻找关系的旅行。先观察前景的节奏，再探索村落与天空如何产生张力。' : 'Composition is not a fixed answer but a journey of relationships. Observe the foreground, village and sky as they create tension together.' }}</p></div>
          <div class="film-facts"><span>{{ text.clipInfo }}</span><span>{{ text.renderTag }}</span></div>
          <div v-if="mediaTab === 'interactive'" class="interactive-controls">
            <span class="control-label">{{ text.sceneViews }}</span>
            <div class="view-pills"><button v-for="item in [['overview', text.overview], ['cypress', text.cypress], ['village', text.village], ['sky', text.sky], ['expanded', text.expanded]]" :key="item[0]" :class="{ active: activeView === item[0] }" @click="setView(item[0])">{{ item[1] }}</button></div>
            <span class="control-label">VIEW PRESET</span>
            <div class="view-pills"><button v-for="preset in ['original', 'warm', 'moonlit']" :key="preset" :class="{ active: style === preset }" @click="setStyle(preset)">{{ preset }}</button></div>
          </div>
        </aside>
      </section>
      <section class="production-path">
        <span class="section-label">FROM SCENE TO STORY</span>
        <div class="path-steps">
          <article><span>01</span><h3>{{ locale === 'zh' ? '一幅原作' : 'One painting' }}</h3><p>{{ locale === 'zh' ? '从构图、层次、色彩与笔触中寻找空间语言。' : 'Read the composition, layers, palette and brushwork.' }}</p></article>
          <i>→</i><article><span>02</span><h3>{{ locale === 'zh' ? '一个场景' : 'One spatial world' }}</h3><p>{{ locale === 'zh' ? '用可编辑的 Blender 几何和纹理建立同源画境。' : 'Build an editable Blender scene with shared materials.' }}</p></article>
          <i>→</i><article><span>03</span><h3>{{ locale === 'zh' ? '一段叙事' : 'One new story' }}</h3><p>{{ locale === 'zh' ? '让镜头带领观看，让学生创造自己的观察路径。' : 'Guide the eye with a camera and let learners author their own route.' }}</p></article>
        </div>
      </section>
      <section class="artifact-row"><span class="version-label">ARTILUS STUDIO · BLENDER SOURCE</span><div><a :href="videoSrc" download class="button-tonal">{{ text.downloadVideo }} ↗</a><a :href="catalog?.scenes.world.blender" download class="button-tonal">{{ text.downloadBlend }} ↗</a></div></section>
      <footer class="next-station"><span>03 / 03</span><router-link :to="{ path: '/', hash: '#journey' }">{{ text.lastStation }} <strong>↗</strong></router-link></footer>
    </template>
  </ExperienceShell>
</template>

<style scoped>
.animation-layout { display: grid; grid-template-columns: minmax(0, 1fr) 310px; gap: 25px; }
.film-stage { position: relative; height: clamp(370px, 47vw, 553px); overflow: hidden; border-radius: 16px; background: #101d2c; box-shadow: 0 15px 44px rgba(6,25,36,.21); }
.film-stage video { width: 100%; height: 100%; object-fit: cover; background: #112c48; }
.scene-canvas { position: absolute; inset: 0; }
.scene-canvas :deep(canvas) { display: block; width: 100%; height: 100%; }
.film-tag { position: absolute; top: 15px; left: 15px; z-index: 3; display: inline-flex; align-items: center; gap: 7px; padding: 7px 11px; border: 1px solid rgba(227,237,237,.17); border-radius: 6px; background: rgba(11,30,40,.55); -webkit-backdrop-filter: blur(9px); backdrop-filter: blur(9px); color: #ebf2e7; font-size: 10px; pointer-events: none; }
.film-tag > span { width: 5px; height: 5px; border-radius: 50%; background: #ffcf7a; }
.film-tag > span.live { background: #40c0b3; }
.media-tabs { display: inline-flex; margin-top: 13px; padding: 3px; border-radius: 7px; background: var(--surface-low); }
.media-tabs button { padding: 6px 12px; border: 0; border-radius: 5px; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.media-tabs button.active { background: var(--primary-container); color: var(--on-primary-container); }
.video-controls { display: flex; align-items: center; gap: 12px; margin-top: 14px; }
.video-controls[inert="true"] { opacity: .45; }
.play-button { width: 32px; height: 32px; border: 0; border-radius: 50%; background: var(--primary); color: var(--on-primary); cursor: pointer; font-size: 12px; }
.restart-button { border: 0; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.time { color: var(--text-faint); font-family: var(--font-mono); font-size: 9px; white-space: nowrap; }
.video-controls input { width: 100%; accent-color: var(--primary); cursor: pointer; }
.download { display: inline-flex; align-items: center; justify-content: center; width: 30px; height: 30px; border: 1px solid var(--line-soft); border-radius: 7px; font-size: 19px; }
.download:hover { color: var(--primary); text-decoration: none; }
.video-error { margin: 9px 0 0; color: var(--secondary); font-size: 12px; }
.pipeline-note { max-width: 730px; margin: 16px 0 0; color: var(--text-faint); font-size: 10px; line-height: 1.8; }
.timeline-panel { padding-left: 3px; }
.control-label { display: block; color: var(--text-faint); font-size: 10px; letter-spacing: .1em; }
.shot-list { display: flex; flex-direction: column; gap: 11px; margin-top: 15px; }
.shot-list > button { display: flex; align-items: center; gap: 13px; padding: 9px; border: 1px solid transparent; border-radius: 10px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.shot-list > button.active { background: var(--primary-soft); border-color: var(--line-soft); }
.shot-thumb { width: 75px; height: 53px; border-radius: 6px; overflow: hidden; }
.shot-thumb img { width: 100%; height: 100%; object-fit: cover; opacity: .8; }
.shot-list > button > span:last-child { display: flex; flex-direction: column; gap: 7px; }
.shot-list strong { font-size: 11px; font-weight: 600; }
.shot-list small { color: var(--text-faint); font-family: var(--font-mono); font-size: 9px; }
.story-caption { margin-top: 24px; padding-top: 21px; border-top: 1px solid var(--line-soft); }
.section-label { color: var(--secondary); font-size: 9px; letter-spacing: .12em; }
.story-caption p { color: var(--text-dim); font-size: 12px; line-height: 1.8; }
.film-facts { display: flex; flex-direction: column; gap: 5px; margin-top: 14px; color: var(--text-faint); font-size: 9px; }
.interactive-controls { margin-top: 22px; padding-top: 19px; border-top: 1px solid var(--line-soft); }
.view-pills { display: flex; flex-wrap: wrap; gap: 7px; margin: 12px 0 17px; }
.view-pills button { padding: 6px 9px; border: 1px solid var(--line-soft); border-radius: 6px; background: transparent; color: var(--text-faint); font-size: 9px; cursor: pointer; }
.view-pills button.active { color: var(--primary); border-color: var(--primary); }
.production-path { margin-top: 39px; }
.path-steps { display: grid; grid-template-columns: 1fr 32px 1fr 32px 1fr; align-items: center; margin-top: 20px; }
.path-steps article { min-height: 132px; padding: 21px; border-radius: 13px; background: var(--surface-low); }
.path-steps article > span { color: var(--primary); font-family: var(--font-mono); font-size: 10px; }
.path-steps h3 { margin: 8px 0; font-size: 21px; font-weight: 600; }
.path-steps p { margin: 0; color: var(--text-dim); font-size: 11px; line-height: 1.85; }
.path-steps > i { text-align: center; color: var(--primary); font-style: normal; }
.artifact-row { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-top: 27px; }
.artifact-row > div { display: flex; flex-wrap: wrap; gap: 9px; }
.artifact-row a { min-height: 36px; padding: 8px 13px; font-size: 11px; }
.version-label { color: var(--text-faint); font-size: 9px; letter-spacing: .1em; }
.next-station { display: flex; align-items: center; justify-content: space-between; margin: 34px 0; padding-top: 24px; border-top: 1px solid var(--line-soft); }
.next-station > span { color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.next-station a { color: var(--text); font-size: 14px; }
.next-station strong { margin-left: 15px; color: var(--primary); font-weight: 400; }
@media (max-width: 950px) { .animation-layout { grid-template-columns: minmax(0, 1fr) 270px; gap: 18px; } .film-stage { height: clamp(350px, 52vw, 500px); } }
@media (max-width: 770px) { .animation-layout { grid-template-columns: 1fr; } .film-stage { height: auto; aspect-ratio: 16/9; } .timeline-panel { padding-top: 10px; } .shot-list { flex-direction: row; gap: 8px; } .shot-list > button { flex: 1; flex-direction: column; gap: 7px; align-items: flex-start; padding: 7px; } .shot-thumb { width: 100%; height: auto; aspect-ratio: 16/9; } .shot-list strong { font-size: 10px; } .path-steps { gap: 10px; grid-template-columns: 1fr; } .path-steps > i { transform: rotate(90deg); } .path-steps article { min-height: 0; } .artifact-row { align-items: flex-start; flex-direction: column; gap: 18px; } }
@media (max-width: 440px) { .pipeline-note { font-size: 9px; } .video-controls { flex-wrap: wrap; gap: 8px; } .video-controls input { flex-basis: 100%; order: 10; } .shot-list strong { font-size: 9px; } .shot-list > button { gap: 5px; } }
</style>
