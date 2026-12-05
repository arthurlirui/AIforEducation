<script setup>
/** PaperSection — 论文与手稿: 卡片 + PDF 链接 (后端白名单直供)。 */
import { i18n, t } from '../i18n.js'

const props = defineProps({
  papers: { type: Array, default: () => [] },
})
</script>

<template>
  <section id="papers" class="section container">
    <div class="section-eyebrow">
      <span class="no">§2</span><span class="rule"></span><span class="label">{{ t('papers.eyebrow') }}</span>
    </div>
    <h2 class="section-title">{{ t('papers.title') }}</h2>
    <p class="section-sub">{{ t('papers.sub') }}</p>

    <div class="list">
      <div v-for="p in papers" :key="p.id" class="paper">
        <div class="body">
          <h4 class="title">{{ p.title }}</h4>
          <div class="meta">
            <span class="venue">{{ p.venue }}</span>
            <span class="dot">·</span>
            <span class="status">{{ i18n.lang === 'zh' ? p.status_zh : p.status_en }}</span>
          </div>
        </div>
        <a
          v-if="p.pdf_available"
          class="pdf"
          :href="`/pdf/${p.pdf_path}`"
          target="_blank"
          rel="noopener"
        >{{ t('papers.view') }} ↗</a>
        <span v-else class="pdf none">{{ t('papers.no-pdf') }}</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.section { padding: var(--section-pad) 0 0; }
.list { display: flex; flex-direction: column; gap: 10px; }
.paper {
  display: flex; align-items: center; gap: 20px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--card);
  padding: 18px 22px;
  transition: border-color 0.25s, background 0.25s;
}
.paper:hover { border-color: var(--gold); background: var(--card-hover); }
.body { flex: 1; min-width: 0; }
.title {
  margin: 0 0 6px;
  font-size: 15.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}
.meta { font-size: 12.5px; color: var(--text-dim); display: flex; gap: 8px; }
.venue { color: var(--gold); }
.dot { color: var(--text-faint); }
.pdf {
  flex-shrink: 0;
  font-size: 13px;
  white-space: nowrap;
}
.pdf.none { color: var(--text-faint); cursor: default; }
</style>
