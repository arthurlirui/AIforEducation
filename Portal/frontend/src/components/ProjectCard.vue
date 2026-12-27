<script setup>
/** ProjectCard — one tonal material surface, shared by the home and collection grids. */
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { localized } from '../locale.js'

const props = defineProps({
  project: { type: Object, required: true },
  index: { type: Number, required: true },
  big: { type: Boolean, default: false },
})

const { t, locale } = useI18n()
const name = computed(() => localized(props.project, 'name', locale.value))
const tagline = computed(() => localized(props.project, 'tagline', locale.value))
const showTechnicalName = computed(() => name.value !== props.project.name_en)
</script>

<template>
  <router-link
    class="cell" :class="{ big }"
    :to="`/project/${project.id}`"
    :style="{ '--accent': project.accent }"
    :aria-label="`${t('action.openProject')}: ${name}`"
  >
    <span class="card-top">
      <span class="glyph" :class="project.category" aria-hidden="true">
        <svg v-if="project.category === 'art'" viewBox="0 0 24 24"><circle cx="8" cy="8" r="2.6" /><circle cx="16" cy="9" r="2.6" /><circle cx="9" cy="16" r="2.6" /><circle cx="16.5" cy="16" r="1.5" /></svg>
        <svg v-else-if="project.category === 'teaching'" viewBox="0 0 24 24"><path d="M12 5v14M3 6h6c1.5 0 3 1 3 2M21 6h-6c-1.5 0-3 1-3 2M3 6v13h6c1.5 0 3-1 3-1m9-12v13h-6c-1.5 0-3-1-3-1" /></svg>
        <svg v-else viewBox="0 0 24 24"><rect x="4" y="4" width="6" height="6" rx="1.5" /><rect x="14" y="14" width="6" height="6" rx="1.5" /><path d="m10 7 7 7m0-7v7h-7" /></svg>
      </span>
      <span class="idx">{{ String(index + 1).padStart(2, '0') }}</span>
    </span>
    <span class="name">{{ name }}</span>
    <span v-if="showTechnicalName" class="technical-name">{{ project.name_en }}</span>
    <span class="tagline">{{ tagline }}</span>
    <span class="card-foot">
      <span class="cat">{{ t(`projects.${project.category}`) }}</span>
      <span class="go" aria-hidden="true">
        <span>{{ t('action.openProject') }}</span>
        <svg viewBox="0 0 24 24"><path d="M7 17 17 7M7 7h10v10" /></svg>
      </span>
    </span>
  </router-link>
</template>

<style scoped>
.cell {
  position: relative;
  display: flex; flex-direction: column;
  min-width: 0; min-height: 266px;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface-low);
  color: var(--text);
  overflow: hidden;
  isolation: isolate;
  transition: transform var(--duration-short), background-color var(--duration-short), box-shadow var(--duration-short);
}
.cell::before {
  content: '';
  position: absolute; z-index: -1; inset: 0;
  background: radial-gradient(190px 190px at 100% 0%, color-mix(in srgb, var(--accent) 15%, transparent), transparent 75%);
  opacity: 0;
  transition: opacity var(--duration-short);
}
.cell:hover { transform: translateY(-4px); background: var(--surface-high); box-shadow: var(--shadow-hover); text-decoration: none; }
.cell:hover::before { opacity: 1; }
.card-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 23px; }
.glyph {
  display: inline-flex; align-items: center; justify-content: center;
  width: 46px; height: 46px; flex-shrink: 0;
  border-radius: 16px;
  background: linear-gradient(140deg, color-mix(in srgb, var(--accent) 65%, var(--primary)), var(--primary));
  color: var(--on-primary);
}
.glyph svg { width: 25px; height: 25px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.idx { color: var(--text-faint); font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.05em; }
.name { margin-bottom: 4px; font-family: var(--font-display); font-size: 25px; font-weight: 600; letter-spacing: -0.03em; line-height: 1.3; overflow-wrap: anywhere; }
.technical-name {
  margin-bottom: 11px;
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.02em;
  line-height: 1.45;
  overflow-wrap: anywhere;
}
.tagline { color: var(--text-dim); font-size: 13px; line-height: 1.75; }
.card-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: auto; padding-top: 24px; }
.cat { display: inline-flex; align-items: center; min-height: 28px; padding: 4px 10px; border-radius: 999px; background: var(--surface-highest); color: var(--text-dim); font-size: 11px; font-weight: 500; }
.go { display: inline-flex; align-items: center; gap: 5px; color: var(--primary); font-size: 12px; font-weight: 600; }
.go svg { width: 18px; height: 18px; flex-shrink: 0; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; transition: transform var(--duration-short); }
.cell:hover .go svg { transform: translate(2px, -2px); }
.cell.big .name { font-size: 28px; }
:dir(rtl) .cell:hover .go svg { transform: translate(-2px, -2px); }
:dir(rtl) .technical-name { direction: ltr; text-align: end; }
@media (max-width: 480px) {
  .cell { min-height: 248px; padding: 21px; border-radius: 24px; }
  .go > span { font-size: 11px; }
}
</style>
