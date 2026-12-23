<script setup>
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useArtilusStore } from '../../stores/artilus.js'
import { artilusText } from '../../artilus/text.js'
import LivePanel from './LivePanel.vue'

const store = useArtilusStore()
const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
onMounted(() => store.checkCapabilities())
</script>
<template>
  <section class="mode-bar" aria-label="Demo source">
    <div class="mode-intro"><span class="signal" :class="{ live: store.mode === 'live' }"></span><span>{{ text.mode }}</span></div>
    <div class="mode-options">
      <button type="button" :class="{ selected: store.mode === 'curated' }" :aria-pressed="store.mode === 'curated'" @click="store.useMode('curated')">{{ text.curated }}</button>
      <button type="button" :disabled="store.checking" :class="{ selected: store.mode === 'live' }" :aria-pressed="store.mode === 'live'" @click="store.useMode('live')">{{ text.live }}</button>
    </div>
    <div class="mode-note" :title="store.mode === 'live' ? text.liveNote : text.curatedNote">{{ store.mode === 'live' ? text.liveNote : text.curatedNote }}</div>
    <button class="refresh" @click="store.checkCapabilities" :title="text.refresh" type="button">↻</button>
  </section>
  <div v-if="store.mode === 'live'" class="capability" :class="{ ready: store.liveReady }" role="status">
    <span v-if="store.checking">{{ text.checking }}</span>
    <template v-else-if="!store.liveReady">
      <strong>{{ text.unavailable }}</strong>
      <span>{{ text.unavailableNote }}</span>
      <small v-if="store.capabilities?.missing?.length">{{ store.capabilities.missing.join(' · ') }}</small>
    </template>
    <span v-else>{{ text.liveNote }}</span>
  </div>
  <LivePanel v-if="store.mode === 'live'" />
</template>
<style scoped>
.mode-bar { display: flex; align-items: center; gap: 12px; margin-bottom: 22px; padding: 9px 12px; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); }
.mode-intro { display: flex; align-items: center; gap: 8px; padding: 0 5px; color: var(--text-faint); font-size: 11px; }
.signal { width: 6px; height: 6px; border-radius: 50%; background: var(--primary); }
.signal.live { background: var(--secondary); }
.mode-options { display: inline-flex; border: 1px solid var(--line-soft); border-radius: 9px; overflow: hidden; }
.mode-options button { min-height: 32px; padding: 4px 13px; border: 0; background: transparent; color: var(--text-faint); cursor: pointer; font-size: 11px; }
.mode-options button.selected { background: var(--primary-container); color: var(--on-primary-container); }
.mode-note { margin-left: auto; color: var(--text-faint); font-size: 10px; }
.refresh { flex-shrink: 0; width: 30px; height: 30px; border: 0; background: transparent; color: var(--text-dim); font-size: 19px; cursor: pointer; }
.capability { display: flex; flex-wrap: wrap; gap: 7px 15px; align-items: baseline; margin-bottom: 22px; padding: 13px 16px; border-radius: 10px; background: var(--error-container); color: var(--on-error-container); font-size: 12px; }
.capability small { flex-basis: 100%; opacity: .82; font-size: 10px; line-height: 1.65; }
.capability.ready { background: var(--primary-soft); color: var(--primary); }
@media (max-width: 740px) { .mode-bar { flex-wrap: wrap; gap: 9px; } .mode-note { order: 2; flex-basis: calc(100% - 35px); margin-left: 0; font-size: 10px; } .refresh { order: 1; margin-left: auto; } .mode-intro { font-size: 10px; } }
</style>
