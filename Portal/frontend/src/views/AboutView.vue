<script setup>
/** AboutView — repository facts, technology and quick start on connected surfaces. */
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'

const { t } = useI18n()
const content = useContentStore()

const commands = [
  { cmd: 'cd Portal/backend && uvicorn app.main:app --port 8760', note: 'about.quickstart.backend' },
  { cmd: 'cd Portal/frontend && npm install && npm run dev', note: 'about.quickstart.frontend' },
  { cmd: 'cd Portal/frontend && npm run build', note: 'about.quickstart.build' },
]
const stack = ['FastAPI', 'Vue 3', 'Vue Router / Pinia / vue-i18n', 'Three.js', 'Vite', 'pytest']
</script>

<template>
  <div class="page container about">
    <div class="eyebrow"><span class="label">{{ t('about.kicker') }}</span></div>
    <h1 class="page-title">{{ t('about.title') }}</h1>
    <p class="page-sub">{{ t('about.sub') }}</p>

    <div class="stats" v-reveal>
      <div class="stat"><span class="num">{{ content.projects.length || 9 }}</span><span class="lbl">{{ t('about.stats.projects') }}</span></div>
      <div class="stat"><span class="num">{{ content.papers.length || 5 }}</span><span class="lbl">{{ t('about.stats.papers') }}</span></div>
      <div class="stat"><span class="num">18</span><span class="lbl">{{ t('about.stats.paintings') }}</span></div>
    </div>

    <section class="sec panel" v-reveal>
      <p class="sec-label">{{ t('about.stack') }}</p>
      <div><span v-for="s in stack" :key="s" class="keyword-chip">{{ s }}</span></div>
    </section>

    <section class="sec panel" v-if="content.mediaByProject('shared').length" v-reveal>
      <p class="sec-label">{{ t('about.shared') }}</p>
      <div class="strip"><img v-for="m in content.mediaByProject('shared')" :key="m.id" :src="m.url" loading="lazy" :alt="t('about.sharedImageAlt', { id: m.id })" /></div>
    </section>

    <section class="sec" v-reveal>
      <p class="sec-label">{{ t('about.quickstart') }}</p>
      <div class="commands">
        <div v-for="c in commands" :key="c.cmd" class="cmd-row"><code class="cmd">{{ c.cmd }}</code><span class="note">{{ t(c.note) }}</span></div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.about { padding-bottom: 72px; }
.stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; margin-bottom: 24px; }
.stat { display: flex; flex-direction: column; gap: 7px; padding: 24px; border-radius: 24px; background: var(--surface-low); }
.num { color: var(--primary); font-family: var(--font-display); font-size: 42px; font-weight: 650; letter-spacing: -0.045em; line-height: 1.1; }
.lbl { color: var(--text-dim); font-size: 12px; line-height: 1.6; }
.sec { margin-bottom: 24px; }
.panel { padding: 26px; border-radius: var(--radius-lg); background: var(--surface-low); }
.sec-label { margin: 0 0 17px; color: var(--text-dim); font-size: 13px; font-weight: 500; }
.strip { display: flex; gap: 12px; overflow-x: auto; padding-bottom: 8px; scrollbar-color: var(--surface-highest) transparent; }
.strip img { height: 160px; border-radius: 16px; flex-shrink: 0; }
.commands { display: flex; flex-direction: column; gap: 2px; }
.cmd-row { display: flex; align-items: center; flex-wrap: wrap; gap: 10px 16px; padding: 18px 20px; border-radius: 12px; background: var(--surface-low); }
.cmd-row:first-child { border-start-start-radius: var(--radius-lg); border-start-end-radius: var(--radius-lg); border-end-start-radius: 12px; border-end-end-radius: 12px; }
.cmd-row:last-child { border-start-start-radius: 12px; border-start-end-radius: 12px; border-end-start-radius: var(--radius-lg); border-end-end-radius: var(--radius-lg); }
.cmd { color: var(--primary); font-family: var(--font-mono); font-size: 12px; line-height: 1.75; overflow-wrap: anywhere; direction: ltr; text-align: start; }
.note { margin-inline-start: auto; color: var(--text-faint); font-size: 11px; line-height: 1.6; }
@media (max-width: 640px) {
  .stats { grid-template-columns: 1fr; gap: 12px; }
  .stat { flex-direction: row; align-items: baseline; justify-content: space-between; gap: 18px; padding: 20px 23px; }
  .num { font-size: 36px; }
  .panel { padding: 23px; border-radius: 24px; }
  .note { margin-inline-start: 0; flex-basis: 100%; }
}
</style>
