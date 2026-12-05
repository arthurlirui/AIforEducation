<script setup>
/** DemoGallery — manifest 图片网格 (点击放大)。图片缺失时整个组件不渲染。 */
import { ref } from 'vue'
import { t } from '../../i18n.js'

const props = defineProps({
  images: { type: Array, default: () => [] }, // [{id, url}]
})

const lightbox = ref(null)

const open = (url) => { lightbox.value = url }
const close = () => { lightbox.value = null }
</script>

<template>
  <div v-if="images.length" class="gallery demo-stage">
    <div class="grid" :class="{ few: images.length <= 3 }">
      <button v-for="img in images" :key="img.id" class="cell" @click="open(img.url)">
        <img :src="img.url" loading="lazy" :alt="img.id" />
      </button>
    </div>
    <Teleport to="body">
      <div v-if="lightbox" class="lightbox" @click="close">
        <img :src="lightbox" alt="" />
      </div>
    </Teleport>
  </div>
  <div v-else class="empty">{{ t('gallery.empty') }}</div>
</template>

<style scoped>
.demo-stage {
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-soft);
  overflow: hidden;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 6px;
  padding: 6px;
  max-height: 420px;
  overflow: hidden;
}
.grid.few { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }
.cell {
  border: 0; padding: 0; margin: 0; background: #000;
  cursor: zoom-in; overflow: hidden; border-radius: 6px;
  aspect-ratio: 16 / 10;
}
.cell img {
  width: 100%; height: 100%; object-fit: cover; object-position: top;
  transition: transform 0.35s;
  display: block;
}
.cell:hover img { transform: scale(1.05); }
.empty {
  border: 1px dashed var(--line);
  border-radius: 10px;
  color: var(--text-faint);
  font-size: 13px;
  padding: 28px;
  text-align: center;
}
.lightbox {
  position: fixed; inset: 0; z-index: 200;
  background: rgba(5, 5, 8, 0.92);
  display: flex; align-items: center; justify-content: center;
  cursor: zoom-out;
  padding: 4vh 4vw;
}
.lightbox img { max-width: 100%; max-height: 100%; border-radius: 6px; }
</style>
