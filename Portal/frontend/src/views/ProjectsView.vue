<script setup>
/** ProjectsView — the complete collection in a filterable tonal grid. */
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
const indexOf = (p) => content.projects.indexOf(p)
</script>

<template>
  <div class="page container">
    <div class="eyebrow"><span class="label">{{ t('projects.kicker') }}</span></div>
    <h1 class="page-title">{{ t('projects.title') }}</h1>
    <p class="page-sub">{{ t('projects.sub') }}</p>

    <div class="filter-row" v-if="!content.error">
      <button
        type="button" v-for="f in filters" :key="f"
        class="filter" :class="{ on: filter === f }"
        :aria-pressed="filter === f" @click="filter = f"
      >{{ t(`projects.${f}`) }}</button>
    </div>

    <div class="error-box" v-if="content.error">{{ t('load.error') }}</div>
    <div v-else class="gallery-grid" v-reveal>
      <ProjectCard v-for="p in shown" :key="p.id" :project="p" :index="indexOf(p)" />
    </div>
  </div>
</template>
