<script setup>
import { t } from '../i18n.js'
import { theme, themePresets, setTheme } from '../theme.js'

function themeName(id) {
  return t(`theme${id[0].toUpperCase()}${id.slice(1)}`)
}
</script>

<template>
  <section class="theme-picker" aria-labelledby="theme-template-title">
    <div class="theme-heading">
      <h3 id="theme-template-title">{{ t('themeTitle') }}</h3>
      <p>{{ t('themeHint') }}</p>
    </div>
    <div class="theme-grid" role="group" :aria-label="t('themeTitle')">
      <button
        v-for="preset in themePresets"
        :key="preset.id"
        type="button"
        class="theme-option"
        :class="{ selected: theme === preset.id }"
        :style="{
          background: preset.colors.panel,
          borderColor: theme === preset.id ? preset.colors.acc : preset.colors.bd,
          color: preset.colors.tx,
          '--template-accent': preset.colors.acc,
        }"
        :aria-label="t('themeApply', themeName(preset.id))"
        :aria-pressed="theme === preset.id"
        @click="setTheme(preset.id)"
      >
        <span class="theme-swatches" aria-hidden="true">
          <i :style="{ background: preset.colors.acc }"></i>
          <i :style="{ background: preset.colors.cy }"></i>
          <i :style="{ background: preset.colors.pur }"></i>
        </span>
        <span class="theme-name">{{ themeName(preset.id) }}</span>
        <span v-if="theme === preset.id" class="theme-check" aria-hidden="true">✓</span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.theme-picker { width: 100%; max-width: 580px; margin: auto; }
.theme-heading { display: flex; align-items: baseline; gap: 10px; margin-bottom: 8px; }
.theme-heading h3 { color: var(--artilus-ink); font-size: 12px; font-weight: 600; white-space: nowrap; }
.theme-heading p { color: var(--artilus-muted); font-size: 11px; }
.theme-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.theme-option {
  position: relative; min-width: 0; min-height: 58px; padding: 10px 24px 10px 10px;
  border: 1px solid; border-radius: 8px; text-align: left;
  transition: transform .15s ease, box-shadow .15s ease;
}
.theme-option:hover { transform: translateY(-1px); }
.theme-option.selected { box-shadow: 0 0 0 1px var(--template-accent); }
.theme-option:focus-visible { outline: 2px solid var(--artilus-ink); outline-offset: 2px; }
.theme-swatches { display: flex; gap: 4px; margin-bottom: 7px; }
.theme-swatches i { width: 14px; height: 6px; border-radius: 3px; }
.theme-name { display: block; overflow: hidden; font-size: 11px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.theme-check { position: absolute; top: 9px; right: 9px; color: var(--template-accent); font-weight: 700; }
@media (max-width: 1100px) {
  .theme-heading { display: block; }
  .theme-heading p { margin-top: 3px; }
  .theme-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (prefers-reduced-motion: reduce) {
  .theme-option { transition: none; }
}
</style>
