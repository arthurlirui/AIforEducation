<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { artilusText } from '../../artilus/text.js'
import ModeSwitch from './ModeSwitch.vue'

defineProps({
  step: { type: String, required: true },
  title: { type: String, required: true },
  subtitle: { type: String, required: true },
  hideModeSwitch: { type: Boolean, default: false },
})
const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
</script>
<template>
  <main class="experience-page container">
    <header class="experience-header">
      <div>
        <p class="step">{{ step }}</p>
        <h1>{{ title }}</h1>
        <p class="subtitle">{{ subtitle }}</p>
      </div>
      <a class="guide-link" :href="`/experience/gallery?tour=1`" :title="text.guided" @click.prevent="$router.push({ path: '/experience/gallery', query: { tour: '1' } })">
        <span class="guide-icon" aria-hidden="true">↗</span>{{ text.guided }}
      </a>
    </header>
    <ModeSwitch v-if="!hideModeSwitch" />
    <slot name="stage" />
    <slot />
  </main>
</template>
<style scoped>
.experience-page { padding: 128px 0 24px; }
.experience-header { display: flex; align-items: flex-end; gap: 24px; justify-content: space-between; margin-bottom: 28px; }
.step { margin: 0 0 11px; color: var(--secondary); font-size: 11px; font-weight: 650; letter-spacing: .13em; }
h1 { max-width: 850px; margin: 0; font-size: clamp(32px, 4.5vw, 51px); font-weight: 650; line-height: 1.18; letter-spacing: -.042em; font-family: var(--font-display); }
.subtitle { max-width: 770px; margin: 15px 0 0; color: var(--text-dim); font-size: 14px; line-height: 1.8; }
.guide-link { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; color: var(--text-dim); font-size: 12px; }
.guide-link:hover { color: var(--primary); text-decoration: none; }
.guide-icon { display: inline-flex; align-items: center; justify-content: center; width: 32px; height: 32px; border: 1px solid var(--line-soft); border-radius: 50%; }
@media (max-width: 700px) { .experience-page { padding-top: 100px; } .experience-header { display: block; margin-bottom: 22px; } h1 { font-size: 33px; } .subtitle { font-size: 13px; } .guide-link { margin-top: 16px; } }
</style>
