<script setup>
/** DemoView — 独立演示页 (/demo/:id): 沉浸大画布 + 简介 + 语言切换 + 管线媒体。 */
import { computed, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'
import { toggleLang } from '../i18n.js'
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
const nameText = computed(() =>
  project.value ? (locale.value === 'zh' ? project.value.name_zh : project.value.name_en) : '',
)

watch(
  nameText,
  (n) => {
    document.title = n ? `${n} — AIforEducation` : 'AIforEducation · Digital Art Gallery'
  },
  { immediate: true },
)
onBeforeUnmount(() => { document.title = 'AIforEducation · Digital Art Gallery' })
</script>

<template>
  <div class="demo-page" v-if="project" :style="{ '--accent': project.accent }">
    <div class="head container">
      <div class="head-top">
        <router-link class="back" to="/projects">‹ {{ t('demo.back') }}</router-link>
        <button
          class="lang"
          @click="toggleLang"
          :title="locale === 'zh' ? 'Switch to English' : '切换到中文'"
        >{{ locale === 'zh' ? 'EN' : '中' }}</button>
      </div>
      <h1 class="name" :style="{ color: project.accent }">{{ nameText }}</h1>
      <p class="tagline">{{ locale === 'zh' ? project.tagline_zh : project.tagline_en }}</p>
      <div class="meta">
        <span
          v-for="k in (locale === 'zh' ? project.keywords_zh : project.keywords_en)"
          :key="k" class="keyword-chip"
          :style="{ borderColor: project.accent + '40', color: project.accent }"
        >{{ k }}</span>
      </div>
    </div>

    <div class="stage container">
      <DemoHost :project="project" :images="galleryImages" />
    </div>

    <p class="desc container">
      {{ locale === 'zh' ? project.detail_zh : project.detail_en }}
    </p>

    <div v-if="mediaKinds.video || mediaKinds.frames" class="media-row container">
      <MediaCard v-if="mediaKinds.video" :item="mediaKinds.video" />
      <MediaCard v-if="mediaKinds.frames" :item="mediaKinds.frames" />
    </div>
    <div v-if="project.demo !== 'gallery' && galleryImages.length" class="media-row container">
      <DemoGallery :images="galleryImages" />
    </div>
  </div>

  <div class="page container" v-else-if="content.loaded">
    <p>{{ t('demo.notfound') }} — {{ route.params.id }}</p>
  </div>
</template>

<style scoped>
.demo-page {
  min-height: 100vh;
  padding: 32px 0 80px;
  background:
    radial-gradient(900px 520px at 80% 0%, color-mix(in srgb, var(--accent, #e8b04b) 7%, transparent), transparent 70%),
    var(--bg);
}
.head { display: flex; flex-direction: column; gap: 10px; margin-bottom: 26px; }
.head-top { display: flex; align-items: center; }
.lang {
  margin-left: auto;
  background: transparent;
  border: 1px solid var(--line);
  color: var(--text-dim);
  border-radius: 999px;
  width: 42px; height: 28px;
  font-size: 12px;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s;
}
.lang:hover { color: var(--gold); border-color: var(--gold); }
.back {
  color: var(--text-dim);
  font-size: 13px;
  letter-spacing: 0.1em;
  text-decoration: none;
  width: fit-content;
}
.back:hover { color: var(--accent); }
.name {
  font-family: var(--font-display);
  font-size: clamp(28px, 4vw, 44px);
  font-weight: 600;
  margin: 0;
  letter-spacing: 0.02em;
}
.tagline { color: var(--text-dim); margin: 0; font-size: 15px; }
.meta { margin-top: 4px; }

/* 独立页大画布: 覆盖 demo 组件的 16:10 固定比例 */
.stage :deep(.demo-stage) {
  aspect-ratio: auto;
  height: clamp(420px, 72svh, 760px);
}
.stage :deep(.gallery .grid) { max-height: none; }
.stage { margin-bottom: 22px; }
.desc {
  color: var(--text);
  opacity: 0.85;
  font-size: 14.5px;
  line-height: 1.9;
  max-width: 820px;
  margin-bottom: 22px;
}
.media-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 14px;
  margin-bottom: 22px;
}
@media (max-width: 768px) {
  .stage :deep(.demo-stage) { height: clamp(320px, 62svh, 560px); }
}
</style>
