<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useUiStore } from '../stores/ui.js'
import { setLocale } from '../i18n.js'
import { supportedLocales } from '../locale.js'
import { artilusText } from '../artilus/text.js'

const { t, locale } = useI18n()
const ui = useUiStore()
const route = useRoute()
const menuOpen = ref(false)
const text = computed(() => artilusText[locale.value] || artilusText.en)
const links = computed(() => [
  { key: 'home', to: '/' }, { key: 'gallery', to: '/experience/gallery' },
  { key: 'scan', to: '/experience/scan' },
  { key: 'reimagine', to: '/experience/reimagine' },
  { key: 'studio', to: '/experience/studio' },
  { key: 'market', to: '/experience/market' }, { key: 'papers', to: '/papers' },
])
watch(() => route.path, () => { menuOpen.value = false })
function onLanguageChange(event) { setLocale(event.target.value) }
</script>

<template>
  <nav class="nav" :aria-label="t('nav.main')" @keydown.esc="menuOpen = false">
    <div class="inner container">
      <router-link class="brand" to="/" aria-label="Artilus home">
        <img class="brand-mark" src="/artilus/artilus-mark.png" width="38" height="38" alt="" />
        <span class="brand-copy"><strong>Artilus</strong><small>AI for Art and Education</small></span>
      </router-link>
      <div id="portal-navigation" class="links" :class="{ open: menuOpen }">
        <router-link v-for="link in links" :key="link.to" :to="link.to" class="nav-link"
          active-class="active" :exact-active-class="link.to === '/' ? 'active' : ''">{{ text[link.key] }}</router-link>
      </div>
      <div class="tools">
        <button type="button" class="icon-btn" @click="ui.toggleTheme()"
          :title="ui.theme === 'dark' ? t('theme.toLight') : t('theme.toDark')"
          :aria-label="ui.theme === 'dark' ? t('theme.toLight') : t('theme.toDark')">
          <svg v-if="ui.theme === 'dark'" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.75" /><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 15.1A8.6 8.6 0 0 1 8.9 3.8a8.6 8.6 0 1 0 11.3 11.3Z" /></svg>
        </button>
        <label class="lang-field" :title="t('nav.language')">
          <svg class="lang-globe" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" /></svg>
          <span class="lang-caption" aria-hidden="true">{{ t('nav.language') }}</span>
          <select class="lang-select" :value="locale" :aria-label="t('nav.language')" @change="onLanguageChange">
            <option v-for="language in supportedLocales" :key="language.code" :value="language.code">{{ language.label }}</option>
          </select>
        </label>
        <button type="button" class="icon-btn burger" @click="menuOpen = !menuOpen"
          :aria-label="t('nav.menu')" :aria-expanded="menuOpen" aria-controls="portal-navigation">
          <svg v-if="!menuOpen" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M5 12h14M5 17h14" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M6 18 18 6" /></svg>
        </button>
      </div>
    </div>
  </nav>
</template>

<style scoped>
.nav { position: fixed; inset: 18px 0 auto; z-index: 100; }
.inner { position: relative; display: flex; align-items: center; gap: 18px; height: 70px; padding: 0 12px 0 24px; border: 1px solid var(--line-soft); border-radius: 19px; background: var(--nav-bg); -webkit-backdrop-filter: blur(22px); backdrop-filter: blur(22px); box-shadow: var(--shadow); }
.brand { display: inline-flex; align-items: center; gap: 9px; flex-shrink: 0; }
.brand-mark { display: block; width: 34px; height: 34px; object-fit: contain; }
.brand-copy { display: flex; flex-direction: column; gap: 2px; }
.brand-copy strong { color: var(--text); font-family: var(--font-display); font-size: 19px; font-weight: 650; letter-spacing: -.035em; line-height: 1; }
.brand-copy small { color: var(--text-faint); font-size: 9px; font-weight: 500; letter-spacing: .01em; line-height: 1.15; white-space: nowrap; }
.brand:hover { text-decoration: none; }
.links { display: flex; align-items: center; gap: 3px; margin-left: auto; }
.nav-link { padding: 9px 13px; border-radius: 10px; color: var(--text-dim); font-size: 13px; font-weight: 500; white-space: nowrap; }
.nav-link:hover, .nav-link.active { color: var(--primary); background: var(--primary-soft); text-decoration: none; }
.tools { display: flex; gap: 6px; align-items: center; margin-left: 3px; }
.icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 38px; height: 38px; padding: 0; border: 0; border-radius: 10px; background: transparent; color: var(--text-dim); font-size: 12px; font-weight: 600; cursor: pointer; }
.icon-btn svg { width: 19px; height: 19px; fill: none; stroke: currentColor; stroke-width: 1.65; stroke-linecap: round; stroke-linejoin: round; }
.icon-btn:hover, .lang-field:hover { color: var(--primary); background: var(--primary-soft); }
.lang-field { display: inline-flex; align-items: center; gap: 5px; height: 38px; padding: 0 4px 0 9px; border-radius: 10px; color: var(--text-dim); cursor: pointer; }
.lang-globe { width: 16px; height: 16px; flex: none; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; pointer-events: none; }
.lang-caption { font-size: 11px; font-weight: 550; white-space: nowrap; pointer-events: none; }
.lang-select { height: 32px; max-width: 96px; padding: 0 2px; border: 0; border-radius: 8px; background: transparent; color: inherit; font-family: inherit; font-size: 12px; font-weight: 600; cursor: pointer; }
.lang-select option { background: var(--surface-low); color: var(--text); }
.burger { display: none; }
@media (max-width: 1180px) { .inner { gap: 10px; padding-left: 15px; } .nav-link { padding-inline: 8px; font-size: 11px; } .brand-copy small { display: none; } .lang-caption { display: none; } .lang-field { padding-inline-start: 8px; } }
@media (max-width: 880px) {
  .inner { height: 60px; }
  .links { display: none; }
  .links.open { position: absolute; top: 67px; left: 0; right: 0; display: flex; flex-direction: column; padding: 10px; border: 1px solid var(--line-soft); border-radius: 18px; background: var(--nav-bg); -webkit-backdrop-filter: blur(22px); backdrop-filter: blur(22px); }
  .nav-link { min-height: 44px; display: flex; align-items: center; padding: 10px 16px; font-size: 14px; }
  .tools { margin-left: auto; }
  .burger { display: inline-flex; }
}
@media (max-width: 480px) { .inner { width: calc(100% - 28px); padding-left: 13px; } .brand-mark { width: 31px; height: 31px; } .lang-select { max-width: 78px; font-size: 11px; } }
</style>
