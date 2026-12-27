<script setup>
/** DemoView — standalone live canvas, project context and real pipeline media. */
import { computed, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { setLocale } from '../i18n.js'
import { localized, localizedList } from '../locale.js'
import { useContentStore } from '../stores/content.js'
import LanguageSwitcher from '../components/LanguageSwitcher.vue'
import DemoHost from '../components/DemoHost.vue'
import MediaCard from '../components/MediaCard.vue'
import DemoGallery from '../components/demos/DemoGallery.vue'

const route = useRoute()
const { t, locale } = useI18n()
const content = useContentStore()

const project = computed(() => content.projectById(route.params.id))
const galleryImages = computed(() => project.value ? content.mediaByProject(project.value.id).filter((m) => m.kind === 'image') : [])
const mediaKinds = computed(() => {
  const items = project.value ? content.mediaByProject(project.value.id) : []
  return { video: items.find((m) => m.kind === 'video'), frames: items.find((m) => m.kind === 'frames') }
})
const nameText = computed(() => project.value ? localized(project.value, 'name', locale.value) : '')

watch(nameText, (n) => { document.title = n ? `${n} — Artilus · AI for Art and Education` : 'Artilus · AI for Art and Education' }, { immediate: true })
onBeforeUnmount(() => { document.title = 'Artilus · AI for Art and Education' })
</script>

<template>
  <div class="demo-page" v-if="project" :style="{ '--accent': project.accent }">
    <div class="head container">
      <div class="head-top">
        <router-link class="button-tonal back" to="/projects"><span class="back-arrow" aria-hidden="true">←</span>{{ t('demo.back') }}</router-link>
        <LanguageSwitcher class="lang" :model-value="locale" @update:model-value="setLocale" />
      </div>
      <div class="eyebrow"><span class="label">{{ t('demo.kicker') }}</span></div>
      <h1 class="name">{{ nameText }}</h1>
      <p class="tagline">{{ localized(project, 'tagline', locale) }}</p>
      <div class="meta">
        <span v-for="k in localizedList(project, 'keywords', locale)" :key="k" class="keyword-chip">{{ k }}</span>
      </div>
    </div>

    <div class="stage container">
      <DemoHost :project="project" :images="galleryImages" />
    </div>

    <p class="desc container">{{ localized(project, 'detail', locale) }}</p>

    <div v-if="mediaKinds.video || mediaKinds.frames" class="media-row container">
      <MediaCard v-if="mediaKinds.video" :item="mediaKinds.video" />
      <MediaCard v-if="mediaKinds.frames" :item="mediaKinds.frames" />
    </div>
    <div v-if="project.demo !== 'gallery' && galleryImages.length" class="media-row container">
      <DemoGallery :images="galleryImages" />
    </div>
  </div>

  <div class="page container" v-else-if="content.loaded">
    <div class="error-box">{{ t('demo.notfound') }} — {{ route.params.id }}</div>
  </div>
</template>

<style scoped>
.demo-page { min-height: 100vh; padding: 106px 0 70px; background: radial-gradient(880px 460px at 85% 0%, color-mix(in srgb, var(--primary) 9%, transparent), transparent 72%); }
.head { margin-bottom: 26px; padding: 28px; border-radius: var(--radius-lg); background: var(--surface-low); }
.head-top { display: flex; align-items: center; gap: 12px; margin-bottom: 26px; }
.back { min-height: 44px; padding: 8px 16px; border-radius: 13px; font-size: 12px; }
.back-arrow { font-size: 16px; }
.lang { margin-inline-start: auto; min-width: 82px; min-height: 44px; padding: 8px 13px; border: 0; border-radius: 13px; background: var(--primary-soft); color: var(--primary); font-size: 12px; font-weight: 600; cursor: pointer; }
.head .eyebrow { margin-bottom: 15px; }
.name { margin: 0; color: var(--text); font-family: var(--font-display); font-size: clamp(34px, 4.8vw, 54px); font-weight: 700; letter-spacing: -0.045em; line-height: 1.15; overflow-wrap: anywhere; }
.tagline { max-width: 70ch; margin: 12px 0 16px; color: var(--text-dim); font-size: 15px; line-height: 1.8; }
.stage { margin-bottom: 24px; }
.stage :deep(.demo-stage) { aspect-ratio: auto; height: clamp(420px, 72svh, 760px); }
.stage :deep(.gallery .grid) { max-height: none; }
.desc { margin-bottom: 24px; padding: 26px 28px; border-radius: var(--radius-lg); background: var(--surface-low); color: var(--text-dim); font-size: 14px; line-height: 1.9; }
.media-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr)); gap: 20px; margin-bottom: 24px; }
:dir(rtl) .back-arrow { display: inline-block; transform: rotate(180deg); }
:dir(rtl) .name { letter-spacing: 0; }
@media (max-width: 768px) {
  .demo-page { padding-top: 94px; }
  .stage :deep(.demo-stage) { height: clamp(380px, 68svh, 580px); }
}
@media (max-width: 480px) { .head, .desc { padding: 23px; border-radius: 24px; } }
</style>
