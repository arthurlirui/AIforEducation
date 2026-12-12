<script setup>
/** ShowcaseView — 灵感展廊: 精选外部 AI × Three.js 实验, 按角色分类 + 外链卡片。 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { SHOWCASE, SHOWCASE_CATEGORIES } from '../data/showcase.js'

const { t, locale } = useI18n()
const filter = ref('all')

const filters = ['all', ...SHOWCASE_CATEGORIES.map((c) => c.id)]
const shown = computed(() =>
  filter.value === 'all' ? SHOWCASE : SHOWCASE.filter((d) => d.cat === filter.value),
)
// 类别主题色: 同类卡片共享一种光晕色 (ProjectCard 同款机制)
const accentOf = (cat) => SHOWCASE_CATEGORIES.find((c) => c.id === cat)?.accent || '#e8b04b'
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="no">§</span><span class="rule"></span><span class="label">Showcase</span></div>
    <h1 class="page-title">{{ t('showcase.title') }}</h1>
    <p class="page-sub">{{ t('showcase.sub') }}</p>

    <div class="filter-row">
      <button
        v-for="f in filters" :key="f"
        class="filter" :class="{ on: filter === f }"
        @click="filter = f"
      >{{ t(`showcase.${f}`) }}</button>
    </div>

    <div class="grid" v-reveal>
      <a
        v-for="(d, i) in shown" :key="d.id"
        class="cell"
        :style="{ '--accent': accentOf(d.cat) }"
        :href="d.url" target="_blank" rel="noopener noreferrer"
      >
        <span class="head">
          <span class="idx">{{ String(i + 1).padStart(2, '0') }}</span>
          <span class="year">{{ d.year }}</span>
        </span>
        <span class="name">{{ d.title }}</span>
        <span class="author">{{ d.author }}</span>
        <span class="desc">{{ locale === 'zh' ? d.desc_zh : d.desc_en }}</span>
        <span class="tech">
          <span v-for="tag in d.tech" :key="tag" class="chip">{{ tag }}</span>
        </span>
        <span class="foot">
          <span class="cat">{{ t(`showcase.${d.cat}`) }}</span>
          <span class="visit">{{ t('showcase.visit') }}</span>
        </span>
        <span class="glow"></span>
      </a>
    </div>
  </div>
</template>

<style scoped>
.filter-row { display: flex; gap: 8px; margin-bottom: 26px; flex-wrap: wrap; }
.filter {
  background: transparent;
  border: 1px solid var(--line);
  color: var(--text-dim);
  border-radius: 999px;
  padding: 6px 18px;
  font-size: 13px;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s;
}
.filter:hover { color: var(--gold); border-color: var(--gold); }
.filter.on { color: var(--gold); border-color: var(--gold); background: var(--gold-soft); }
.grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
  padding-bottom: 60px;
}
.cell {
  position: relative;
  display: flex; flex-direction: column; align-items: flex-start; gap: 7px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--card);
  color: var(--text);
  padding: 20px 22px 16px;
  cursor: pointer;
  text-align: left;
  overflow: hidden;
  text-decoration: none;
  transition: transform 0.25s, border-color 0.25s, background 0.25s, box-shadow 0.25s;
}
.cell:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--accent) 55%, var(--line));
  background: var(--card-hover);
  box-shadow: var(--shadow);
  text-decoration: none;
}
.glow {
  position: absolute; inset: 0;
  background: radial-gradient(240px 130px at 85% 0%, color-mix(in srgb, var(--accent) 16%, transparent), transparent 70%);
  opacity: 0;
  transition: opacity 0.3s;
  pointer-events: none;
}
.cell:hover .glow { opacity: 1; }
.head { display: flex; width: 100%; align-items: baseline; }
.idx {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--accent);
  letter-spacing: 0.14em;
}
.year { margin-left: auto; font-family: var(--font-mono); font-size: 11px; color: var(--text-faint); }
.name {
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.author { font-size: 12px; color: var(--text-faint); letter-spacing: 0.04em; }
.desc {
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 4;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.tech { display: flex; gap: 6px; flex-wrap: wrap; }
.chip {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--text-dim);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 2px 9px;
  white-space: nowrap;
}
.foot {
  margin-top: auto;
  padding-top: 12px;
  display: flex;
  width: 100%;
  align-items: baseline;
}
.cat {
  font-size: 11px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--accent);
}
.visit {
  margin-left: auto;
  font-size: 12.5px;
  color: var(--text-dim);
  transition: color 0.2s;
}
.cell:hover .visit { color: var(--gold); }
@media (max-width: 900px) { .grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 640px) { .grid { grid-template-columns: 1fr; } }
</style>
