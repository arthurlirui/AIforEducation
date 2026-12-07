<script setup>
/** ProjectDetailView — 项目详情页: 头区 + 演示 + 长文 + 亮点 + 技术栈 + 论文 + 管线媒体。 */
import { computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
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
const relatedPapers = computed(() =>
  project.value ? content.papersOfProject(project.value.id) : [],
)
const index = computed(() =>
  project.value ? content.projects.indexOf(project.value) : -1,
)

// 页面标题跟随
watch(
  () => project.value,
  (p) => {
    document.title = p
      ? `${locale.value === 'zh' ? p.name_zh : p.name_en} — AIforEducation`
      : 'AIforEducation · Digital Art Gallery'
  },
  { immediate: true },
)
onMounted(() => content.load())
</script>

<template>
  <div class="page container detail" v-if="project" :style="{ '--accent': project.accent }">
    <!-- 头区 -->
    <header class="head" v-reveal>
      <router-link class="back" to="/projects">{{ t('detail.back') }}</router-link>
      <div class="head-row">
        <span class="no">{{ String(index + 1).padStart(2, '0') }}</span>
        <h1 class="name" :style="{ color: project.accent }">
          {{ locale === 'zh' ? project.name_zh : project.name_en }}
        </h1>
      </div>
      <p class="tagline">{{ locale === 'zh' ? project.tagline_zh : project.tagline_en }}</p>
      <div class="chips">
        <span
          v-for="k in (locale === 'zh' ? project.keywords_zh : project.keywords_en)"
          :key="k" class="keyword-chip"
          :style="{ borderColor: project.accent + '40', color: project.accent }"
        >{{ k }}</span>
        <span class="repo-path">{{ project.repo_path }}</span>
      </div>
    </header>

    <!-- 演示 -->
    <section class="demo-sec" v-reveal>
      <div class="demo-wrap">
        <DemoHost :project="project" :images="galleryImages" />
        <router-link
          v-if="project.demo !== 'gallery'"
          class="open-demo"
          :to="`/demo/${project.id}`"
        >{{ t('detail.openDemo') }} ↗</router-link>
      </div>
    </section>

    <!-- 长文 + 亮点 -->
    <section class="body-sec" v-reveal>
      <div class="cols">
        <div class="overview">
          <h2 class="sec-title">{{ t('detail.overview') }}</h2>
          <p class="detail-text">{{ locale === 'zh' ? project.detail_zh : project.detail_en }}</p>
          <p class="desc-text">{{ locale === 'zh' ? project.desc_zh : project.desc_en }}</p>
        </div>
        <aside class="facts">
          <h2 class="sec-title">{{ t('detail.highlights') }}</h2>
          <ul class="highlights">
            <li
              v-for="(h, i) in (locale === 'zh' ? project.highlights_zh : project.highlights_en)"
              :key="i"
            >{{ h }}</li>
          </ul>
          <h2 class="sec-title">{{ t('detail.techStack') }}</h2>
          <div>
            <span v-for="s in project.tech_stack" :key="s" class="keyword-chip">{{ s }}</span>
          </div>
        </aside>
      </div>
    </section>

    <!-- 相关论文 -->
    <section class="papers-sec" v-if="relatedPapers.length" v-reveal>
      <h2 class="sec-title">{{ t('detail.papers') }}</h2>
      <div class="papers">
        <div v-for="p in relatedPapers" :key="p.id" class="paper">
          <div class="p-body">
            <span class="p-title">{{ p.title }}</span>
            <span class="p-meta">{{ p.venue }} · {{ locale === 'zh' ? p.status_zh : p.status_en }}</span>
          </div>
          <a v-if="p.pdf_available" class="p-link" :href="`/pdf/${p.pdf_path}`" target="_blank" rel="noopener">PDF ↗</a>
        </div>
      </div>
    </section>

    <!-- 管线媒体 (缺失自动不渲染) -->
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
    <p class="missing">404 · {{ route.params.id }}</p>
    <router-link to="/projects">{{ t('detail.back') }}</router-link>
  </div>
</template>

<style scoped>
.detail { padding-bottom: 70px; }
.head { margin-bottom: 30px; }
.back {
  color: var(--text-dim);
  font-size: 13px;
  letter-spacing: 0.08em;
  text-decoration: none;
}
.back:hover { color: var(--accent); }
.head-row { display: flex; align-items: baseline; gap: 18px; margin-top: 14px; }
.no {
  font-family: var(--font-mono);
  font-size: 15px;
  color: var(--accent);
  letter-spacing: 0.1em;
}
.name {
  font-family: var(--font-display);
  font-size: clamp(30px, 4.6vw, 52px);
  font-weight: 600;
  margin: 0;
  letter-spacing: 0.02em;
  line-height: 1.15;
}
.tagline { color: var(--text-dim); margin: 12px 0 16px; font-size: 16px; }
.chips { display: flex; align-items: center; flex-wrap: wrap; gap: 2px; }
.chips .repo-path { margin-left: 12px; }

.demo-sec { margin-bottom: 40px; }
.demo-wrap { position: relative; }
.open-demo {
  position: absolute;
  top: 12px; right: 12px;
  z-index: 3;
  font-size: 11.5px;
  letter-spacing: 0.06em;
  color: var(--text-dim);
  background: var(--nav-bg);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px 12px;
  text-decoration: none;
  backdrop-filter: blur(4px);
  transition: color 0.2s, border-color 0.2s;
}
.open-demo:hover { color: var(--gold); border-color: var(--gold); text-decoration: none; }

.body-sec { margin-bottom: 48px; }
.cols {
  display: grid;
  grid-template-columns: 7fr 5fr;
  gap: 52px;
}
.sec-title {
  font-family: var(--font-display);
  font-size: 21px;
  font-weight: 600;
  margin: 0 0 14px;
  letter-spacing: 0.02em;
}
.detail-text { font-size: 15.5px; line-height: 1.95; opacity: 0.92; }
.desc-text { font-size: 14px; line-height: 1.9; color: var(--text-dim); }
.highlights { list-style: none; margin: 0 0 28px; padding: 0; }
.highlights li {
  position: relative;
  padding: 0 0 12px 22px;
  font-size: 14px;
  color: var(--text-dim);
  line-height: 1.6;
}
.highlights li::before {
  content: '—';
  position: absolute;
  left: 0;
  color: var(--accent);
}

.papers-sec, .media-sec { margin-bottom: 44px; }
.papers { display: flex; flex-direction: column; gap: 10px; }
.paper {
  display: flex; align-items: center; gap: 20px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--card);
  padding: 16px 20px;
  transition: border-color 0.25s, background 0.25s;
}
.paper:hover { border-color: var(--gold); background: var(--card-hover); }
.p-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.p-title { font-size: 15px; font-weight: 600; }
.p-meta { font-size: 12.5px; color: var(--text-dim); }
.p-link { font-size: 13px; white-space: nowrap; }
.media-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 14px;
}
.missing { color: var(--text-dim); font-size: 20px; }

@media (max-width: 900px) {
  .cols { grid-template-columns: 1fr; gap: 32px; }
}
</style>
