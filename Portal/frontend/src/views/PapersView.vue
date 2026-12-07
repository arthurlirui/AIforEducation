<script setup>
/** PapersView — 论文与手稿。 */
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'

const { t, locale } = useI18n()
const content = useContentStore()
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="no">§</span><span class="rule"></span><span class="label">Literature</span></div>
    <h1 class="page-title">{{ t('papers.title') }}</h1>
    <p class="page-sub">{{ t('papers.sub') }}</p>

    <div class="error-box" v-if="content.error">{{ t('load.error') }}</div>
    <div v-else class="list" v-reveal>
      <div v-for="p in content.papers" :key="p.id" class="paper">
        <div class="body">
          <span class="title">{{ p.title }}</span>
          <div class="meta">
            <span class="venue">{{ p.venue }}</span>
            <span class="dot">·</span>
            <span class="status">{{ locale === 'zh' ? p.status_zh : p.status_en }}</span>
          </div>
        </div>
        <a
          v-if="p.pdf_available"
          class="pdf"
          :href="`/pdf/${p.pdf_path}`"
          target="_blank"
          rel="noopener"
        >{{ t('papers.view') }} ↗</a>
        <span v-else class="pdf none">{{ t('papers.noPdf') }}</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.list { display: flex; flex-direction: column; gap: 10px; padding-bottom: 60px; }
.paper {
  display: flex; align-items: center; gap: 20px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--card);
  padding: 18px 22px;
  transition: border-color 0.25s, background 0.25s;
}
.paper:hover { border-color: var(--gold); background: var(--card-hover); }
.body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.title { font-size: 15.5px; font-weight: 600; letter-spacing: 0.01em; }
.meta { font-size: 12.5px; color: var(--text-dim); display: flex; gap: 8px; }
.venue { color: var(--gold); }
.dot { color: var(--text-faint); }
.pdf { flex-shrink: 0; font-size: 13px; white-space: nowrap; }
.pdf.none { color: var(--text-faint); cursor: default; }
.error-box {
  border: 1px solid #6b3040;
  background: rgba(108, 48, 64, 0.12);
  border-radius: 10px;
  padding: 26px;
  color: var(--text-dim);
  font-size: 14px;
}
@media (max-width: 640px) {
  .paper { flex-direction: column; align-items: flex-start; gap: 10px; }
}
</style>
