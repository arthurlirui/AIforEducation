<script setup>
/** AboutView — 仓库统计 + 本站技术栈 + 共享名画 + 快速开始。 */
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'

const { t } = useI18n()
const content = useContentStore()

const commands = [
  { cmd: 'cd Portal/backend && uvicorn app.main:app --port 8760', note: 'Backend (API + media + SPA hosting)' },
  { cmd: 'cd Portal/frontend && npm install && npm run dev', note: 'Frontend Vite dev (5175)' },
  { cmd: 'cd Portal/frontend && npm run build', note: 'Build → single-process 8760 serves everything' },
]
const stack = ['FastAPI', 'Vue 3', 'Vue Router / Pinia / vue-i18n', 'Three.js', 'Vite', 'pytest']
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="no">§</span><span class="rule"></span><span class="label">About</span></div>
    <h1 class="page-title">{{ t('about.title') }}</h1>
    <p class="page-sub">{{ t('about.sub') }}</p>

    <div class="stats" v-reveal>
      <div class="stat"><span class="num">{{ content.projects.length || 9 }}</span><span class="lbl">{{ t('about.stats.projects') }}</span></div>
      <div class="stat"><span class="num">{{ content.papers.length || 5 }}</span><span class="lbl">{{ t('about.stats.papers') }}</span></div>
      <div class="stat"><span class="num">18</span><span class="lbl">{{ t('about.stats.paintings') }}</span></div>
    </div>

    <section class="sec" v-reveal>
      <p class="sec-label">{{ t('about.stack') }}</p>
      <div><span v-for="s in stack" :key="s" class="keyword-chip">{{ s }}</span></div>
    </section>

    <section class="sec" v-if="content.mediaByProject('shared').length" v-reveal>
      <p class="sec-label">{{ t('about.shared') }}</p>
      <div class="strip">
        <img v-for="m in content.mediaByProject('shared')" :key="m.id" :src="m.url" loading="lazy" :alt="m.id" />
      </div>
    </section>

    <section class="sec" v-reveal>
      <p class="sec-label">{{ t('about.quickstart') }}</p>
      <div v-for="c in commands" :key="c.cmd" class="cmd-row">
        <code class="cmd">{{ c.cmd }}</code>
        <span class="note">{{ c.note }}</span>
      </div>
    </section>
    <div class="pad-bottom"></div>
  </div>
</template>

<style scoped>
.stats { display: flex; gap: 46px; margin-bottom: 48px; flex-wrap: wrap; }
.stat { display: flex; flex-direction: column; gap: 2px; }
.num {
  font-family: var(--font-display);
  font-size: 46px;
  color: var(--gold);
  line-height: 1.1;
}
.lbl { font-size: 13px; color: var(--text-dim); letter-spacing: 0.06em; }
.sec { margin-bottom: 44px; }
.sec-label { font-size: 13px; color: var(--text-dim); margin: 0 0 12px; letter-spacing: 0.08em; }
.strip { display: flex; gap: 10px; overflow-x: auto; padding-bottom: 6px; }
.strip img {
  height: 150px;
  border-radius: 8px;
  border: 1px solid var(--line);
  flex-shrink: 0;
}
.cmd-row {
  display: flex; align-items: baseline; gap: 16px;
  border: 1px solid var(--line-soft);
  border-radius: 8px;
  padding: 10px 16px;
  margin-bottom: 8px;
  background: var(--bg-soft);
  flex-wrap: wrap;
}
.cmd { font-family: var(--font-mono); font-size: 13px; color: var(--gold); }
.note { font-size: 12px; color: var(--text-faint); }
.pad-bottom { height: 40px; }
</style>
