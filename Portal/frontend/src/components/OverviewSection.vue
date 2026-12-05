<script setup>
/** OverviewSection — 九宫格展品目录, 点击滚入对应展厅。 */
import { i18n, t } from '../i18n.js'

const props = defineProps({
  projects: { type: Array, default: () => [] },
})

const enter = (id) => {
  document.getElementById(`proj-${id}`)?.scrollIntoView({ behavior: 'smooth' })
}
</script>

<template>
  <section id="overview" class="section container">
    <div class="section-eyebrow">
      <span class="no">§1</span><span class="rule"></span><span class="label">{{ t('overview.eyebrow') }}</span>
    </div>
    <h2 class="section-title">{{ t('overview.title') }}</h2>
    <p class="section-sub">{{ t('overview.sub') }}</p>

    <div class="grid">
      <button
        v-for="(p, i) in projects"
        :key="p.id"
        class="cell"
        :style="{ '--accent': p.accent }"
        @click="enter(p.id)"
      >
        <span class="idx">{{ String(i + 1).padStart(2, '0') }}</span>
        <span class="name">{{ i18n.lang === 'zh' ? p.name_zh : p.name_en }}</span>
        <span class="tagline">{{ i18n.lang === 'zh' ? p.tagline_zh : p.tagline_en }}</span>
        <span class="glow"></span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.section { padding: var(--section-pad) 0 0; }
.grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.cell {
  position: relative;
  display: flex; flex-direction: column; align-items: flex-start; gap: 6px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--card);
  color: var(--text);
  padding: 22px 22px 18px;
  cursor: pointer;
  text-align: left;
  overflow: hidden;
  transition: transform 0.25s, border-color 0.25s, background 0.25s;
}
.cell:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--accent) 55%, var(--line));
  background: var(--card-hover);
}
.glow {
  position: absolute; inset: 0;
  background: radial-gradient(240px 130px at 85% 0%, color-mix(in srgb, var(--accent) 16%, transparent), transparent 70%);
  opacity: 0;
  transition: opacity 0.3s;
  pointer-events: none;
}
.cell:hover .glow { opacity: 1; }
.idx {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--accent);
  letter-spacing: 0.14em;
}
.name {
  font-family: var(--font-display);
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.tagline {
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.55;
}
@media (max-width: 860px) { .grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 560px) { .grid { grid-template-columns: 1fr; } }
</style>
