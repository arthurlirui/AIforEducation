<script setup>
/** DemoGallery — keyboard-accessible manifest images and an Escape-dismissable lightbox. */
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { t } from '../../i18n.js'

defineProps({ images: { type: Array, default: () => [] } })

const lightbox = ref(null)
const lightboxEl = ref(null)
let previousFocus = null

const open = (img) => {
  previousFocus = document.activeElement
  lightbox.value = img
}
const close = async () => {
  lightbox.value = null
  await nextTick()
  previousFocus?.focus?.()
}
watch(lightbox, async (img) => {
  if (typeof document === 'undefined') return
  document.body.style.overflow = img ? 'hidden' : ''
  if (img) {
    await nextTick()
    lightboxEl.value?.focus()
  }
})
onBeforeUnmount(() => { document.body.style.overflow = '' })
</script>

<template>
  <div v-if="images.length" class="gallery demo-stage">
    <div class="grid" :class="{ few: images.length <= 3 }">
      <button v-for="img in images" :key="img.id" type="button" class="cell" @click="open(img)" :aria-label="`${t('gallery.enlarge')}: ${img.id}`">
        <img :src="img.url" loading="lazy" :alt="t('gallery.imageAlt', { id: img.id })" />
      </button>
    </div>
    <Teleport to="body">
      <div v-if="lightbox" ref="lightboxEl" class="lightbox" role="dialog" aria-modal="true" :aria-label="t('gallery.enlarge')" tabindex="-1" @click="close" @keydown.esc="close">
        <img :src="lightbox.url" :alt="t('gallery.imageAlt', { id: lightbox.id })" />
        <button type="button" class="lightbox-close" @click.stop="close">{{ t('gallery.close') }}<span aria-hidden="true"> ✕</span></button>
      </div>
    </Teleport>
  </div>
  <div v-else class="gallery-empty">{{ t('gallery.empty') }}</div>
</template>

<style scoped>
.demo-stage { aspect-ratio: auto; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; padding: 8px; max-height: 520px; overflow: hidden; }
.grid.few { grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }
.cell { padding: 0; border: 0; border-radius: 18px; background: var(--surface-lowest); aspect-ratio: 16 / 10; cursor: zoom-in; overflow: hidden; }
.cell img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: top; transition: transform 0.3s; }
.cell:hover img { transform: scale(1.025); }
.lightbox { position: fixed; inset: 0; z-index: 200; display: flex; align-items: center; justify-content: center; padding: 56px 5vw; background: rgba(12, 14, 19, 0.94); cursor: zoom-out; }
.lightbox img { max-width: 100%; max-height: 100%; border-radius: 18px; }
.lightbox-close { position: absolute; top: 20px; inset-inline-end: 20px; min-height: 44px; padding: 9px 17px; border: 0; border-radius: 999px; background: #282a2f; color: #e2e2e9; font-size: 12px; cursor: pointer; }
@media (max-width: 480px) { .grid { grid-template-columns: 1fr; } .lightbox { padding: 72px 20px 30px; } }
</style>
