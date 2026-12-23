<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useUiStore } from '../stores/ui.js'
const { locale } = useI18n()
const ui = useUiStore()
const logo = computed(() => ui.theme === 'dark' ? '/artilus/artilus-logo-reversed.svg' : '/artilus/artilus-logo.svg')
</script>
<template>
  <footer class="footer">
    <div class="container inner">
      <img :src="logo" alt="Artilus" />
      <p class="note">{{ locale === 'zh' ? '艺术启迪，螺旋生长。让每一次观看，都成为一次探索。' : 'Art inspires learning. Make every encounter an exploration.' }}</p>
      <router-link to="/projects" class="research">{{ locale === 'zh' ? '研究项目库 ↗' : 'Research collection ↗' }}</router-link>
    </div>
  </footer>
</template>
<style scoped>
.footer { padding: 30px 0 38px; }
.inner { display: flex; align-items: center; gap: 22px; padding-top: 24px; border-top: 1px solid var(--line-soft); }
.inner img { height: 26px; width: auto; }
.note { margin: 0; color: var(--text-faint); font-size: 12px; }
.research { margin-left: auto; flex-shrink: 0; font-size: 12px; }
.inner a:hover { text-decoration: none; }
@media (max-width: 640px) { .inner { flex-wrap: wrap; gap: 14px; } .note { flex: 1 1 calc(100% - 140px); } .research { margin-left: 0; } }
</style>
