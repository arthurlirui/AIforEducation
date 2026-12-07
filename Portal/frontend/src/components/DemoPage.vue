<script setup>
/**
 * DemoPage — 演示独立页 (#/demo/<id>): 沉浸式大画布 + 项目简介 + 媒体卡。
 * 与主页展区共用 DemoView; 大画布通过 CSS 覆盖 .demo-stage 尺寸实现。
 * 导航栏在本页隐藏, 故自带语言切换。
 */
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { i18n, t, toggleLang } from '../i18n.js'
import DemoView from './DemoView.vue'
import MediaCard from './MediaCard.vue'
import DemoGallery from './demos/DemoGallery.vue'

const props = defineProps({
  project: { type: Object, required: true },
  media: { type: Array, default: () => [] },
})

const galleryImages = computed(() => props.media.filter((m) => m.kind === 'image'))
const videoItem = computed(() => props.media.find((m) => m.kind === 'video'))
const framesItem = computed(() => props.media.find((m) => m.kind === 'frames'))
const nameText = computed(() => (i18n.lang === 'zh' ? props.project.name_zh : props.project.name_en))

const back = () => { location.hash = '' }

watch(nameText, (n) => { document.title = `${n} — AIforEducation` })
onMounted(() => {
  document.title = `${nameText.value} — AIforEducation`
})
onBeforeUnmount(() => {
  document.title = 'AIforEducation · Digital Art Gallery'
})
</script>

<template>
  <div class="demo-page" :style="{ '--accent': project.accent }">
    <div class="head container">
      <div class="head-top">
        <a class="back" href="#" @click.prevent="back">‹ {{ t('demo.back') }}</a>
        <button
          class="lang"
          @click="toggleLang"
          :title="i18n.lang === 'zh' ? 'Switch to English' : '切换到中文'"
        >{{ i18n.lang === 'zh' ? 'EN' : '中' }}</button>
      </div>
      <div class="titles">
        <h1 class="name" :style="{ color: project.accent }">{{ nameText }}</h1>
        <p class="tagline">{{ i18n.lang === 'zh' ? project.tagline_zh : project.tagline_en }}</p>
      </div>
      <div class="meta">
        <span
          v-for="k in (i18n.lang === 'zh' ? project.keywords_zh : project.keywords_en)"
          :key="k" class="keyword-chip"
          :style="{ borderColor: project.accent + '40', color: project.accent }"
        >{{ k }}</span>
      </div>
    </div>

    <div class="stage container">
      <DemoView :project="project" :images="galleryImages" />
    </div>

    <p class="desc container">
      {{ i18n.lang === 'zh' ? project.desc_zh : project.desc_en }}
      <span class="repo-path">{{ project.repo_path }}</span>
    </p>

    <!-- 真实管线媒体 (缺失自动不渲染) -->
    <div v-if="videoItem || framesItem" class="media-row container">
      <MediaCard v-if="videoItem" :item="videoItem" />
      <MediaCard v-if="framesItem" :item="framesItem" />
    </div>
    <!-- gallery 型项目以外, 附带截图库 -->
    <div v-if="project.demo !== 'gallery' && galleryImages.length" class="media-row container">
      <DemoGallery :images="galleryImages" />
    </div>
  </div>
</template>

<style scoped>
.demo-page {
  min-height: 100vh;
  padding: 32px 0 80px;
  background:
    radial-gradient(900px 520px at 80% 0%, var(--spot, rgba(232, 176, 75, 0.07)), transparent 70%),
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
  transition: color 0.2s;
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
  height: clamp(420px, 72vh, 760px);
}
.stage :deep(.gallery .grid) { max-height: none; }
.stage { margin-bottom: 22px; }

.desc {
  color: var(--text);
  opacity: 0.85;
  font-size: 14.5px;
  line-height: 1.85;
  max-width: 820px;
  margin-bottom: 22px;
}
.desc .repo-path { margin-left: 12px; }
.media-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 14px;
  margin-bottom: 22px;
}
</style>
