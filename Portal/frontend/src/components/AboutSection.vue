<script setup>
/** AboutSection — 仓库统计 + 快速开始命令 + 共享名画素材条。 */
import { i18n, t } from '../i18n.js'

const props = defineProps({
  projectCount: { type: Number, default: 9 },
  paperCount: { type: Number, default: 5 },
  sharedMedia: { type: Array, default: () => [] },
})

const commands = [
  { cmd: 'cd Portal/backend && uvicorn app.main:app --port 8760', note: '后端 (API + 媒体直供)' },
  { cmd: 'cd Portal/frontend && npm install && npm run dev', note: '前端 Vite dev (5175)' },
  { cmd: 'cd Portal/frontend && npm run build', note: '构建后单进程 8760 直接托管' },
]
</script>

<template>
  <section id="about" class="section container">
    <div class="section-eyebrow">
      <span class="no">§3</span><span class="rule"></span><span class="label">{{ t('about.eyebrow') }}</span>
    </div>
    <h2 class="section-title">{{ t('about.title') }}</h2>
    <p class="section-sub">{{ t('about.sub') }}</p>

    <div class="stats">
      <div class="stat"><span class="num">{{ projectCount }}</span><span class="lbl">{{ t('about.stats.projects') }}</span></div>
      <div class="stat"><span class="num">{{ paperCount }}</span><span class="lbl">{{ t('about.stats.papers') }}</span></div>
      <div class="stat"><span class="num">18</span><span class="lbl">{{ t('about.stats.paintings') }}</span></div>
    </div>

    <div v-if="sharedMedia.length" class="shared">
      <p class="shared-title">{{ t('about.shared') }}</p>
      <div class="strip">
        <img v-for="m in sharedMedia" :key="m.id" :src="m.url" loading="lazy" :alt="m.id" />
      </div>
    </div>

    <div class="quickstart">
      <p class="qs-title">{{ t('about.quickstart') }}</p>
      <div v-for="c in commands" :key="c.cmd" class="cmd-row">
        <code class="cmd">{{ c.cmd }}</code>
        <span class="note">{{ c.note }}</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.section { padding: var(--section-pad) 0 60px; }
.stats { display: flex; gap: 46px; margin-bottom: 44px; flex-wrap: wrap; }
.stat { display: flex; flex-direction: column; gap: 2px; }
.num {
  font-family: var(--font-display);
  font-size: 46px;
  color: var(--gold);
  line-height: 1.1;
}
.lbl { font-size: 13px; color: var(--text-dim); letter-spacing: 0.06em; }
.shared { margin-bottom: 44px; }
.shared-title { font-size: 13px; color: var(--text-dim); margin: 0 0 10px; letter-spacing: 0.08em; }
.strip { display: flex; gap: 10px; overflow-x: auto; padding-bottom: 6px; }
.strip img {
  height: 150px;
  border-radius: 8px;
  border: 1px solid var(--line);
  flex-shrink: 0;
}
.quickstart .qs-title { font-size: 13px; color: var(--text-dim); margin: 0 0 10px; letter-spacing: 0.08em; }
.cmd-row {
  display: flex; align-items: baseline; gap: 16px;
  border: 1px solid var(--line-soft);
  border-radius: 8px;
  padding: 10px 16px;
  margin-bottom: 8px;
  background: var(--bg-soft);
  flex-wrap: wrap;
}
.cmd {
  font-family: var(--font-mono);
  font-size: 13px;
  color: #b8d8e8;
}
.note { font-size: 12px; color: var(--text-faint); }
</style>
