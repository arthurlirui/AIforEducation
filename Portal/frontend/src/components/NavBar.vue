<script setup>
/** NavBar — 固定顶栏: 品牌字 + 锚点 + 中/EN 切换。 */
import { i18n, t, toggleLang } from '../i18n.js'

const links = [
  { href: '#overview', key: 'nav.overview' },
  { href: '#projects', key: 'nav.projects' },
  { href: '#papers', key: 'nav.papers' },
  { href: '#about', key: 'nav.about' },
]
</script>

<template>
  <nav class="nav">
    <div class="inner container">
      <a class="brand" href="#top">AI<span class="x">×</span>E</a>
      <div class="links">
        <a v-for="l in links" :key="l.href" :href="l.href">{{ t(l.key) }}</a>
      </div>
      <button class="lang" @click="toggleLang" :title="i18n.lang === 'zh' ? 'Switch to English' : '切换到中文'">
        {{ i18n.lang === 'zh' ? 'EN' : '中' }}
      </button>
    </div>
  </nav>
</template>

<style scoped>
.nav {
  position: fixed; top: 0; left: 0; right: 0; z-index: 100;
  background: rgba(10, 10, 15, 0.72);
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
.links a {
  color: var(--text-dim);
  font-size: 13.5px;
  letter-spacing: 0.06em;
  text-decoration: none;
  transition: color 0.2s;
}
.links a:hover { color: var(--gold); }
.lang {
  background: transparent;
  border: 1px solid var(--line);
  color: var(--text-dim);
  border-radius: 999px;
  width: 42px; height: 28px;
  font-size: 12px;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s;
}
.lang:hover { color: var(--gold); border-color: var(--gold); }
@media (max-width: 640px) {
  .links { gap: 14px; }
  .links a { font-size: 12.5px; }
}
</style>
