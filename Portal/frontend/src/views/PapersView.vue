<script setup>
/** PapersView — papers in connected material rows with clear document actions. */
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'

const { t, locale } = useI18n()
const content = useContentStore()
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="label">Literature</span></div>
    <h1 class="page-title">{{ t('papers.title') }}</h1>
    <p class="page-sub">{{ t('papers.sub') }}</p>

    <div class="error-box" v-if="content.error">{{ t('load.error') }}</div>
    <div v-else class="paper-list" v-reveal>
      <div v-for="p in content.papers" :key="p.id" class="paper">
        <div class="body">
          <span class="title">{{ p.title }}</span>
          <div class="meta">
            <span class="venue">{{ p.venue }}</span>
            <span class="dot" aria-hidden="true">·</span>
            <span class="status">{{ locale === 'zh' ? p.status_zh : p.status_en }}</span>
          </div>
        </div>
        <a v-if="p.pdf_available" class="button-tonal pdf" :href="`/pdf/${p.pdf_path}`" target="_blank" rel="noopener">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h6M9 16h6M9 7h2" /></svg>
          {{ t('papers.view') }} <span class="arrow" aria-hidden="true">↗</span>
        </a>
        <span v-else class="pdf none">{{ t('papers.noPdf') }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.paper-list { padding-bottom: 60px; }
.body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
.title { color: var(--text); font-size: 17px; font-weight: 600; letter-spacing: -0.015em; line-height: 1.5; }
.meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; color: var(--text-dim); font-size: 12px; }
.venue { color: var(--primary); }
.dot { color: var(--text-faint); }
.pdf { flex-shrink: 0; min-height: 44px; padding: 8px 16px; border-radius: 13px; font-size: 12px; white-space: nowrap; }
.pdf svg { width: 19px; height: 19px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.arrow { font-size: 16px; }
.pdf.none { color: var(--text-faint); background: var(--surface-high); cursor: default; }
@media (max-width: 700px) {
  .paper { flex-direction: column; align-items: flex-start; gap: 16px; }
  .title { font-size: 16px; }
}
</style>
