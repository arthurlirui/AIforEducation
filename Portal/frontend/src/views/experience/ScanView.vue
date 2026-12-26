<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { artilusText } from '../../artilus/text.js'
import { scanExhibits } from '../../api/market.js'
import ExperienceShell from '../../components/artilus/ExperienceShell.vue'
import ScanViewer from '../../components/artilus/ScanViewer.vue'

const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const data = ref(null)
const exhibits = computed(() => data.value?.exhibits || [])
const activeIndex = ref(0)
const activeSpotId = ref('')
const viewerRef = ref(null)
const loading = ref(true)
const error = ref('')

const exhibit = computed(() => exhibits.value[activeIndex.value] || null)
const activeSpot = computed(() => exhibit.value?.hotspots?.find(spot => spot.id === activeSpotId.value) || null)
const guide = computed(() => data.value?.guide || [])

function local(record, field) {
  if (!record) return ''
  return locale.value === 'zh' ? record[`${field}_zh`] : record[`${field}_en`]
}
function selectExhibit(index) {
  if (index === activeIndex.value) return
  activeIndex.value = index
  activeSpotId.value = ''
}
function selectSpot(spot) {
  activeSpotId.value = spot.id
  viewerRef.value?.focusHotspot(spot)
}
function onViewerSelect(spot) {
  activeSpotId.value = spot.id
}
function closeSpot() {
  activeSpotId.value = ''
  viewerRef.value?.reset()
}
async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await scanExhibits()
    if (!exhibits.value.length) throw new Error(locale.value === 'zh' ? '暂无扫描展品' : 'No scan exhibits available')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(locale, () => { if (!data.value && !loading.value) load() })
</script>

<template>
  <ExperienceShell hide-mode-switch :step="text.scanStep" :title="text.scanTitle" :subtitle="text.scanSubtitle">
    <template #stage>
      <div v-if="loading" class="scan-state">{{ text.scanLoading }}</div>
      <div v-else-if="error" class="scan-state error" role="alert">
        <span>{{ error }}</span>
        <button type="button" class="button-tonal" @click="load">{{ text.reload }}</button>
      </div>
      <template v-else-if="exhibit">
        <section class="scan-layout">
          <div class="scan-main">
            <div class="work-strip" :aria-label="text.scanSelectWork">
              <button
                v-for="(item, index) in exhibits" :key="item.id" type="button"
                :class="{ active: index === activeIndex }" :aria-pressed="index === activeIndex"
                @click="selectExhibit(index)"
              >
                <img :src="item.image" :alt="local(item, 'title')" loading="lazy" />
                <span><strong>{{ local(item, 'title') }}</strong><small>{{ local(item, 'artist') }} · {{ item.year }}</small></span>
              </button>
            </div>

            <div class="viewer-shell">
              <ScanViewer
                ref="viewerRef"
                :image="exhibit.image"
                :alt="local(exhibit, 'title')"
                :hotspots="exhibit.hotspots"
                :active-hotspot-id="activeSpotId"
                @select="onViewerSelect"
              />
              <div class="viewer-top">
                <span class="viewer-badge"><i></i>CLOSE LOOKING · {{ local(exhibit, 'title') }}</span>
                <span class="viewer-hint">{{ text.scanHotspotHint }}</span>
              </div>
            </div>

            <div class="scan-source-note">
              <div class="source-badge"><span>ⓘ</span>{{ text.scanSource }}</div>
              <p>{{ local(data, 'source_note') }}</p>
              <dl>
                <div><dt>{{ text.scanPixels }}</dt><dd>{{ exhibit.source_width }} × {{ exhibit.source_height }} px</dd></div>
                <div><dt>{{ text.scanEnhancement }}</dt><dd>{{ data.enhancement }}</dd></div>
                <div><dt>{{ text.scanHotspots }}</dt><dd>{{ exhibit.hotspots.length }} {{ locale === 'zh' ? '处细节' : 'details' }}</dd></div>
              </dl>
            </div>
          </div>

          <aside class="scan-side">
            <section class="spot-panel">
              <div class="panel-eyebrow">{{ text.scanHotspots }} <span>{{ String(exhibit.hotspots.length).padStart(2, '0') }}</span></div>
              <div class="spot-list">
                <button
                  v-for="(spot, index) in exhibit.hotspots" :key="spot.id" type="button"
                  :class="{ active: spot.id === activeSpotId }" @click="selectSpot(spot)"
                >
                  <i>{{ index + 1 }}</i>
                  <span><strong>{{ local(spot, 'title') }}</strong><small>{{ local(spot, 'observe') }}</small></span>
                </button>
              </div>

              <div v-if="activeSpot" class="spot-detail">
                <div class="detail-head">
                  <span>{{ text.scanDetail }} · {{ activeSpot.scale }}× · {{ activeSpot.detail_width }} px</span>
                  <button type="button" @click="closeSpot">{{ text.close }}</button>
                </div>
                <img :src="activeSpot.detail_image" :alt="local(activeSpot, 'title')" />
                <h3>{{ local(activeSpot, 'title') }}</h3>
                <p class="detail-label">{{ text.scanObserve }}</p>
                <p>{{ local(activeSpot, 'observe') }}</p>
                <p class="detail-label">{{ text.scanTechnique }}</p>
                <p>{{ local(activeSpot, 'technique') }}</p>
              </div>
            </section>

            <section class="education-panel">
              <div class="panel-eyebrow">{{ text.scanEducation }} <span>{{ exhibit.year }}</span></div>
              <h2>{{ local(exhibit, 'title') }}</h2>
              <p class="artist-line">{{ local(exhibit, 'artist') }} · {{ exhibit.collection }}</p>
              <p class="overview">{{ local(exhibit.education, 'overview') }}</p>

              <h3>{{ text.scanPoints }}</h3>
              <ol class="points">
                <li v-for="point in exhibit.education.points" :key="local(point, 'title')">
                  <strong>{{ local(point, 'title') }}</strong>
                  <p>{{ local(point, 'text') }}</p>
                </li>
              </ol>

              <h3>{{ text.scanQuestions }}</h3>
              <ul class="questions">
                <li v-for="q in (locale === 'zh' ? exhibit.education.questions_zh : exhibit.education.questions_en)" :key="q">{{ q }}</li>
              </ul>

              <h3>{{ text.scanVocab }}</h3>
              <dl class="vocab">
                <div v-for="term in exhibit.education.vocab" :key="locale === 'zh' ? term.term_zh : term.term_en">
                  <dt>{{ local(term, 'term') }}<small>{{ locale === 'zh' ? term.term_en : term.term_zh }}</small></dt>
                  <dd>{{ local(term, 'def') }}</dd>
                </div>
              </dl>

              <div class="lesson-box">
                <span>{{ text.scanLesson }}</span>
                <p>{{ local(exhibit, 'lesson') }}</p>
              </div>
              <details class="rights">
                <summary>{{ text.scanRights }}</summary>
                <p>{{ local(exhibit, 'rights') }}</p>
              </details>
            </section>
          </aside>
        </section>

        <section class="guide-band">
          <header>
            <span class="section-label">HOW TO LOOK</span>
            <h2>{{ text.scanGuideTitle }}</h2>
          </header>
          <div class="guide-grid">
            <article v-for="(item, index) in guide" :key="item.id">
              <span>0{{ index + 1 }}</span>
              <h3>{{ local(item, 'title') }}</h3>
              <p>{{ local(item, 'text') }}</p>
            </article>
          </div>
        </section>

        <footer class="next-station">
          <span>04 / 06 · ARTILUS CLOSE LOOKING</span>
          <router-link to="/experience/studio">{{ text.studio }} <strong>↗</strong></router-link>
        </footer>
      </template>
    </template>
  </ExperienceShell>
</template>

<style scoped>
.scan-state { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; min-height: 420px; color: var(--text-faint); font-size: 13px; }
.scan-state.error { color: var(--secondary); }
.scan-layout { display: grid; grid-template-columns: minmax(0, 1fr) 390px; gap: 24px; align-items: start; }
.scan-main { min-width: 0; }
.work-strip { display: flex; gap: 8px; margin-bottom: 14px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: thin; }
.work-strip button { display: flex; align-items: center; gap: 9px; flex: 0 0 auto; padding: 6px 12px 6px 6px; border: 1px solid var(--line-soft); border-radius: 10px; background: transparent; color: var(--text); text-align: left; cursor: pointer; transition: border-color .18s, background-color .18s; }
.work-strip button:hover { background: var(--primary-soft); }
.work-strip button.active { border-color: var(--primary); background: var(--primary-soft); }
.work-strip img { width: 44px; height: 44px; object-fit: cover; border-radius: 6px; }
.work-strip span { display: flex; flex-direction: column; gap: 2px; }
.work-strip strong { font-size: 11px; font-weight: 600; white-space: nowrap; }
.work-strip small { color: var(--text-faint); font-size: 9px; white-space: nowrap; }
.viewer-shell { position: relative; height: clamp(430px, 56vw, 620px); overflow: hidden; border-radius: 18px; background: #0c252d; box-shadow: 0 18px 50px rgba(3,23,29,.24); }
.viewer-top { position: absolute; top: 14px; left: 14px; right: 14px; z-index: 5; display: flex; align-items: center; justify-content: space-between; gap: 12px; pointer-events: none; }
.viewer-badge { display: inline-flex; align-items: center; gap: 7px; padding: 7px 11px; border: 1px solid rgba(227,237,237,.16); border-radius: 8px; background: rgba(8,28,34,.7); -webkit-backdrop-filter: blur(9px); backdrop-filter: blur(9px); color: #eef4ec; font-family: var(--font-mono); font-size: 9px; letter-spacing: .06em; }
.viewer-badge i { width: 5px; height: 5px; border-radius: 50%; background: var(--artilus-aqua); }
.viewer-hint { padding: 6px 10px; border-radius: 999px; background: rgba(8,28,34,.62); color: #d4e2dc; font-size: 10px; }
.scan-source-note { margin-top: 14px; padding: 14px 16px; border: 1px solid var(--line-soft); border-radius: 12px; background: var(--surface-low); }
.source-badge { display: inline-flex; align-items: center; gap: 6px; color: var(--primary); font-size: 10px; font-weight: 650; letter-spacing: .05em; }
.source-badge span { font-size: 13px; }
.scan-source-note p { margin: 6px 0 10px; color: var(--text-dim); font-size: 11px; line-height: 1.75; }
.scan-source-note dl { display: flex; flex-wrap: wrap; gap: 8px 24px; margin: 0; }
.scan-source-note dl div { display: flex; align-items: baseline; gap: 7px; }
.scan-source-note dt { color: var(--text-faint); font-size: 9px; }
.scan-source-note dd { margin: 0; color: var(--text); font-family: var(--font-mono); font-size: 10px; }

.scan-side { padding-left: 2px; }
.panel-eyebrow { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; color: var(--text-faint); font-size: 10px; letter-spacing: .09em; }
.panel-eyebrow > span { color: var(--primary); font-family: var(--font-mono); font-size: 9px; }
.spot-panel { padding: 16px; border: 1px solid var(--line-soft); border-radius: 14px; background: var(--surface-low); }
.spot-list { display: flex; flex-direction: column; gap: 4px; }
.spot-list button { display: flex; align-items: flex-start; gap: 10px; padding: 8px; border: 1px solid transparent; border-radius: 9px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.spot-list button:hover { background: var(--primary-soft); }
.spot-list button.active { border-color: var(--primary); background: var(--primary-soft); }
.spot-list i { display: inline-flex; align-items: center; justify-content: center; flex: none; width: 21px; height: 21px; margin-top: 1px; border-radius: 50%; background: var(--surface-high); color: var(--text); font-family: var(--font-mono); font-size: 9px; font-style: normal; }
.spot-list button.active i { background: var(--primary); color: var(--on-primary); }
.spot-list span { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.spot-list strong { font-size: 11px; font-weight: 650; }
.spot-list small { color: var(--text-faint); font-size: 9px; line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.spot-detail { margin-top: 13px; padding-top: 13px; border-top: 1px solid var(--line-soft); }
.detail-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; color: var(--text-faint); font-family: var(--font-mono); font-size: 8px; letter-spacing: .04em; }
.detail-head button { border: 0; background: transparent; color: var(--text-faint); font-family: var(--font-body); font-size: 9px; cursor: pointer; }
.spot-detail > img { display: block; width: 100%; max-height: 230px; object-fit: contain; border-radius: 8px; background: #0c252d; }
.spot-detail h3 { margin: 11px 0 5px; font-size: 14px; }
.detail-label { margin: 10px 0 3px !important; color: var(--primary) !important; font-size: 9px !important; font-weight: 650; letter-spacing: .06em; }
.spot-detail p { margin: 0 0 6px; color: var(--text-dim); font-size: 11px; line-height: 1.8; }

.education-panel { margin-top: 18px; padding: 18px 16px; border: 1px solid var(--line-soft); border-radius: 14px; background: var(--surface-low); }
.education-panel h2 { margin: 0 0 3px; font-size: 23px; font-weight: 600; letter-spacing: -.02em; }
.artist-line { margin: 0 0 13px; color: var(--text-faint); font-size: 10px; }
.overview { margin: 0 0 15px; color: var(--text-dim); font-size: 12px; line-height: 1.85; }
.education-panel h3 { margin: 17px 0 8px; padding-top: 13px; border-top: 1px solid var(--line-soft); font-size: 11px; letter-spacing: .03em; }
.points { margin: 0; padding: 0; list-style: none; counter-reset: point; }
.points li { position: relative; padding-left: 24px; margin-bottom: 10px; counter-increment: point; }
.points li::before { content: counter(point, decimal-leading-zero); position: absolute; left: 0; top: 2px; color: var(--primary); font-family: var(--font-mono); font-size: 9px; }
.points strong { display: block; font-size: 11px; font-weight: 650; margin-bottom: 2px; }
.points p { margin: 0; color: var(--text-dim); font-size: 10px; line-height: 1.7; }
.questions { margin: 0; padding-left: 16px; }
.questions li { margin-bottom: 6px; color: var(--text-dim); font-size: 10px; line-height: 1.7; }
.vocab { margin: 0; }
.vocab div { padding: 8px 0; border-bottom: 1px dashed var(--line-soft); }
.vocab div:last-child { border-bottom: 0; }
.vocab dt { display: flex; align-items: baseline; gap: 7px; font-size: 11px; font-weight: 650; }
.vocab dt small { color: var(--text-faint); font-size: 9px; font-weight: 400; }
.vocab dd { margin: 3px 0 0; color: var(--text-dim); font-size: 10px; line-height: 1.65; }
.lesson-box { margin-top: 15px; padding: 12px; border-left: 3px solid var(--primary); background: var(--primary-soft); }
.lesson-box span { color: var(--primary); font-size: 9px; font-weight: 650; letter-spacing: .06em; }
.lesson-box p { margin: 5px 0 0; color: var(--text-dim); font-size: 11px; line-height: 1.75; }
.rights { margin-top: 13px; color: var(--text-faint); font-size: 9px; }
.rights summary { cursor: pointer; }
.rights p { margin: 6px 0 0; font-size: 9px; line-height: 1.7; }

.guide-band { margin-top: 44px; padding-top: 26px; border-top: 1px solid var(--line-soft); }
.guide-band header { margin-bottom: 18px; }
.section-label { color: var(--secondary); font-size: 9px; letter-spacing: .12em; }
.guide-band h2 { margin: 8px 0 0; font-family: var(--font-editorial); font-size: clamp(24px, 2.4vw, 32px); font-weight: 400; letter-spacing: -.02em; }
.guide-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }
.guide-grid article { padding: 18px; border-radius: 13px; background: var(--surface-low); }
.guide-grid article > span { color: var(--primary); font-family: var(--font-mono); font-size: 10px; }
.guide-grid h3 { margin: 9px 0 7px; font-size: 14px; font-weight: 600; }
.guide-grid p { margin: 0; color: var(--text-dim); font-size: 11px; line-height: 1.8; }
.next-station { display: flex; align-items: center; justify-content: space-between; margin: 34px 0 28px; padding-top: 22px; border-top: 1px solid var(--line-soft); color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.next-station a { font-family: var(--font-body); font-size: 14px; color: var(--text); }
.next-station a:hover { color: var(--primary); text-decoration: none; }
.next-station strong { color: var(--primary); font-weight: 400; font-size: 20px; }

@media (min-width: 1060px) { .scan-side { position: sticky; top: 98px; max-height: calc(100svh - 116px); overflow-y: auto; scrollbar-width: thin; padding-right: 2px; } }
@media (max-width: 1060px) { .scan-layout { grid-template-columns: 1fr; } .scan-side { padding-top: 4px; } .viewer-shell { height: clamp(360px, 60vw, 520px); } .guide-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 600px) { .viewer-shell { height: 330px; border-radius: 12px; } .viewer-hint { display: none; } .work-strip img { width: 36px; height: 36px; } .guide-grid { grid-template-columns: 1fr; } .next-station a { font-size: 12px; } }
</style>
