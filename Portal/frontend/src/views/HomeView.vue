<script setup>
/** HomeView — 首页: 夜空展厅 Hero + 精选展品 + 展品目录 + 论文速览。 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'
import { useVisible } from '../composables/useVisible.js'
import { HeroScene } from '../three/HeroScene.js'
import ProjectCard from '../components/ProjectCard.vue'

const { t, locale } = useI18n()
const content = useContentStore()

// Hero 场景 (夜空展厅, 两主题恒暗)
const heroEl = ref(null)
const visible = useVisible(heroEl, { threshold: 0.05 })
let scene = null
onMounted(() => { if (visible.value) { scene = new HeroScene(heroEl.value); scene.start() } })
onBeforeUnmount(() => { scene?.dispose(); scene = null })
watch(visible, (v) => {
  if (v) { if (!scene) scene = new HeroScene(heroEl.value); scene.start() }
  else scene?.stop()
})
</script>

<template>
  <div class="error-box container" v-if="content.error">{{ t('load.error') }}<br /><code>{{ content.error }}</code></div>

  <main v-else>
    <!-- 夜空展厅 Hero -->
    <header ref="heroEl" class="hero">
      <div class="scene"></div>
      <div class="overlay container">
        <p class="eyebrow-line">{{ t('hero.eyebrow') }}</p>
        <h1 class="title">
          <span class="l1">{{ t('hero.title1') }}</span>
          <span class="l2">{{ t('hero.title2') }}</span>
        </h1>
        <p class="sub">{{ t('hero.sub') }}</p>
        <div class="ctas">
          <router-link class="enter" to="/projects">{{ t('hero.cta') }} →</router-link>
        </div>
      </div>
    </header>

    <div class="body container">
      <!-- 精选展品 -->
      <section v-if="content.featured.length" class="sec" v-reveal>
        <div class="eyebrow"><span class="no">§1</span><span class="rule"></span><span class="label">{{ t('home.featured') }}</span></div>
        <div class="featured-grid">
          <ProjectCard
            v-for="p in content.featured"
            :key="p.id"
            :project="p"
            :index="content.projects.indexOf(p)"
            big
          />
        </div>
      </section>

      <!-- 展品目录 -->
      <section class="sec" v-reveal>
        <div class="eyebrow"><span class="no">§2</span><span class="rule"></span><span class="label">{{ t('home.index') }}</span></div>
        <p class="index-sub">{{ t('home.indexSub') }}</p>
        <div class="index-grid">
          <ProjectCard
            v-for="(p, i) in content.projects"
            :key="p.id"
            :project="p"
            :index="i"
          />
        </div>
        <router-link class="view-all" to="/projects">{{ t('home.viewAll') }}</router-link>
      </section>

      <!-- 论文速览 -->
      <section class="sec" v-reveal>
        <div class="eyebrow"><span class="no">§3</span><span class="rule"></span><span class="label">{{ t('home.papersTeaser') }}</span></div>
        <div class="papers">
          <router-link v-for="p in content.papers.slice(0, 3)" :key="p.id" class="paper" to="/papers">
            <span class="p-title">{{ p.title }}</span>
            <span class="p-venue">{{ p.venue }}</span>
          </router-link>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.error-box {
  margin: 96px auto 40px;
  border: 1px solid #6b3040;
  background: rgba(108, 48, 64, 0.12);
  border-radius: 10px;
  padding: 26px;
  color: var(--text-dim);
  font-size: 14px;
}
.hero {
  position: relative;
  height: 92svh;
  min-height: 540px;
  overflow: hidden;
  background: var(--hero-bg);
}
.scene { position: absolute; inset: 0; }
.scene :deep(canvas) { display: block; }
.overlay {
  position: relative;
  z-index: 2;
  height: 100%;
  display: flex; flex-direction: column; justify-content: center;
  pointer-events: none;
  color: #ece9e2;
}
.overlay > * { pointer-events: auto; }
.eyebrow-line {
  font-size: 12px;
  letter-spacing: 0.42em;
  color: var(--gold);
  margin: 0 0 18px;
  text-transform: uppercase;
}
.title {
  font-family: var(--font-display);
  font-weight: 600;
  line-height: 1.18;
  margin: 0 0 22px;
  display: flex; flex-direction: column;
  text-shadow: 0 2px 30px rgba(10, 10, 15, 0.8);
}
.title .l1 {
  font-size: clamp(44px, 7.5vw, 84px);
  letter-spacing: 0.04em;
  background: linear-gradient(105deg, #f2d27a 0%, #e8b04b 38%, #ece9e2 70%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.title .l2 {
  font-size: clamp(18px, 2.6vw, 28px);
  color: #a09da8;
  font-weight: 400;
  letter-spacing: 0.1em;
  margin-top: 12px;
}
.sub {
  max-width: 560px;
  color: #a09da8;
  font-size: 15.5px;
  margin: 0 0 36px;
}
.enter {
  display: inline-flex; align-items: center; gap: 10px;
  color: #ece9e2;
  font-size: 14px;
  letter-spacing: 0.12em;
  text-decoration: none;
  border: 1px solid #3a3a48;
  border-radius: 999px;
  padding: 11px 26px;
  width: fit-content;
  transition: border-color 0.25s, color 0.25s;
}
.enter:hover { border-color: var(--gold); color: var(--gold); text-decoration: none; }

.body { padding: 72px 0 40px; }
.sec { margin-bottom: 84px; }
.featured-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.featured-grid .cell.big { min-height: 190px; }
.index-sub { color: var(--text-dim); margin: 0 0 24px; max-width: 640px; }
.index-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.view-all {
  display: inline-block;
  margin-top: 22px;
  font-size: 14px;
  letter-spacing: 0.06em;
}
.papers { display: flex; flex-direction: column; gap: 10px; }
.paper {
  display: flex; align-items: baseline; gap: 16px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--card);
  padding: 16px 20px;
  text-decoration: none;
  transition: border-color 0.25s, background 0.25s;
}
.paper:hover { border-color: var(--gold); background: var(--card-hover); text-decoration: none; }
.p-title { color: var(--text); font-size: 15px; font-weight: 600; }
.p-venue { color: var(--gold); font-size: 12.5px; white-space: nowrap; margin-left: auto; }

@media (max-width: 900px) {
  .featured-grid, .index-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 640px) {
  .featured-grid, .index-grid { grid-template-columns: 1fr; }
  .paper { flex-direction: column; gap: 4px; }
  .p-venue { margin-left: 0; }
}
</style>
