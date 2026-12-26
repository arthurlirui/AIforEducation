<script setup>
/** HomeView — a calm Material 3 entry into the collection and its live particle study. */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'
import { useVisible } from '../composables/useVisible.js'
import { HeroScene } from '../three/HeroScene.js'
import ProjectCard from '../components/ProjectCard.vue'
import VideoMotionLab from '../components/VideoMotionLab.vue'

const { t, locale } = useI18n()
const content = useContentStore()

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

  <main v-else class="home-shell">
    <section class="hero container" aria-labelledby="home-title">
      <div class="intro">
        <p class="eyebrow-line"><span class="signal" aria-hidden="true"></span>{{ t('hero.eyebrow') }}</p>
        <h1 id="home-title" class="title">
          <span class="l1">{{ t('hero.title1') }}</span>
          <span class="l2">{{ t('hero.title2') }}</span>
        </h1>
        <p class="sub">{{ t('hero.sub') }}</p>
        <div class="ctas">
          <router-link class="button-primary" to="/projects">
            {{ t('hero.cta') }}
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6" /></svg>
          </router-link>
          <router-link class="button-tonal" to="/papers">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h9l3 3v13H6zM9 12h6M9 16h6M14 4v4h4" /></svg>
            {{ t('hero.ctaPapers') }}
          </router-link>
        </div>
      </div>

      <div ref="heroEl" class="hero-art">
        <div class="scene" aria-hidden="true"></div>
        <div class="art-top"><span class="live-dot"></span>{{ t('demo.hint') }}</div>
        <div class="art-caption" aria-hidden="true">
          <span class="caption-title">{{ t('hero.artTitle') }}</span>
          <span class="caption-meta">{{ t('hero.artMeta') }}</span>
        </div>
      </div>
    </section>

    <div class="body container">
      <VideoMotionLab />

      <section class="sec" v-reveal>
        <div class="eyebrow"><span class="no">02</span><span class="label">{{ t('home.index') }}</span></div>
        <p class="index-sub">{{ t('home.indexSub') }}</p>
        <div class="gallery-grid">
          <ProjectCard v-for="(p, i) in content.projects" :key="p.id" :project="p" :index="i" />
        </div>
        <router-link class="button-tonal view-all" to="/projects">{{ t('home.viewAll') }}</router-link>
      </section>

      <section class="sec" v-reveal>
        <div class="eyebrow"><span class="no">03</span><span class="label">{{ t('home.papersTeaser') }}</span></div>
        <div class="paper-list">
          <router-link v-for="p in content.papers.slice(0, 3)" :key="p.id" class="paper" to="/papers">
            <span class="p-title">{{ p.title }}</span>
            <span class="p-venue">{{ p.venue }}<span class="arrow" aria-hidden="true">↗</span></span>
          </router-link>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.home-shell { padding-top: 106px; }
.hero {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1.02fr) minmax(0, 0.98fr);
  align-items: center;
  gap: 40px;
  min-height: 540px;
  padding: 48px;
  border-radius: var(--radius-xl);
  background: var(--surface-low);
  overflow: hidden;
}
.hero::before {
  content: '';
  position: absolute;
  width: 460px; height: 460px;
  left: -190px; top: -210px;
  border-radius: 50%;
  background: var(--primary-soft);
  pointer-events: none;
}
.intro { position: relative; z-index: 1; }
.eyebrow-line {
  display: inline-flex; align-items: center; gap: 8px;
  max-width: 100%; margin: 0 0 26px; padding: 7px 13px;
  border-radius: 999px; background: var(--primary-soft);
  color: var(--primary); font-size: 11px; font-weight: 600;
  letter-spacing: 0.075em; line-height: 1.5;
}
.signal { flex-shrink: 0; width: 7px; height: 7px; border-radius: 50%; background: var(--primary); }
.title { margin: 0 0 23px; font-family: var(--font-display); }
.title .l1 {
  display: block;
  color: var(--text);
  font-size: clamp(38px, 5vw, 68px);
  font-weight: 700;
  letter-spacing: -0.055em;
  line-height: 1.06;
}
.title .l2 { display: block; margin-top: 17px; color: var(--primary); font-size: clamp(19px, 2.2vw, 27px); font-weight: 500; letter-spacing: -0.035em; line-height: 1.3; }
.sub { max-width: 46ch; margin: 0 0 32px; color: var(--text-dim); font-size: 15px; line-height: 1.85; }
.ctas { display: flex; flex-wrap: wrap; gap: 12px; }
.ctas svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 1.65; stroke-linecap: round; stroke-linejoin: round; }
.hero-art {
  position: relative;
  min-width: 0;
  height: 450px;
  border-radius: 26px;
  background: #111318;
  overflow: hidden;
  isolation: isolate;
}
.hero-art::after { content: ''; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(17, 19, 24, 0.08) 20%, rgba(17, 19, 24, 0.75) 100%); pointer-events: none; }
.scene { position: absolute; inset: 0; }
.scene :deep(canvas) { display: block; }
.art-top {
  position: absolute; top: 18px; left: 18px; z-index: 2;
  display: inline-flex; align-items: center; gap: 7px;
  padding: 7px 11px; border-radius: 999px;
  background: rgba(30, 32, 37, 0.8); color: #dde1ff;
  -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px);
  font-size: 11px;
}
.live-dot { width: 6px; height: 6px; border-radius: 50%; background: #4fd8ec; box-shadow: 0 0 0 4px rgba(79, 216, 236, 0.12); }
.art-caption { position: absolute; left: 24px; bottom: 23px; z-index: 2; display: flex; flex-direction: column; gap: 5px; color: #e2e2e9; }
.caption-title { font-size: 17px; font-weight: 500; letter-spacing: -0.015em; }
.caption-meta { color: #a8b8ec; font-family: var(--font-mono); font-size: 9px; letter-spacing: 0.13em; }
.body { padding: 72px 0 36px; }
.sec { margin-bottom: 72px; }
.index-sub { max-width: 60ch; margin: 0 0 28px; color: var(--text-dim); }
.view-all { margin-top: 26px; }
.p-title { min-width: 0; color: var(--text); font-size: 15px; font-weight: 600; }
.p-venue { display: inline-flex; align-items: center; gap: 13px; margin-left: auto; color: var(--primary); font-size: 12px; white-space: nowrap; }
.arrow { font-size: 18px; }

@media (max-width: 1060px) {
  .hero { padding: 34px; gap: 28px; }
  .hero-art { height: 420px; }
}
@media (max-width: 900px) {
  .hero { grid-template-columns: 1fr; padding: 34px; }
  .intro { padding: 14px 4px 10px; }
  .sub { max-width: 60ch; }
  .hero-art { height: min(440px, 60svh); min-height: 300px; }
}
@media (max-width: 768px) {
  .home-shell { padding-top: 92px; }
  .hero { gap: 24px; padding: 26px; border-radius: 26px; }
  .body { padding-top: 54px; }
  .sec { margin-bottom: 54px; }
}
@media (max-width: 640px) {
  .hero { padding: 22px; }
  .intro { padding-top: 8px; }
  .eyebrow-line { margin-bottom: 22px; font-size: 10px; }
  .title .l1 { font-size: clamp(34px, 10vw, 46px); }
  .title .l2 { font-size: 19px; }
  .sub { font-size: 14px; }
  .hero-art { height: 340px; min-height: 0; border-radius: 20px; }
  .art-caption { left: 19px; bottom: 20px; }
  .caption-title { font-size: 15px; }
  .ctas { align-items: stretch; }
  .ctas > a { flex: 1 1 auto; padding-left: 15px; padding-right: 15px; }
  .paper { flex-direction: column; align-items: flex-start; gap: 8px; }
  .p-venue { margin-left: 0; }
}
</style>
