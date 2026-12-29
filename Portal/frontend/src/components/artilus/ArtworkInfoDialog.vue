<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { getArtworkInfo } from '../../api/artwork.js'
import { artilusText } from '../../artilus/text.js'

const props = defineProps({ artwork: { type: Object, required: true } })
const emit = defineEmits(['close', 'focus-artwork'])
const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const detail = ref(null)
const loading = ref(false)
const failed = ref(false)
const panel = ref(null)
let alive = true
let generation = 0

const title = computed(() => detail.value?.[`title_${locale.value}`] || props.artwork[`title_${locale.value}`])
const artist = computed(() => detail.value?.[`artist_${locale.value}`] || props.artwork[`artist_${locale.value}`])
const collection = computed(() => detail.value?.[`collection_${locale.value}`] || '')

function localized(record, key) {
  return record?.[`${key}_${locale.value}`] || record?.[`${key}_en`] || ''
}

async function load() {
  const gen = ++generation
  detail.value = null
  failed.value = false
  loading.value = true
  try {
    const data = await getArtworkInfo(props.artwork.id)
    if (alive && gen === generation) detail.value = data
  } catch (error) {
    console.warn('Artwork dossier unavailable', error)
    if (alive && gen === generation) failed.value = true
  } finally {
    if (alive && gen === generation) loading.value = false
  }
}

function keydown(event) {
  if (event.key === 'Escape') {
    event.stopPropagation()
    event.preventDefault()
    emit('close')
  }
}
watch(() => props.artwork?.id, load, { immediate: true })
onMounted(async () => {
  await nextTick()
  panel.value?.focus()
})
onBeforeUnmount(() => { alive = false })
</script>

<template>
  <div class="artwork-info-overlay" role="dialog" aria-modal="true" :aria-label="title" @click.self="emit('close')">
    <section ref="panel" class="artwork-info-card" tabindex="0" @keydown="keydown">
      <header class="info-heading">
        <p class="dossier-label">{{ text.plaqueDossier }}</p>
        <button class="dossier-close" :aria-label="text.close" @click="emit('close')">×</button>
        <p class="dossier-kicker">{{ text.plaqueDossierHint }}</p>
        <h2>{{ title }}</h2>
        <p class="artist">{{ artist }}<span v-if="detail?.year"> · {{ detail.year }}</span></p>
        <p class="collection">{{ collection }}</p>
      </header>

      <div v-if="loading" class="dossier-loading">{{ text.artworkInfoLoading }}</div>
      <div v-else-if="failed" class="dossier-error">
        <p>{{ text.artworkInfoUnavailable }}</p>
        <button class="button-tonal" @click="load">{{ text.artworkInfoRetry }}</button>
      </div>
      <div v-else-if="detail" class="dossier-scroll">
        <img class="dossier-image" :src="detail.image" :alt="title" />
        <div class="section-heading">
          <small>{{ text.artworkInfoAbout }}</small>
          <button class="focus-button" @click="emit('focus-artwork', detail.id)">
            {{ text.artworkInfoFocus }} ↗
          </button>
        </div>
        <article v-for="section in detail.sections" :key="section.id" class="dossier-section">
          <h4>{{ localized(section, 'title') }}</h4>
          <p>{{ localized(section, 'text') }}</p>
        </article>
        <article v-for="note in detail.research_notes" :key="note.label_zh" class="research-note">
          <small>{{ text.artworkInfoCheckedNote }}</small>
          <p>{{ localized(note, 'label') }}</p>
          <p>{{ localized(note, 'body') }}</p>
        </article>
        <section class="lesson-observation">
          <h4>{{ text.artTask }}</h4>
          <p>{{ localized(detail, 'lesson') }}</p>
        </section>

        <section class="dossier-source">
          <h4>{{ text.artworkInfoSources }}</h4>
          <p class="source-name">{{ detail.source_title }}</p>
          <a v-if="detail.source_url" :href="detail.source_url" target="_blank" rel="noreferrer">
            {{ text.source }} ↗
          </a>
          <p v-else class="no-source">{{ text.artworkInfoLocalSource }}</p>
          <p class="rights-note">{{ localized(detail, 'rights') }}</p>
        </section>
      </div>
      <button class="dossier-back" @click="emit('close')">{{ text.returnView }}</button>
    </section>
  </div>
</template>

<style scoped>
.artwork-info-overlay { position: fixed; inset: 96px 0 0; z-index: 115; display: flex; justify-content: center; align-items: flex-start; padding: 20px 24px 28px; overflow: auto; background: linear-gradient(135deg, rgba(5,27,34,.5), rgba(5,27,34,.75)); backdrop-filter: blur(7px); }
.artwork-info-card { position: relative; width: min(680px,100%); max-height: calc(100svh - 142px); padding: 28px 30px 22px; border: 1px solid #d9e3d9; border-radius: 20px; background: var(--artilus-shell, #f6f0e4); color: #183f45; box-shadow: 0 24px 100px rgba(0,0,0,.3); outline: none; }
.info-heading { position: relative; margin-bottom: 18px; padding-bottom: 19px; border-bottom: 1px solid #d2dace; }
.dossier-label { margin: 0 0 10px; padding-right: 30px; color: #1d8f87; font-size: 10px; font-weight: 650; letter-spacing: .15em; }
.dossier-kicker { margin: 0 0 5px; color: #738582; font-size: 11px; }
.info-heading h2 { margin: 0 0 9px; padding-right: 24px; font-family: Georgia, 'Times New Roman', serif; font-size: 28px; font-weight: 400; line-height: 1.45; letter-spacing: -.03em; }
.dossier-close { position: absolute; top: 0; right: 0; width: 34px; height: 34px; border: 1px solid #ced9cf; border-radius: 50%; background: transparent; color: #294a4b; font-size: 28px; line-height: 1; cursor: pointer; }
.dossier-close:hover { background: #dae5d9; }
.artist { margin: 0 0 7px; font-size: 13px; font-weight: 600; }
.collection { margin: 0; color: #648083; font-size: 11px; line-height: 1.75; }
.dossier-scroll { max-height: calc(100svh - 333px); overflow-y: auto; padding-right: 11px; scrollbar-width: thin; scrollbar-color: #95b1a7 transparent; }
.dossier-image { width: 100%; max-height: 270px; margin-bottom: 20px; border: 1px solid #d4d8c7; border-radius: 11px; object-fit: contain; background: #fff; }
.section-heading { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; margin-bottom: 17px; }
.section-heading small, .research-note small { color: #1d8f87; font-size: 10px; font-weight: 650; letter-spacing: .1em; }
.section-heading h3 { margin: 8px 0 0; font-size: 16px; }
.dossier-section { margin: 0 0 16px; padding-bottom: 16px; border-bottom: 1px solid #e0dfca; }
h4 { margin: 15px 0 9px; font-size: 15px; font-weight: 650; line-height: 1.55; }
p { line-height: 1.8; }
.dossier-section p, .research-note p, .lesson-observation p { margin: 0; color: #3c5a5b; font-size: 13px; line-height: 1.95; text-align: justify; }
.research-note { margin: 14px 0 18px; padding: 13px; border-inline-start: 3px solid #62a698; background: #e3ebd9; }
.research-note p + p { margin-top: 7px; }
.lesson-observation { margin: 18px 0; padding: 13px; border: 1px solid #cedccf; border-radius: 8px; }
.dossier-source { margin-top: 20px; border-top: 1px solid #d3dece; padding-top: 14px; }
.source-name { margin: 0 0 6px; color: #536c6b; font-size: 11px; }
.dossier-source a { color: #1d8f87; font-size: 12px; font-weight: 650; }
.no-source { color: #6e817f; font-size: 12px; }
.rights-note { color: #6c817a; font-size: 11px; line-height: 1.75; }
.dossier-loading { min-height: 160px; display: flex; align-items: center; justify-content: center; color: #6e877f; font-size: 14px; }
.dossier-error { padding: 25px 0; color: #875744; font-size: 13px; }
.dossier-back { min-height: 38px; margin-top: 19px; padding: 7px 16px; border: 1px solid #bdcfb9; border-radius: 8px; background: #d9e3c6; color: #1c5956; font-size: 12px; cursor: pointer; }
.focus-button { flex: none; padding: 8px 9px; border: 1px solid #bccfc0; border-radius: 7px; background: transparent; color: #1d736c; font-size: 11px; white-space: nowrap; cursor: pointer; }
.focus-button:hover, .dossier-back:hover, .focus-visible { background: #e0dfce; }
@media (max-width: 700px) {
  .artwork-info-overlay { inset: 79px 0 0; padding: 12px; }
  .artwork-info-card { max-height: calc(100svh - 104px); padding: 23px 18px 18px; border-radius: 14px; }
  .info-heading h2 { font-size: 24px; }
  .dossier-scroll { max-height: calc(100svh - 323px); }
  .dossier-image { max-height: 235px; }
  .section-heading { align-items: flex-start; flex-direction: column; }
}
</style>
