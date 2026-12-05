<script setup>
/** HeroSection — 全屏首屏: HeroScene 粒子流场 + 双语大标题。 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { HeroScene } from '../three/HeroScene.js'
import { useVisible } from '../composables/useVisible.js'
import { i18n, t } from '../i18n.js'

const rootEl = ref(null)
const visible = useVisible(rootEl, { threshold: 0.05 })
let scene = null

onMounted(() => { if (visible.value) { scene = new HeroScene(rootEl.value); scene.start() } })
onBeforeUnmount(() => { scene?.dispose(); scene = null })
watch(visible, (v) => {
  if (v) { if (!scene) scene = new HeroScene(rootEl.value); scene.start() }
  else scene?.stop()
})
</script>

<template>
  <header ref="rootEl" class="hero" id="top">
    <div class="scene"></div>
    <div class="overlay container">
      <p class="eyebrow">{{ t('hero.eyebrow') }}</p>
      <h1 class="title">
        <span class="l1">{{ t('hero.title1') }}</span>
        <span class="l2">{{ t('hero.title2') }}</span>
      </h1>
      <p class="sub">{{ t('hero.sub') }}</p>
      <a class="enter" href="#overview">{{ t('hero.scroll') }}<span class="arrow">↓</span></a>
    </div>
  </header>
</template>

<style scoped>
.hero {
  position: relative;
  height: 100svh;
  min-height: 560px;
  overflow: hidden;
}
.scene { position: absolute; inset: 0; }
.scene :deep(canvas) { display: block; }
.overlay {
  position: relative;
  z-index: 2;
  height: 100%;
  display: flex; flex-direction: column; justify-content: center;
  pointer-events: none;
}
.overlay > * { pointer-events: auto; }
.eyebrow {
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
  color: var(--text-dim);
  font-weight: 400;
  letter-spacing: 0.1em;
  margin-top: 12px;
}
.sub {
  max-width: 560px;
  color: var(--text-dim);
  font-size: 15.5px;
  margin: 0 0 40px;
}
.enter {
  display: inline-flex; align-items: center; gap: 10px;
  color: var(--text-dim);
  font-size: 13px;
  letter-spacing: 0.14em;
  text-decoration: none;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 10px 22px;
  width: fit-content;
  transition: border-color 0.25s, color 0.25s;
}
.enter:hover { border-color: var(--gold); color: var(--gold); text-decoration: none; }
.arrow { animation: bob 1.8s ease-in-out infinite; }
@keyframes bob { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(4px); } }
</style>
