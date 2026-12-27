<script setup>
/** ProjectDetailView — project story, live demonstration and evidence in material panels. */
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { localized, localizedList } from '../locale.js'
import { useContentStore } from '../stores/content.js'
import DemoHost from '../components/DemoHost.vue'
import MediaCard from '../components/MediaCard.vue'
import DemoGallery from '../components/demos/DemoGallery.vue'

const route = useRoute()
const { t, locale } = useI18n()
const content = useContentStore()

const project = computed(() => content.projectById(route.params.id))
const galleryImages = computed(() =>
  project.value ? content.mediaByProject(project.value.id).filter((m) => m.kind === 'image') : [],
)
const mediaKinds = computed(() => {
  const items = project.value ? content.mediaByProject(project.value.id) : []
  return {
    video: items.find((m) => m.kind === 'video'),
    frames: items.find((m) => m.kind === 'frames'),
  }
})
const relatedPapers = computed(() => project.value ? content.papersOfProject(project.value.id) : [])
const index = computed(() => project.value ? content.projects.indexOf(project.value) : -1)

watch(
  [() => project.value, locale],
  ([p, currentLocale]) => {
    document.title = p
      ? `${localized(p, 'name', currentLocale)} — Artilus · AI for Art and Education`
      : 'Artilus · AI for Art and Education'
  },
  { immediate: true },
)
onMounted(() => content.load())
</script>

<template>
  <div class="page container detail" v-if="project" :style="{ '--accent': project.accent }">
    <header class="head" v-reveal>
      <router-link class="button-tonal back" to="/projects">{{ t('detail.back') }}</router-link>
      <div class="eyebrow"><span class="no">{{ String(index + 1).padStart(2, '0') }}</span><span class="label">{{ t(`projects.${project.category}`) }}</span></div>
      <h1 class="name">{{ localized(project, 'name', locale) }}</h1>
      <p class="tagline">{{ localized(project, 'tagline', locale) }}</p>
      <div class="chips">
        <span v-for="k in localizedList(project, 'keywords', locale)" :key="k" class="keyword-chip">{{ k }}</span>
        <span class="repo-path">{{ project.repo_path }}</span>
      </div>
    </header>

    <section class="demo-sec" v-reveal>
      <div class="demo-wrap">
        <DemoHost :project="project" :images="galleryImages" />
        <router-link v-if="project.demo !== 'gallery'" class="open-demo" :to="`/demo/${project.id}`">{{ t('detail.openDemo') }} ↗</router-link>
      </div>
    </section>

    <section class="body-sec" v-reveal>
      <div class="cols">
        <div class="overview panel">
          <h2 class="sec-title">{{ t('detail.overview') }}</h2>
          <p class="detail-text">{{ localized(project, 'detail', locale) }}</p>
          <p class="desc-text">{{ localized(project, 'desc', locale) }}</p>
        </div>
        <aside class="facts panel">
          <h2 class="sec-title">{{ t('detail.highlights') }}</h2>
          <ul class="highlights">
            <li v-for="(h, i) in localizedList(project, 'highlights', locale)" :key="i">{{ h }}</li>
          </ul>
          <h2 class="sec-title stack-title">{{ t('detail.techStack') }}</h2>
          <div><span v-for="s in project.tech_stack" :key="s" class="keyword-chip">{{ s }}</span></div>
        </aside>
      </div>
    </section>

    <section class="papers-sec" v-if="relatedPapers.length" v-reveal>
      <h2 class="sec-title">{{ t('detail.papers') }}</h2>
      <div class="paper-list">
        <div v-for="p in relatedPapers" :key="p.id" class="paper">
          <div class="p-body">
            <span class="p-title">{{ localized(p, 'title', locale) }}</span>
            <span class="p-meta">{{ p.venue }} · {{ localized(p, 'status', locale) }}</span>
          </div>
          <a v-if="p.pdf_available" class="button-tonal p-link" :href="`/pdf/${p.pdf_path}`" target="_blank" rel="noopener">PDF ↗</a>
        </div>
      </div>
    </section>

    <section v-if="mediaKinds.video || mediaKinds.frames" class="media-sec" v-reveal>
      <h2 class="sec-title">{{ t('detail.media') }}</h2>
      <div class="media-row">
        <MediaCard v-if="mediaKinds.video" :item="mediaKinds.video" />
        <MediaCard v-if="mediaKinds.frames" :item="mediaKinds.frames" />
      </div>
    </section>
    <section v-if="project.demo !== 'gallery' && galleryImages.length" class="media-sec" v-reveal>
      <DemoGallery :images="galleryImages" />
    </section>
  </div>

  <div class="page container" v-else-if="content.loaded">
    <div class="missing">
      <p>404 · {{ route.params.id }}</p>
      <router-link class="button-tonal" to="/projects">{{ t('detail.back') }}</router-link>
    </div>
  </div>
</template>

<style scoped>
.detail { padding-bottom: 72px; }
.head { margin-bottom: 28px; padding: 30px; border-radius: var(--radius-lg); background: var(--surface-low); }
.back { min-height: 44px; margin-bottom: 28px; padding: 8px 15px; border-radius: 13px; font-size: 12px; }
.back span { font-size: 17px; }
.head .eyebrow { margin-bottom: 15px; }
.name { margin: 0; font-family: var(--font-display); font-size: clamp(34px, 4.8vw, 58px); font-weight: 700; letter-spacing: -0.045em; line-height: 1.12; overflow-wrap: anywhere; }
.tagline { max-width: 66ch; margin: 14px 0 19px; color: var(--text-dim); font-size: 15px; line-height: 1.8; }
.chips { display: flex; align-items: center; flex-wrap: wrap; }
.chips .repo-path { margin-inline-start: 6px; }
.demo-sec { margin-bottom: 30px; }
.demo-wrap { position: relative; }
.open-demo {
  position: absolute; top: 16px; inset-inline-end: 16px; z-index: 3;
  max-width: calc(100% - 32px); padding: 7px 12px; border-radius: 999px;
  background: rgba(30, 32, 37, 0.8); color: #dde1ff;
  -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px);
  font-size: 11px; line-height: 1.5;
}
.open-demo:hover { background: var(--primary); color: var(--on-primary); text-decoration: none; }
.body-sec { margin-bottom: 34px; }
.cols { display: grid; grid-template-columns: minmax(0, 1.08fr) minmax(0, 0.92fr); gap: 22px; }
.panel { min-width: 0; padding: 28px; border-radius: var(--radius-lg); background: var(--surface-low); }
.sec-title { margin: 0 0 16px; font-family: var(--font-display); font-size: 23px; font-weight: 600; letter-spacing: -0.025em; line-height: 1.35; }
.detail-text { margin-top: 0; font-size: 15px; line-height: 1.95; }
.desc-text { margin-bottom: 0; color: var(--text-dim); font-size: 14px; line-height: 1.9; }
.highlights { display: flex; flex-direction: column; gap: 7px; list-style: none; margin: 0; padding: 0; }
.highlights li { position: relative; padding-block: 12px; padding-inline: 28px 14px; border-radius: 12px; background: var(--surface-high); color: var(--text-dim); font-size: 13px; line-height: 1.65; }
.highlights li::before { content: ''; position: absolute; inset-inline-start: 13px; top: 20px; width: 5px; height: 5px; border-radius: 50%; background: var(--accent); }
.stack-title { margin-top: 24px; }
.papers-sec, .media-sec { margin-bottom: 32px; }
.p-body { display: flex; flex: 1; min-width: 0; flex-direction: column; gap: 5px; }
.p-title { color: var(--text); font-size: 15px; font-weight: 600; }
.p-meta { color: var(--text-dim); font-size: 12px; }
.p-link { flex-shrink: 0; min-height: 44px; padding: 8px 16px; border-radius: 13px; font-size: 12px; }
.media-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr)); gap: 20px; }
.missing { padding: 30px; border-radius: var(--radius-lg); background: var(--surface-low); color: var(--text-dim); }
:dir(rtl) .name, :dir(rtl) .sec-title { letter-spacing: 0; }
:dir(rtl) .open-demo { border-radius: 18px; }
@media (max-width: 900px) { .cols { grid-template-columns: 1fr; } }
@media (max-width: 640px) {
  .head { padding: 24px; }
  .panel { padding: 23px; border-radius: 24px; }
  .paper { flex-direction: column; align-items: flex-start; gap: 13px; }
  .open-demo { top: 12px; inset-inline-end: 12px; }
  .chips .repo-path { margin-block: 5px 0; margin-inline: 0; flex-basis: 100%; }
}
</style>
