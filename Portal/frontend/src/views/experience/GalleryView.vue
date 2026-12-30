<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useVisible } from '../../composables/useVisible.js'
import { useTourTimeline } from '@artrealm/composables/useTourTimeline.js'
import { MuseumScene } from '../../three/MuseumScene.js'
import { loadCurated } from '../../artilus/content.js'
import { artilusText } from '../../artilus/text.js'
import { gallery as fetchMarketGallery } from '../../api/market.js'
import ExperienceShell from '../../components/artilus/ExperienceShell.vue'
import SceneLoader from '../../components/artilus/SceneLoader.vue'
import ArtworkInfoDialog from '../../components/artilus/ArtworkInfoDialog.vue'

const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const route = useRoute()
const router = useRouter()
const stage = ref(null)
const stageVisible = useVisible(stage, { threshold: .05 })
const catalog = ref(null)
const chapters = ref([])
const status = ref('loading')
const errorMessage = ref('')
const selected = ref(null)
const detailArtwork = ref(null)
const booths = ref([])
const selectedInstallation = ref(null)
const appreciationOpen = ref(false)
const activeQuiz = ref(false)
const freeMoveActive = ref(false)
const freeMoveMode = ref('')
const quizIndex = ref(0)
const answer = ref(null)
let scene
let clock
const tour = useTourTimeline(chapters, { onTourEnd: () => { activeQuiz.value = true; answer.value = null; quizIndex.value = 0 } })
const starry = computed(() => catalog.value?.artworks.find(a => a.id === 'starry-night'))
const currentQuiz = computed(() => catalog.value?.quiz?.[quizIndex.value])

function formatPrice(cents) {
  const value = Number(cents) || 0
  return `¥${(value / 100).toLocaleString('zh-CN', { maximumFractionDigits: value % 100 ? 2 : 0 })}`
}
function statusChanged(value, message = '') {
  status.value = value
  errorMessage.value = message
  if (value === 'ready' && tour.playing.value && selected.value) scene?.focusArtwork(selected.value)
}
function chooseArtwork(art, focus = true, showAppreciation = false) {
  selected.value = art
  selectedInstallation.value = null
  appreciationOpen.value = showAppreciation
  if (focus) scene?.focusArtwork(art)
  if (tour.playing.value || tour.progress.value > 0) { tour.pause(); tour.goto(0) }
}
function chooseBooth(installation, focus = true) {
  selectedInstallation.value = installation
  appreciationOpen.value = false
  if (focus) scene?.focusSlot(installation.slot)
  if (tour.playing.value || tour.progress.value > 0) { tour.pause(); tour.goto(0) }
}
function openArtworkInfo(art) {
  if (!art) return
  detailArtwork.value = art
}
function closeArtworkInfo() {
  detailArtwork.value = null
}
function focusArtworkFromInfo(id) {
  const art = catalog.value?.artworks.find(item => item.id === id)
  if (!art) return
  detailArtwork.value = null
  chooseArtwork(art, true, false)
}
async function loadBooths() {
  try {
    booths.value = await fetchMarketGallery()
    scene?.setInstallations(booths.value)
  } catch { booths.value = [] }
}
function startTour() {
  if (!catalog.value || scene?.disposed) return
  tour.start()
  selectChapter()
}
function selectChapter() {
  const star = starry.value
  if (!star) return
  selected.value = star
  appreciationOpen.value = false
  scene?.focusArtwork(star)
}
function returnEntrance() {
  tour.goto(0)
  tour.pause()
  if (starry.value) selected.value = starry.value
  scene?.returnToEntrance()
}
async function initScene() {
  if (scene) { scene.dispose(); scene = null }
  freeMoveActive.value = false
  freeMoveMode.value = ''
  if (!catalog.value || !stage.value) return
  try {
    scene = new MuseumScene(stage.value, {
      model: catalog.value.scenes.gallery.model,
      artworks: catalog.value.artworks,
      bounds: catalog.value.bounds,
      benches: catalog.value.benches,
      installations: booths.value,
      onStatus: statusChanged,
      onSelect: (art, context) => {
        chooseArtwork(art, false, context?.source === 'appreciation')
        if (context?.source === 'appreciation') openArtworkInfo(art)
      },
      onSelectInstallation: (installation, slot) => chooseBooth({ ...installation, slot: installation.slot || slot }, false),
      onFreeMoveChange: state => {
        freeMoveActive.value = Boolean(state?.active)
        freeMoveMode.value = state?.mode || ''
      },
    })
    scene.setOverlayOpen(Boolean(detailArtwork.value))
    scene.start()
  } catch (error) { statusChanged('error', error.message) }
}
onMounted(async () => {
  try {
    catalog.value = await loadCurated()
    chapters.value = catalog.value.chapters
    selected.value = catalog.value.artworks[0]
    await loadBooths()
    await nextTick()
    if (stageVisible.value) await initScene()
    if (route.query.tour === '1') startTour()
    clock = window.setInterval(() => tour.tick(100), 100)
  } catch (error) { statusChanged('error', error.message) }
})
watch(detailArtwork, value => scene?.setOverlayOpen(Boolean(value)))
watch(stageVisible, value => {
  if (value) {
    initScene().then(() => scene?.start())
    scene?.start()
  } else {
    scene?.stop()
    if (tour.playing.value) tour.pause()
  }
})
watch(() => tour.chapterIndex.value, selectChapter)
onBeforeUnmount(() => { window.clearInterval(clock); tour.pause(); scene?.dispose(); scene = null })
</script>

<template>
  <ExperienceShell :step="text.galleryStep" :title="text.galleryTitle" :subtitle="text.gallerySubtitle">
    <template #stage>
      <section class="gallery-layout">
        <div class="stage-column">
          <div class="scene-stage" aria-label="Artilus museum experience">
            <div ref="stage" class="scene-canvas"></div>
            <div class="corner-label"><span></span>ARTILUS MUSEUM<small>{{ text.ready }}</small></div>
            <SceneLoader :status="status" :poster="catalog?.scenes.gallery.poster || '/artilus/assets/gallery-poster.png'" :error="errorMessage" @retry="initScene" />
            <div class="touch-walk" aria-label="Touch movement controls">
              <button class="forward" aria-label="Walk forward" @pointerdown="scene?.setWalk('forward', true)" @pointerup="scene?.setWalk('forward', false)" @pointerleave="scene?.setWalk('forward', false)">↑</button>
              <button class="left" aria-label="Walk left" @pointerdown="scene?.setWalk('left', true)" @pointerup="scene?.setWalk('left', false)" @pointerleave="scene?.setWalk('left', false)">←</button>
              <button class="back" aria-label="Walk backward" @pointerdown="scene?.setWalk('back', true)" @pointerup="scene?.setWalk('back', false)" @pointerleave="scene?.setWalk('back', false)">↓</button>
              <button class="right" aria-label="Walk right" @pointerdown="scene?.setWalk('right', true)" @pointerup="scene?.setWalk('right', false)" @pointerleave="scene?.setWalk('right', false)">→</button>
            </div>
          </div>
          <div class="scene-toolbar">
            <div class="hint">
              <span class="drag-icon" aria-hidden="true">⌘</span>
              {{ freeMoveMode === 'drag' ? text.controlsDragFallback : text.controlsDetail }}
            </div>
            <div class="buttons">
              <button class="button-tonal" :disabled="status !== 'ready'" @click="returnEntrance">{{ text.returnView }}</button>
              <button
                class="button-tonal" :class="{ active: freeMoveActive }" :aria-pressed="freeMoveActive"
                :disabled="status !== 'ready'" @click="scene?.togglePointerLock()"
              >
                {{ freeMoveActive ? text.exitControls : text.controls }}
              </button>
              <button class="button-primary" :disabled="status !== 'ready'" @click="startTour">{{ text.tour }}</button>
            </div>
          </div>
          <p class="mobile-hint">{{ text.patience }}</p>
        </div>

        <aside class="visitor-panel">
          <section v-if="tour.playing.value || tour.progress.value > 0" class="tour-panel">
            <div class="panel-eyebrow"><span class="live-dot"></span>{{ text.progress }}</div>
            <div class="tour-chapter">{{ text.chapter }} {{ tour.chapterIndex.value + 1 }} / {{ chapters.length }}</div>
            <h2>{{ tour.currentChapter.value?.title }}</h2>
            <p class="chapter-subtitle">{{ tour.currentChapter.value?.subtitle }}</p>
            <p class="chapter-copy">{{ tour.currentChapter.value?.text }}</p>
            <div class="progress-track"><span :style="{ width: `${tour.progress.value * 100}%` }"></span></div>
            <div class="tour-actions">
              <button :disabled="tour.chapterIndex.value === 0" @click="tour.prev()">{{ text.previous }}</button>
              <button @click="tour.playing.value ? tour.pause() : tour.resume()">{{ tour.playing.value ? text.pause : text.resume }}</button>
              <button @click="tour.next()">{{ text.next }}</button>
            </div>
            <button class="end-tour" @click="activeQuiz = true; tour.pause(); answer = null; quizIndex = 0">{{ text.endTour }} →</button>
          </section>
          <template v-else>
            <div class="panel-eyebrow">{{ text.catalog }} <span>{{ String(catalog?.artworks.length || 0).padStart(2, '0') }}</span></div>
            <div class="work-list">
              <button v-for="(art, index) in catalog?.artworks || []" :key="art.id" :class="{ active: selected?.id === art.id && !selectedInstallation }" @click="chooseArtwork(art)">
                <img :src="art.image" :alt="locale === 'zh' ? art.title_zh : art.title_en" />
                <span><strong>{{ locale === 'zh' ? art.title_zh : art.title_en }}</strong><small>{{ locale === 'zh' ? art.artist_zh : art.artist_en }}</small></span>
                <i>0{{ index + 1 }}</i>
              </button>
            </div>
            <section class="booth-section">
              <div class="booth-head">
                <span>GUEST BOOTHS · {{ text.marketGuestBooths }}</span>
                <router-link to="/experience/market">{{ text.marketRentYourBooth }} ↗</router-link>
              </div>
              <div v-if="booths.length" class="booth-list">
                <button v-for="inst in booths" :key="inst.id" :class="{ active: selectedInstallation?.id === inst.id }" @click="chooseBooth(inst)">
                  <img :src="inst.image_url" :alt="inst.title" />
                  <span><strong>{{ inst.title }}</strong><small>{{ inst.artist_name }} · {{ formatPrice(inst.price_cents) }}<template v-if="inst.status === 'sold'"> · {{ text.marketSoldBadge }}</template></small></span>
                </button>
              </div>
              <router-link v-else class="booth-empty" to="/experience/market">{{ text.marketRentYourBooth }} ↗</router-link>
            </section>
            <section v-if="selectedInstallation" class="lesson-card booth-card">
              <p class="lesson-no">GUEST BOOTH · {{ selectedInstallation.slot?.[locale === 'zh' ? 'label_zh' : 'label_en'] || selectedInstallation.slot_id }}</p>
              <h2>{{ selectedInstallation.title }}</h2>
              <p class="lesson-about">{{ selectedInstallation.artist_name }}</p>
              <img class="booth-preview" :src="selectedInstallation.image_url" :alt="selectedInstallation.title" />
              <p>{{ selectedInstallation.description }}</p>
              <p class="booth-price">{{ formatPrice(selectedInstallation.price_cents) }}<span v-if="selectedInstallation.status === 'sold'"> · {{ text.marketSoldBadge }}</span></p>
              <router-link class="button-tonal booth-cta" :to="{ path: '/experience/market', query: { buy: selectedInstallation.id } }">{{ text.marketViewInMarket }} ↗</router-link>
              <button class="read-source" @click="selectedInstallation = null">{{ text.marketBackToArtworks }}</button>
            </section>
            <section v-else-if="selected" class="lesson-card">
              <p class="lesson-no">CURRENT VIEW · {{ selected.year }}</p>
              <h2>{{ locale === 'zh' ? selected.title_zh : selected.title_en }}</h2>
              <p class="lesson-about">{{ selected.collection }}</p>
              <button
                class="appreciation-toggle" :aria-expanded="appreciationOpen" aria-controls="artwork-appreciation"
                @click="appreciationOpen = !appreciationOpen"
              >
                {{ appreciationOpen ? text.hideAppreciation : text.readAppreciation }}
                <span aria-hidden="true">{{ appreciationOpen ? '−' : '↗' }}</span>
              </button>
              <section v-if="appreciationOpen" id="artwork-appreciation" class="appreciation" :aria-label="text.readAppreciation">
                <p class="appreciation-kicker">{{ text.artAbout }}</p>
                <article v-for="part in selected.appreciation?.sections || []" :key="part.id">
                  <h3>{{ locale === 'zh' ? part.title_zh : part.title_en }}</h3>
                  <p>{{ locale === 'zh' ? part.text_zh : part.text_en }}</p>
                </article>
              </section>
              <h3 class="observation-title">{{ text.artTask }}</h3>
              <p>{{ locale === 'zh' ? selected.lesson_zh : selected.lesson_en }}</p>
              <button class="read-source" @click="scene?.focusArtwork(selected)">{{ text.focus }} ↗</button>
              <button class="read-source dossier-entry" @click="openArtworkInfo(selected)">{{ text.plaqueDetails }} ↗</button>
              <details class="rights">
                <summary>{{ text.rights }}</summary>
                <p>{{ locale === 'zh' ? selected.rights_zh : selected.rights_en }}</p>
                <a v-if="selected.source_url" :href="selected.source_url" target="_blank" rel="noreferrer">{{ text.source }} ↗</a>
              </details>
            </section>
          </template>
        </aside>
      </section>
      <footer class="next-station">
        <div class="station-line"><span>01 / 03</span><i></i><span class="dot"></span></div>
        <router-link to="/experience/reimagine">{{ text.nextStation }} <strong>↗</strong></router-link>
      </footer>
    </template>
  </ExperienceShell>

  <ArtworkInfoDialog v-if="detailArtwork" :artwork="detailArtwork" @close="closeArtworkInfo" @focus-artwork="focusArtworkFromInfo" />

  <div v-if="activeQuiz" class="quiz-overlay" role="dialog" aria-modal="true" :aria-label="text.quiz" @keydown.esc="activeQuiz = false">
    <section class="quiz-card">
      <button class="quiz-close" :aria-label="text.close" @click="activeQuiz = false">×</button>
      <p class="quiz-label">{{ text.quiz }}</p>
      <img v-if="starry" :src="starry.image" :alt="locale === 'zh' ? starry.title_zh : starry.title_en" />
      <template v-if="currentQuiz">
        <p class="question">{{ currentQuiz.q }}</p>
        <button v-for="(option, i) in currentQuiz.options" :key="option" class="answer" :class="{ correct: answer === i && i === currentQuiz.answer, wrong: answer === i && i !== currentQuiz.answer }" @click="answer = i">{{ option }}<span v-if="answer === i">{{ i === currentQuiz.answer ? '✓' : '↺' }}</span></button>
        <p v-if="answer !== null" class="explanation" aria-live="polite">{{ currentQuiz.explain }}</p>
        <button v-if="answer !== null && answer !== currentQuiz.answer" class="button-tonal" @click="answer = null">{{ text.tryAgain }}</button>
        <button v-if="answer !== null" class="button-tonal" @click="quizIndex = (quizIndex + 1) % catalog.quiz.length; answer = null">{{ text.next }} ↗</button>
      </template>
    </section>
  </div>
</template>

<style scoped>
.gallery-layout { display: grid; grid-template-columns: minmax(0, 1fr) 330px; gap: 24px; align-items: start; }
.scene-stage { position: relative; height: clamp(420px, 56vw, 610px); overflow: hidden; border-radius: 18px; background: #0c252d; box-shadow: 0 18px 50px rgba(3,23,29,.22); }
.scene-canvas { position: absolute; inset: 0; }
.scene-canvas :deep(canvas) { display: block; width: 100%; height: 100%; cursor: grab; }
.scene-canvas :deep(canvas:active) { cursor: grabbing; }
.corner-label { position: absolute; top: 17px; left: 17px; z-index: 3; display: grid; grid-template-columns: 6px auto; align-items: center; gap: 6px; padding: 10px 13px; border: 1px solid rgba(222,235,220,.13); border-radius: 9px; background: rgba(7,26,32,.58); color: #f4f0d7; font-family: var(--font-mono); font-size: 10px; letter-spacing: .09em; pointer-events: none; }
.corner-label > span { width: 5px; height: 5px; border-radius: 50%; background: #40c0b3; }
.corner-label small { grid-column: 1 / -1; color: #b5ccc4; font-size: 8px; letter-spacing: 0; }
.scene-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 16px; }
.hint { display: flex; align-items: center; gap: 8px; color: var(--text-faint); font-size: 11px; line-height: 1.7; }
.drag-icon { width: 24px; height: 24px; display: inline-flex; align-items: center; justify-content: center; border: 1px solid var(--line-soft); border-radius: 6px; }
.buttons { display: flex; flex-wrap: wrap; gap: 8px; }
.buttons button { min-height: 38px; padding: 7px 13px; font-size: 11px; }
.buttons .button-tonal.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.mobile-hint { color: var(--text-faint); font-size: 10px; }
.visitor-panel { padding-left: 3px; }
.panel-eyebrow { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 13px; color: var(--text-faint); font-size: 10px; letter-spacing: .1em; }
.panel-eyebrow > span { color: var(--primary); font-family: var(--font-mono); }
.live-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--secondary); }
.work-list { display: flex; flex-direction: column; gap: 4px; }
.work-list button { display: flex; align-items: center; gap: 12px; min-height: 65px; padding: 8px 8px; border: 0; border-radius: 10px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.work-list button:hover, .work-list button.active { background: var(--primary-soft); }
.work-list img { width: 43px; height: 47px; object-fit: cover; border-radius: 5px; opacity: .88; }
.work-list button > span { display: flex; flex-direction: column; min-width: 0; flex: 1; }
.work-list strong { font-size: 12px; font-weight: 600; }
.work-list small { color: var(--text-faint); font-size: 10px; }
.work-list i { color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; font-style: normal; }
.booth-section { margin-top: 18px; padding-top: 16px; border-top: 1px solid var(--line-soft); }
.booth-head { display: flex; flex-direction: column; gap: 5px; margin-bottom: 10px; color: var(--text-faint); font-size: 9px; letter-spacing: .08em; }
.booth-head a, .booth-empty { color: var(--primary); font-size: 11px; letter-spacing: 0; }
.booth-list { display: flex; flex-direction: column; gap: 4px; }
.booth-list button { display: flex; align-items: center; gap: 10px; min-height: 52px; padding: 6px; border: 1px solid transparent; border-radius: 9px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.booth-list button:hover, .booth-list button.active { border-color: var(--line-soft); background: var(--primary-soft); }
.booth-list img { width: 40px; height: 40px; object-fit: cover; border-radius: 5px; }
.booth-list button > span { display: flex; flex-direction: column; min-width: 0; }
.booth-list strong { font-size: 11px; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 200px; }
.booth-list small { color: var(--text-faint); font-size: 9px; }
.booth-card .booth-preview { display: block; width: 100%; max-height: 190px; margin: 12px 0; object-fit: contain; border-radius: 8px; background: var(--surface-lowest); }
.booth-price { color: var(--primary) !important; font-family: var(--font-mono); font-size: 15px !important; font-weight: 600; }
.booth-cta { width: 100%; min-height: 40px; margin: 8px 0 12px; padding: 7px 12px; font-size: 11px; }
.lesson-card { margin-top: 20px; padding-top: 20px; border-top: 1px solid var(--line-soft); }
.lesson-no { margin: 0; color: var(--primary); font-size: 9px; letter-spacing: .1em; }
.lesson-card h2 { margin: 9px 0 5px; font-size: 23px; font-weight: 600; letter-spacing: -.02em; }
.lesson-card h3 { margin: 18px 0 7px; font-size: 12px; }
.lesson-card p { margin: 7px 0; color: var(--text-dim); font-size: 12px; line-height: 1.8; }
.lesson-card .lesson-about { color: var(--text-faint); font-size: 10px; }
.appreciation-toggle { display: flex; align-items: center; justify-content: space-between; gap: 14px; width: 100%; min-height: 42px; margin-top: 13px; padding: 9px 12px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--primary-soft); color: var(--primary); font-size: 12px; font-weight: 600; text-align: left; cursor: pointer; }
.appreciation-toggle span { font-size: 17px; }
.appreciation { margin-top: 17px; padding: 15px; border: 1px solid var(--line-soft); border-radius: 10px; background: var(--surface-low); }
.appreciation-kicker { margin: 0 0 5px !important; color: var(--primary) !important; font-size: 10px !important; font-weight: 650; }
.appreciation article { padding-top: 13px; margin-top: 12px; border-top: 1px solid var(--line-soft); }
.appreciation h3, .observation-title { margin: 11px 0 6px; font-size: 12px; }
.appreciation p { font-size: 12px; line-height: 1.85; }
.read-source { padding: 0; border: 0; background: transparent; color: var(--primary); font-size: 12px; cursor: pointer; }
.dossier-entry { display: block; margin-top: 7px; }
.rights { margin-top: 16px; color: var(--text-faint); font-size: 10px; }
.rights summary { cursor: pointer; }
.rights p { font-size: 10px; }
.tour-panel { padding: 20px; border: 1px solid var(--line-soft); border-radius: 14px; background: var(--surface-low); }
.tour-chapter { color: var(--secondary); font-family: var(--font-mono); font-size: 10px; }
.tour-panel h2 { margin: 12px 0 5px; font-size: 24px; font-weight: 600; }
.chapter-subtitle { margin: 0 0 16px; color: var(--primary); font-size: 12px; }
.chapter-copy { min-height: 146px; margin: 0 0 20px; color: var(--text-dim); font-size: 13px; line-height: 1.9; }
.progress-track { height: 3px; margin-bottom: 16px; background: var(--surface-high); }
.progress-track > span { display: block; height: 100%; background: var(--primary); transition: width .3s; }
.tour-actions { display: flex; gap: 7px; }
.tour-actions button, .end-tour { min-height: 33px; padding: 5px 10px; border: 1px solid var(--line-soft); border-radius: 7px; background: transparent; color: var(--text-dim); font-size: 11px; cursor: pointer; }
.tour-actions button:disabled { opacity: .35; }
.end-tour { margin-top: 13px; border: 0; color: var(--primary); }
.next-station { display: flex; align-items: center; justify-content: space-between; margin: 35px 0 30px; padding-top: 24px; border-top: 1px solid var(--line-soft); }
.station-line { display: flex; align-items: center; gap: 12px; color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.station-line i { width: 75px; height: 1px; background: var(--line-soft); }
.station-line .dot { width: 5px; height: 5px; border-radius: 50%; background: var(--primary); }
.next-station a { display: inline-flex; align-items: center; gap: 25px; color: var(--text); font-size: 14px; }
.next-station a:hover { color: var(--primary); text-decoration: none; }
.next-station a strong { color: var(--primary); font-size: 23px; font-weight: 400; }
.touch-walk { display: none; position: absolute; bottom: 16px; left: 14px; grid-template-columns: repeat(3, 42px); grid-template-rows: repeat(2, 42px); gap: 6px; z-index: 4; }
.touch-walk button { border: 1px solid rgba(255,255,255,.23); border-radius: 9px; background: rgba(9,35,43,.74); color: #f7f3ea; font-size: 22px; touch-action: none; }
.touch-walk .forward { grid-column: 2; }
.touch-walk .left { grid-column: 1; }
.touch-walk .back { grid-column: 2; }
.touch-walk .right { grid-column: 3; }
.quiz-overlay { position: fixed; inset: 0; z-index: 110; display: flex; align-items: center; justify-content: center; padding: 24px; background: rgba(5,23,27,.76); backdrop-filter: blur(9px); }
.quiz-card { position: relative; width: min(440px, 100%); max-height: 91svh; overflow: auto; padding: 28px; border-radius: 18px; background: var(--artilus-shell); color: #183f45; box-shadow: 0 24px 80px rgba(0,0,0,.28); }
.quiz-close { position: absolute; top: 8px; right: 10px; border: 0; background: none; color: #315955; font-size: 26px; cursor: pointer; }
.quiz-label { margin: 0 0 14px; color: #1d8f87; font-size: 11px; letter-spacing: .11em; }
.quiz-card img { width: 100%; max-height: 225px; object-fit: cover; border-radius: 8px; }
.question { margin: 20px 0 15px; font-size: 17px; line-height: 1.6; }
.answer { display: flex; align-items: center; justify-content: space-between; width: 100%; margin: 8px 0; padding: 10px 12px; border: 1px solid #cfdfda; border-radius: 9px; background: transparent; color: #264b50; font-size: 12px; text-align: left; cursor: pointer; }
.answer.correct { background: #d3e8db; border-color: #71a48c; }
.answer.wrong { background: #f6d8c5; border-color: #d38567; }
.explanation { padding-top: 10px; font-size: 12px; line-height: 1.8; }
@media (min-width: 801px) { .visitor-panel { position: sticky; top: 98px; max-height: calc(100svh - 116px); overflow-y: auto; scrollbar-width: thin; } }
@media (max-width: 1050px) { .gallery-layout { grid-template-columns: minmax(0, 1fr) 290px; gap: 17px; } .scene-toolbar { display: block; } .buttons { margin-top: 12px; } }
@media (max-width: 800px) { .gallery-layout { grid-template-columns: 1fr; } .scene-stage { height: clamp(360px, 65vw, 520px); } .visitor-panel { padding: 10px 2px 0; } .work-list { display: grid; grid-template-columns: repeat(2, 1fr); gap: 5px; } .work-list button { min-height: 56px; } .work-list img { width: 34px; height: 39px; } .work-list strong { font-size: 11px; } .work-list small { font-size: 9px; } .lesson-card { margin-top: 16px; } }
@media (pointer: coarse) { .touch-walk { display: grid; } }
@media (max-width: 520px) { .scene-stage { height: 450px; border-radius: 12px; } .corner-label { top: 12px; left: 12px; font-size: 8px; } .hint { max-width: 45ch; } .buttons button { font-size: 10px; } .work-list { gap: 3px; } .work-list button { gap: 8px; padding: 7px 6px; } .work-list i { display: none; } .work-list strong { font-size: 10px; } .next-station { gap: 18px; } .next-station a { gap: 9px; font-size: 13px; } .station-line i { width: 32px; } }
</style>
