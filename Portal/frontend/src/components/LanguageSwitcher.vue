<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { supportedLocales } from '../locale.js'

const props = defineProps({ modelValue: { type: String, default: '' } })
const emit = defineEmits(['update:modelValue'])
const { t, locale } = useI18n()
const selected = computed(() => props.modelValue || locale.value)
const label = computed(() => t('nav.language'))
</script>

<template>
  <select class="language-switcher" :value="selected" :aria-label="label" :title="label" @change="emit('update:modelValue', $event.target.value)">
    <option v-for="language in supportedLocales" :key="language.code" :value="language.code">{{ language.label }}</option>
  </select>
</template>

<style scoped>
.language-switcher { min-width: 82px; min-height: 38px; padding: 5px 8px; border: 0; border-radius: 10px; background: transparent; color: var(--text-dim); font-family: inherit; font-size: 12px; font-weight: 550; cursor: pointer; }
.language-switcher:hover { background: var(--primary-soft); color: var(--primary); }
.language-switcher option { background: var(--surface-low); color: var(--text); }
@media (max-width: 480px) { .language-switcher { min-width: 70px; padding-inline: 4px; font-size: 11px; } }
</style>
