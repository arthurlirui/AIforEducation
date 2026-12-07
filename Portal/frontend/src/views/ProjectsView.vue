<script setup>
/** ProjectsView — 项目目录: 九卡 + 类别筛选。 */
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useContentStore } from '../stores/content.js'
import ProjectCard from '../components/ProjectCard.vue'

const { t } = useI18n()
const content = useContentStore()
const filter = ref('all')

const filters = ['all', 'art', 'teaching', 'platform']
const shown = computed(() =>
  filter.value === 'all' ? content.projects : content.projects.filter((p) => p.category === filter.value),
)
// 筛选后保持原编号 (目录里的一致序号)
const indexOf = (p) => content.projects.indexOf(p)
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="no">§</span><span class="rule"></span><span class="label">Collection</span></div>
    <h1 class="page-title">{{ t('projects.title') }}</h1>
    <p class="page-sub">{{ t('projects.sub') }}</p>

    <div class="filter-row" v-if="!content.error">
      <button
        v-for="f in filters" :key="f"
        class="filter" :class="{ on: filter === f }"
        @click="filter = f"
      >{{ t(`projects.${f}`) }}</button>
    </div>

    <div class="error-box" v-if="content.error">{{ t('load.error') }}</div>
    <div v-else class="grid">
      <ProjectCard v-for="p in shown" :key="p.id" :project="p" :index="indexOf(p)" />
    </div>
  </div>
</template>

<style scoped>
.filter-row { display: flex; gap: 8px; margin-bottom: 26px; flex-wrap: wrap; }
.filter {
  background: transparent;
  border: 1px solid var(--line);
  color: var(--text-dim);
  border-radius: 999px;
  padding: 6px 18px;
  font-size: 13px;
  cursor: pointer;
  transition: color 0.2s, border-color 0.2s;
}
.filter:hover { color: var(--gold); border-color: var(--gold); }
.filter.on { color: var(--gold); border-color: var(--gold); background: var(--gold-soft); }
.grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
  padding-bottom: 60px;
}
.error-box {
  border: 1px solid #6b3040;
  background: rgba(108, 48, 64, 0.12);
  border-radius: 10px;
  padding: 26px;
  color: var(--text-dim);
  font-size: 14px;
}
@media (max-width: 900px) { .grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 640px) { .grid { grid-template-columns: 1fr; } }
</style>
