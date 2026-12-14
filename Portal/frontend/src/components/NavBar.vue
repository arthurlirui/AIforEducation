<script setup>
/** NavBar — floating tonal navigation with theme, language and mobile controls. */
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useUiStore } from '../stores/ui.js'
import { toggleLang } from '../i18n.js'

const { t, locale } = useI18n()
const ui = useUiStore()
const route = useRoute()
const menuOpen = ref(false)

const links = [
  { key: 'nav.home', to: '/' },
  { key: 'nav.projects', to: '/projects' },
  { key: 'nav.papers', to: '/papers' },
  { key: 'nav.showcase', to: '/showcase' },
  { key: 'nav.about', to: '/about' },
]

watch(() => route.path, () => { menuOpen.value = false })
</script>

<template>
  <nav class="nav" :aria-label="t('nav.main')" @keydown.esc="menuOpen = false">
    <div class="inner container">
      <router-link class="brand" to="/" aria-label="AIforEducation">
        <span class="brand-mark" aria-hidden="true">AI<span>×</span>E</span>
        <span class="brand-name">AIfor<span>Education</span></span>
      </router-link>

      <div id="portal-navigation" class="links" :class="{ open: menuOpen }">
        <router-link
          v-for="l in links" :key="l.to" :to="l.to"
          class="nav-link" active-class="active" :exact-active-class="l.to === '/' ? 'active' : ''"
        >{{ t(l.key) }}</router-link>
      </div>

      <div class="tools">
        <button
          type="button" class="icon-btn" @click="ui.toggleTheme()"
          :title="ui.theme === 'dark' ? t('theme.toLight') : t('theme.toDark')"
          :aria-label="ui.theme === 'dark' ? t('theme.toLight') : t('theme.toDark')"
        >
          <svg v-if="ui.theme === 'dark'" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.75" /><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 15.1A8.6 8.6 0 0 1 8.9 3.8a8.6 8.6 0 1 0 11.3 11.3Z" /></svg>
        </button>
        <button
          type="button" class="lang" @click="toggleLang"
          :title="locale === 'zh' ? 'Switch to English' : '切换到中文'"
          :aria-label="locale === 'zh' ? 'Switch to English' : '切换到中文'"
        >{{ locale === 'zh' ? 'EN' : '中' }}</button>
        <button
          type="button" class="icon-btn burger" @click="menuOpen = !menuOpen"
          :aria-label="t('nav.menu')" :aria-expanded="menuOpen" aria-controls="portal-navigation"
        >
          <svg v-if="!menuOpen" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M5 12h14M5 17h14" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6" /></svg>
        </button>
      </div>
    </div>
  </nav>
</template>

<style scoped>
.nav { position: fixed; top: 14px; left: 0; right: 0; z-index: 100; }
.inner {
  position: relative;
  display: flex;
  align-items: center;
  gap: 18px;
  width: min(var(--content-width), calc(100% - 40px));
  height: 64px;
  padding: 0 12px 0 18px;
  border: 1px solid var(--line-soft);
  border-radius: 22px;
  background: var(--nav-bg);
  -webkit-backdrop-filter: blur(20px);
  backdrop-filter: blur(20px);
  box-shadow: var(--shadow);
}
.brand { display: inline-flex; align-items: center; gap: 11px; flex-shrink: 0; color: var(--text); }
.brand:hover { text-decoration: none; }
.brand-mark {
  display: inline-flex; align-items: center; justify-content: center;
  height: 36px; padding: 0 9px; border-radius: 12px;
  background: var(--primary); color: var(--on-primary);
  font-size: 12px; font-weight: 800; letter-spacing: -0.03em;
}
.brand-mark span { margin: 0 2px; opacity: 0.7; }
.brand-name { font-family: var(--font-display); font-size: 15px; font-weight: 700; letter-spacing: -0.025em; }
.brand-name > span { color: var(--primary); }
.links { display: flex; align-items: center; gap: 3px; margin-left: auto; }
.nav-link {
  padding: 8px 12px;
  border-radius: 11px;
  color: var(--text-dim);
  font-size: 13px; font-weight: 500; line-height: 1.4;
  transition: color var(--duration-short), background-color var(--duration-short);
}
.nav-link:hover { color: var(--primary); background: var(--primary-soft); text-decoration: none; }
.nav-link.active { color: var(--primary); background: var(--primary-soft); }
.tools { display: flex; align-items: center; gap: 6px; margin-left: 5px; }
.icon-btn, .lang {
  display: inline-flex; align-items: center; justify-content: center;
  width: 40px; height: 40px; padding: 0;
  border: 0; border-radius: 13px;
  background: transparent; color: var(--text-dim);
  font-size: 12px; font-weight: 600; cursor: pointer;
  transition: color var(--duration-short), background-color var(--duration-short);
}
.icon-btn svg { width: 19px; height: 19px; fill: none; stroke: currentColor; stroke-width: 1.65; stroke-linecap: round; stroke-linejoin: round; }
.icon-btn:hover, .lang:hover { color: var(--primary); background: var(--primary-soft); }
.burger { display: none; }

@media (max-width: 1080px) { .brand-name { display: none; } }
@media (max-width: 800px) {
  .inner { height: 58px; padding-left: 12px; }
  .links { display: none; }
  .links.open {
    position: absolute;
    top: 68px; left: 0; right: 0;
    display: flex; flex-direction: column; gap: 4px;
    padding: 10px;
    border: 1px solid var(--line-soft); border-radius: 22px;
    background: var(--nav-bg);
    -webkit-backdrop-filter: blur(20px); backdrop-filter: blur(20px);
    box-shadow: var(--shadow);
  }
  .nav-link { min-height: 44px; display: flex; align-items: center; padding: 9px 16px; font-size: 14px; }
  .burger { display: inline-flex; }
  .tools { margin-left: auto; }
  .icon-btn, .lang { width: 44px; height: 44px; }
}
@media (max-width: 480px) { .inner { width: calc(100% - 24px); } }
</style>
