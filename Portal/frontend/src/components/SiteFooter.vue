<script setup>
/** SiteFooter — 全站页脚。 */
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <footer class="footer">
    <div class="container rule"></div>
    <p class="container note">
      <router-link class="brand" to="/">AI<span class="x">×</span>E</router-link>
      {{ t('footer.note') }}
      <span class="year">2026</span>
    </p>
  </footer>
</template>

<style scoped>
.footer { padding: 30px 0 46px; }
.footer .rule { height: 1px; background: linear-gradient(90deg, transparent, var(--line), transparent); margin-bottom: 22px; }
.footer .note {
  display: flex; align-items: baseline; gap: 12px;
  color: var(--text-faint); font-size: 13px;
  margin: 0;
  flex-wrap: wrap;
}
.footer .brand {
  font-family: var(--font-display);
  color: var(--text-dim);
  letter-spacing: 0.06em;
  text-decoration: none;
}
.footer .x { color: var(--gold); }
.footer .year { margin-left: auto; font-family: var(--font-mono); font-size: 12px; }
</style>
