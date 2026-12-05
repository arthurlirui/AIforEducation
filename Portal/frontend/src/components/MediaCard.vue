<script setup>
/** MediaCard — 带标题的媒体卡: video | frames | image, 按 manifest 条目渲染。 */
import FrameSeqPlayer from './FrameSeqPlayer.vue'
import { t } from '../i18n.js'

const props = defineProps({
  item: { type: Object, required: true }, // {id, kind, url|urls, fps}
  label: { type: String, default: '' },
})
</script>

<template>
  <div class="media-card">
    <video
      v-if="item.kind === 'video'"
      :src="item.url"
      muted
      autoplay
      loop
      playsinline
      controls
    ></video>
    <FrameSeqPlayer v-else-if="item.kind === 'frames'" :urls="item.urls" :fps="item.fps || 12" />
    <img v-else :src="item.url" loading="lazy" :alt="item.id" />
    <div class="caption">
      <span>{{ label || (item.kind === 'video' ? t('media.video') : item.kind === 'frames' ? t('media.frames') : '') }}</span>
      <span v-if="item.kind === 'frames'" class="n">{{ item.urls.length }}f · {{ item.fps }}fps</span>
    </div>
  </div>
</template>

<style scoped>
.n { font-family: var(--font-mono); font-size: 11px; color: var(--text-faint); }
</style>
