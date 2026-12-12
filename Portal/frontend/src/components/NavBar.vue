<script setup>
/** NavBar — 固定顶栏: 路由链接 + 主题切换 + 语言切换 + 移动端汉堡。 */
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

// 路由变化收起移动端菜单
watch(() => route.path, () => { menuOpen.value = false })
</script>

<template>
  <nav class="nav">
    <div class="inner container">
      <router-link class="brand" to="/">AI<span class="x">×</span>E</router-link>

      <div class="links" :class="{ open: menuOpen }">
        <router-link
          v-for="l in links" :key="l.to" :to="l.to"
          class="nav-link" active-class="active" :exact-active-class="l.to === '/' ? 'active' : ''"
        >{{ t(l.key) }}</router-link>
      </div>

      <div class="tools">
        <button
          class="icon-btn"
          @click="ui.toggleTheme()"
          :title="ui.theme === 'dark' ? t('theme.toLight') : t('theme.toDark')"
        >
          <span v-if="ui.theme === 'dark'">☀</span>
          <span v-else>☾</span>
        </button>
        <button
          class="lang"
          @click="toggleLang"
          :title="locale === 'zh' ? 'Switch to English' : '切换到中文'"
        >{{ locale === 'zh' ? 'EN' : '中' }}</button>
        <button
          class="icon-btn burger"
          @click="menuOpen = !menuOpen"
          aria-label="menu"
        >
          <span v-if="!menuOpen">☰</span>
          <span v-else>✕</span>
        </button>
      </div>
    </div>
  </nav>
</template>

<style scoped>
.nav {
  position: fixed; top: 0; left: 0; right: 0; z-index: 100;
  background: var(--nav-bg);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--line-soft);
}
.inner {
  display: flex; align-items: center; gap: 28px;
  height: 56px;
}
.brand {
  font-family: var(--font-display);
  font-size: 19px;
  letter-spacing: 0.08em;
  color: var(--text);
  text-decoration: none;
}
.brand .x { color: var(--gold); margin: 0 2px; }
.links { display: flex; gap: 22px; margin-left: auto; }
.nav-link {
  color: var(--text-dim);
  font-size: 13.5px;
  letter-spacing: 0.06em;
  text-decoration: none;
  transition: color 0.2s;
  padding: 6px 2px;
}
.nav-link:hover { color: var(--gold); }
.nav-link.active { color: var(--gold); }
.nav-link.active::after {
  content: '';
  display: block;
  height: 1px;
  background: var(--gold);
  margin-top: 2px;
}
.tools { display: flex; align-items: center; gap: 8px; }
.icon-btn, .lang {
  background: transparent;
  border: 1px solid var(--line);
  color: var(--text-dim);
  border-radius: 999px;
  height: 30px;
  min-width: 36px;
  font-size: 13px;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0 8px;
}
.icon-btn:hover, .lang:hover { color: var(--gold); border-color: var(--gold); }
.burger { display: none; }

@media (max-width: 768px) {
  .links {
    position: fixed;
    top: 56px; left: 0; right: 0;
    flex-direction: column;
    gap: 0;
    background: var(--nav-bg);
    backdrop-filter: blur(16px);
    border-bottom: 1px solid var(--line-soft);
    max-height: 0;
    overflow: hidden;
    transition: max-height 0.3s ease;
  }
  .links.open { max-height: 240px; }
  .nav-link { padding: 14px 24px; font-size: 15px; }
  .burger { display: inline-flex; }
}
</style>
