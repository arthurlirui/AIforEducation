<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { artilusText } from '../../artilus/text.js'
defineProps({ status: { type: String, required: true }, poster: { type: String, required: true }, error: { type: String, default: '' } })
const emit = defineEmits(['retry'])
const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
</script>
<template>
  <transition name="fade">
    <div v-if="status !== 'ready'" class="loading-scene" :class="{ failed: status === 'error' }">
      <img :src="poster" alt="Artilus Blender scene preview" @error="$event.target.style.opacity = 0" />
      <div class="loading-content">
        <span class="loader" aria-hidden="true"></span>
        <strong>{{ status === 'error' ? text.loadFail : text.load }}</strong>
        <p v-if="status === 'loading'">{{ text.loadNote }}</p>
        <p v-else>{{ text.fallback }}</p>
        <button v-if="status === 'error'" type="button" class="button-tonal" @click="emit('retry')">{{ text.reload }}</button>
      </div>
    </div>
  </transition>
</template>
<style scoped>
.loading-scene { position: absolute; inset: 0; z-index: 5; overflow: hidden; background: var(--artilus-deep); }
.loading-scene img { width: 100%; height: 100%; object-fit: cover; opacity: .42; filter: blur(2px); }
.loading-content { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 14px; padding: 30px; text-align: center; background: rgba(13,37,46,.42); color: #f7f3ea; }
.loading-content strong { font-size: 20px; font-weight: 600; }
.loading-content p { margin: 0; color: #bfcec9; font-size: 13px; }
.loader { width: 28px; height: 28px; margin-bottom: 5px; border: 2px solid rgba(247,243,234,.3); border-top-color: #40c0b3; border-radius: 50%; animation: spin 1.2s linear infinite; }
.failed .loader { border-color: #f07152; animation: none; transform: rotate(45deg); }
.fade-leave-active { transition: opacity .4s; }
.fade-leave-to { opacity: 0; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
