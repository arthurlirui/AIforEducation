<script setup>
/** SiteFooter — quiet repository credit, kept subordinate to the artwork. */
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <footer class="footer">
    <div class="container inner">
      <router-link class="brand" to="/">AI<span class="x">×</span>E</router-link>
      <p class="note">{{ t('footer.note') }}</p>
      <span class="year"><span class="dot" aria-hidden="true"></span>2026</span>
    </div>
  </footer>
</template>

<style scoped>
.footer { padding: 24px 0 40px; }
.inner {
  display: flex; align-items: center; gap: 14px;
  padding-top: 26px;
  border-top: 1px solid var(--line-soft);
  color: var(--text-faint);
}
.brand { flex-shrink: 0; color: var(--text-dim); font-weight: 700; font-size: 14px; }
.brand:hover { text-decoration: none; }
.x { color: var(--primary); margin: 0 2px; }
.note { margin: 0; font-size: 12px; }
.year { display: inline-flex; align-items: center; gap: 7px; margin-left: auto; font-family: var(--font-mono); font-size: 11px; }
.dot { width: 6px; height: 6px; border-radius: 50%; background: var(--primary); }
@media (max-width: 640px) {
  .inner { align-items: flex-start; flex-wrap: wrap; gap: 9px 12px; }
  .note { flex-basis: calc(100% - 64px); line-height: 1.65; }
  .year { margin-left: 0; flex-basis: 100%; }
}
</style>
