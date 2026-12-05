<script setup>
/** App — 单页长滚动组装: 数据加载 + 各版块编排。 */
import { computed, onMounted, ref } from 'vue'
import { fetchMedia, fetchPapers, fetchProjects } from './api/index.js'
import { i18n, t } from './i18n.js'
import NavBar from './components/NavBar.vue'
import HeroSection from './components/HeroSection.vue'
import OverviewSection from './components/OverviewSection.vue'
import ProjectSection from './components/ProjectSection.vue'
import PaperSection from './components/PaperSection.vue'
import AboutSection from './components/AboutSection.vue'

const projects = ref([])
const papers = ref([])
const media = ref([])
const error = ref(null)

const mediaByProject = computed(() => {
  const map = {}
  for (const m of media.value) {
    ;(map[m.project] ||= []).push(m)
  }
  return map
})

onMounted(async () => {
  try {
    // 三个请求并行; 媒体清单失败不阻塞主体内容
    const [p, pa] = await Promise.all([fetchProjects(), fetchPapers()])
    projects.value = p
    papers.value = pa
    fetchMedia().then((m) => { media.value = m }).catch(() => {})
  } catch (e) {
    error.value = String(e)
  }
})
</script>

<template>
  <NavBar />
  <HeroSection />

  <div v-if="error" class="container error-box">{{ t('load.error') }}<br /><code>{{ error }}</code></div>

  <template v-else>
    <OverviewSection :projects="projects" />

    <div id="projects"></div>
    <ProjectSection
      v-for="(p, i) in projects"
      :key="p.id"
      :project="p"
      :index="i"
      :total="projects.length"
      :media="mediaByProject[p.id] || []"
    />

    <PaperSection :papers="papers" />
    <AboutSection
      :project-count="projects.length"
      :paper-count="papers.length"
      :shared-media="mediaByProject.shared || []"
    />
  </template>

  <footer class="footer">
    <div class="container rule"></div>
    <p class="container note">
      <span class="brand">AI<span class="x">×</span>E</span>
      {{ t('footer.note') }}
      <span class="year">2026</span>
    </p>
  </footer>
</template>

<style scoped>
.error-box {
  margin: 80px auto;
  border: 1px solid #6b3040;
  background: rgba(108, 48, 64, 0.12);
  border-radius: 10px;
  padding: 26px;
  color: var(--text-dim);
  font-size: 14px;
}
.error-box code { font-size: 12px; color: var(--text-faint); }
.footer { padding: 30px 0 46px; }
.footer .rule { height: 1px; background: linear-gradient(90deg, transparent, var(--line), transparent); margin-bottom: 22px; }
.footer .note {
  display: flex; align-items: baseline; gap: 12px;
  color: var(--text-faint); font-size: 13px;
  margin: 0;
  flex-wrap: wrap;
}
.footer .brand { font-family: var(--font-display); color: var(--text-dim); letter-spacing: 0.06em; }
.footer .x { color: var(--gold); }
.footer .year { margin-left: auto; font-family: var(--font-mono); font-size: 12px; }
</style>
