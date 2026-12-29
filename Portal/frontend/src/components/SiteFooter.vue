<script setup>
import { useI18n } from 'vue-i18n'
const { t } = useI18n()
</script>
<template>
  <footer class="footer">
    <div class="container inner">
      <div class="footer-brand"><img src="/artilus/artilus-oil-mark.svg" width="28" height="28" alt="" /><span class="footer-brand-copy"><strong>Artilus</strong><small>AI for Art and Education</small></span></div>
      <p class="note">{{ t('footer.note') }}</p>
      <router-link to="/projects" class="research">{{ t('footer.research') }}</router-link>
    </div>
  </footer>
</template>
<style scoped>
.footer { padding: 30px 0 38px; }
.inner { display: flex; align-items: center; gap: 22px; padding-top: 24px; border-top: 1px solid var(--line-soft); }
.footer-brand { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; }
.footer-brand img { width: 28px; height: 28px; object-fit: contain; }
.footer-brand-copy { display: flex; flex-direction: column; gap: 2px; }
.footer-brand-copy strong { color: var(--text); font-size: 14px; font-weight: 650; line-height: 1; }
.footer-brand-copy small { color: var(--text-faint); font-size: 9px; font-weight: 500; line-height: 1.1; white-space: nowrap; }
.note { flex: 1 1 auto; min-width: 0; margin: 0; color: var(--text-faint); font-size: 12px; line-height: 1.7; }
.research { margin-inline-start: auto; flex-shrink: 0; max-width: 32ch; font-size: 12px; line-height: 1.6; }
.inner a:hover { text-decoration: none; }
@media (max-width: 640px) {
  .inner { flex-wrap: wrap; gap: 14px; }
  .note { flex: 1 1 calc(100% - 140px); }
  .research { margin-inline-start: 0; }
}
</style>
