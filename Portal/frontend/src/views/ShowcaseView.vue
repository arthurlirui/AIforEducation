<script setup>
/** ShowcaseView — external AI × Three.js experiments, with the same material language as projects. */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { localized, localizedList } from '../locale.js'
import { SHOWCASE, SHOWCASE_CATEGORIES } from '../data/showcase.js'

const { t, locale } = useI18n()
const filter = ref('all')

const filters = ['all', ...SHOWCASE_CATEGORIES.map((c) => c.id)]
const shown = computed(() =>
  filter.value === 'all' ? SHOWCASE : SHOWCASE.filter((d) => d.cat === filter.value),
)
const accentOf = (cat) => SHOWCASE_CATEGORIES.find((c) => c.id === cat)?.accent || '#7a94ff'
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="label">{{ t('showcase.kicker') }}</span></div>
    <h1 class="page-title">{{ t('showcase.title') }}</h1>
    <p class="page-sub">{{ t('showcase.sub') }}</p>

    <div class="filter-row">
      <button
        type="button" v-for="f in filters" :key="f"
        class="filter" :class="{ on: filter === f }"
        :aria-pressed="filter === f" @click="filter = f"
      >{{ t(`showcase.${f}`) }}</button>
    </div>

    <div class="gallery-grid" v-reveal>
      <a
        v-for="(d, i) in shown" :key="d.id"
        class="cell" :style="{ '--accent': accentOf(d.cat) }"
        :href="d.url" target="_blank" rel="noopener noreferrer"
      >
        <span class="head">
          <span class="glyph" :class="d.cat" aria-hidden="true">
            <svg v-if="d.cat === 'generate'" viewBox="0 0 24 24"><path d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7zM19 16l.7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7z" /></svg>
            <svg v-else-if="d.cat === 'sense'" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" /><path d="M3 12c2-4 5-6 9-6s7 2 9 6c-2 4-5 6-9 6s-7-2-9-6Z" /></svg>
            <svg v-else-if="d.cat === 'visualize'" viewBox="0 0 24 24"><path d="M4 19V5m0 14h16M7 15l4-5 3 2 5-7" /></svg>
            <svg v-else-if="d.cat === 'codegen'" viewBox="0 0 24 24"><path d="m8 6-5 6 5 6m8-12 5 6-5 6M14 4l-4 16" /></svg>
            <svg v-else viewBox="0 0 24 24"><circle cx="7" cy="8" r="3" /><circle cx="17" cy="8" r="3" /><circle cx="12" cy="17" r="3" /><path d="m7 11 2 3m7-3-2 3m-4-6h5" /></svg>
          </span>
          <span class="head-meta"><span class="idx">{{ String(i + 1).padStart(2, '0') }} · {{ d.year }}</span><span class="external" aria-hidden="true">↗</span></span>
        </span>
        <span class="name">{{ localized(d, 'title', locale) }}</span>
        <span class="author">{{ d.author }}</span>
        <span class="desc">{{ localized(d, 'desc', locale) }}</span>
        <span class="tech"><span v-for="tag in localizedList(d, 'tech', locale)" :key="tag" class="chip">{{ tag }}</span></span>
        <span class="foot"><span class="cat">{{ t(`showcase.${d.cat}`) }}</span><span class="visit">{{ t('showcase.visit') }}</span></span>
      </a>
    </div>
  </div>
</template>

<style scoped>
.cell {
  position: relative;
  display: flex; flex-direction: column; align-items: flex-start;
  min-width: 0; min-height: 340px;
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--surface-low);
  color: var(--text);
  overflow: hidden;
  isolation: isolate;
  transition: transform var(--duration-short), background-color var(--duration-short), box-shadow var(--duration-short);
}
.cell::before { content: ''; position: absolute; z-index: -1; inset: 0; background: radial-gradient(210px 170px at 100% 0%, color-mix(in srgb, var(--accent) 15%, transparent), transparent 75%); opacity: 0; transition: opacity var(--duration-short); }
.cell:hover { transform: translateY(-4px); background: var(--surface-high); box-shadow: var(--shadow-hover); text-decoration: none; }
.cell:hover::before { opacity: 1; }
.head { display: flex; align-items: flex-start; justify-content: space-between; width: 100%; gap: 10px; margin-bottom: 22px; }
.glyph {
  display: inline-flex; align-items: center; justify-content: center;
  width: 46px; height: 46px; flex-shrink: 0; border-radius: 16px;
  background: color-mix(in srgb, var(--accent) 16%, var(--surface-high)); color: var(--primary);
}
.glyph svg { width: 25px; height: 25px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.head-meta { display: inline-flex; align-items: center; gap: 9px; color: var(--text-faint); }
.idx { font-family: var(--font-mono); font-size: 11px; direction: ltr; }
.external { color: var(--primary); font-size: 22px; line-height: 1; }
.name { font-family: var(--font-display); font-size: 22px; font-weight: 600; letter-spacing: -0.03em; line-height: 1.3; overflow-wrap: anywhere; }
.author { margin-top: 5px; color: var(--text-faint); font-size: 12px; }
.desc { margin-top: 14px; color: var(--text-dim); font-size: 13px; line-height: 1.75; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.tech { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 16px; }
.chip { padding: 4px 9px; border-radius: 999px; background: var(--surface-high); color: var(--text-dim); font-family: var(--font-mono); font-size: 10px; line-height: 1.5; }
.foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; width: 100%; margin-top: auto; padding-top: 22px; }
.cat { color: var(--text-faint); font-size: 11px; font-weight: 500; }
.visit { color: var(--primary); font-size: 13px; font-weight: 600; }
:dir(rtl) .name { letter-spacing: 0; }
:dir(rtl) .external { transform: scaleX(-1); }
@media (max-width: 480px) { .cell { padding: 21px; min-height: 320px; border-radius: 24px; } }
</style>
