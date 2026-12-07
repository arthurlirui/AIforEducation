<script setup>
/**
 * ProjectSection — 单个项目展厅: 编号 + 双语介绍 + 主题色聚光灯
 * + 演示 (共用 DemoView, 右上角入口可跳独立页 #/demo/<id>)
 * + 媒体卡 (视频/帧序列) 与图库随 manifest 降级。
 */
import { computed } from 'vue'
import { i18n, t } from '../i18n.js'
import DemoView from './DemoView.vue'
import DemoGallery from './demos/DemoGallery.vue'
import MediaCard from './MediaCard.vue'

const props = defineProps({
  project: { type: Object, required: true },
  index: { type: Number, required: true },
  total: { type: Number, required: true },
  media: { type: Array, default: () => [] }, // 该项目的 manifest 条目
})

const mediaKinds = computed(() => ({
  video: props.media.find((m) => m.kind === 'video'),
  frames: props.media.find((m) => m.kind === 'frames'),
}))
const galleryImages = computed(() => props.media.filter((m) => m.kind === 'image'))

const layout = computed(() => (props.project.demo === 'gallery' ? 'gallery' : 'split'))
</script>

<template>
  <section :id="`proj-${project.id}`" class="hall" :style="{ '--spot': project.accent + '14', '--spot-2': project.accent + '0d' }">
    <div class="spotlight"></div>
    <div class="inner container">
      <div class="section-eyebrow">
        <span class="no" :style="{ color: project.accent }">{{ String(index + 1).padStart(2, '0') }} / {{ String(total).padStart(2, '0') }}</span>
        <span class="rule" :style="{ background: `linear-gradient(90deg, ${project.accent}, transparent)` }"></span>
        <span class="label">{{ t('projects.eyebrow') }}</span>
      </div>

      <div class="cols" :class="{ stack: layout === 'gallery' }">
        <div class="info">
          <h3 class="name" :style="{ color: project.accent }">
            {{ i18n.lang === 'zh' ? project.name_zh : project.name_en }}
          </h3>
          <p class="tagline">{{ i18n.lang === 'zh' ? project.tagline_zh : project.tagline_en }}</p>
          <p class="desc">{{ i18n.lang === 'zh' ? project.desc_zh : project.desc_en }}</p>
          <div class="keywords">
            <span
              v-for="(k, i) in (i18n.lang === 'zh' ? project.keywords_zh : project.keywords_en)"
              :key="k" class="keyword-chip"
              :style="{ borderColor: project.accent + '40', color: project.accent }"
            >{{ k }}</span>
          </div>
          <p class="repo-path">{{ project.repo_path }}</p>
        </div>

        <div class="demo">
          <!-- 演示 + 独立页入口 -->
          <DemoView :project="project" :images="galleryImages" />
          <a
            v-if="project.demo !== 'gallery'"
            class="open-page"
            :href="`#/demo/${project.id}`"
            :title="t('demo.openpage')"
          >{{ t('demo.openpage') }} ↗</a>
        </div>
      </div>

      <!-- 真实管线媒体 (缺失自动不渲染) -->
      <div v-if="mediaKinds.video || mediaKinds.frames" class="media-row">
        <MediaCard v-if="mediaKinds.video" :item="mediaKinds.video" class="wide" />
        <MediaCard v-if="mediaKinds.frames" :item="mediaKinds.frames" class="wide" />
      </div>
      <!-- 非 gallery 型项目如有多余截图, 附在演示下方 -->
      <div v-if="project.demo !== 'gallery' && galleryImages.length" class="media-row">
        <DemoGallery :images="galleryImages" />
      </div>
    </div>
  </section>
</template>

<style scoped>
.hall { padding: 90px 0 30px; }
.inner { position: relative; }
.cols {
  display: grid;
  grid-template-columns: minmax(300px, 5fr) 7fr;
  gap: 44px;
  align-items: start;
}
.cols.stack { grid-template-columns: 1fr; }
.info { padding-top: 6px; }
.name {
  font-family: var(--font-display);
  font-size: clamp(24px, 3vw, 34px);
  font-weight: 600;
  margin: 0 0 10px;
  letter-spacing: 0.02em;
}
.tagline {
  font-size: 15px;
  color: var(--text-dim);
  margin: 0 0 16px;
  line-height: 1.65;
}
.desc {
  font-size: 14.5px;
  color: var(--text);
  opacity: 0.86;
  margin: 0 0 18px;
  line-height: 1.85;
}
.keywords { margin-bottom: 14px; }
.demo { position: relative; }
.open-page {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 3;
  font-size: 11.5px;
  letter-spacing: 0.06em;
  color: var(--text-dim);
  background: rgba(10, 10, 15, 0.65);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px 12px;
  text-decoration: none;
  backdrop-filter: blur(4px);
  transition: color 0.2s, border-color 0.2s;
}
.open-page:hover { color: var(--gold); border-color: var(--gold); text-decoration: none; }
.media-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 14px;
  margin-top: 22px;
}
.media-row .wide { grid-column: span 1; }
@media (max-width: 900px) {
  .cols { grid-template-columns: 1fr; gap: 24px; }
  .media-row .wide { grid-column: 1 / -1; }
}
</style>
