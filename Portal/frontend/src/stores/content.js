/** 内容状态: 项目/论文/媒体清单, 一次拉取全站共享。 */
import { defineStore } from 'pinia'
import api from '../api/index.js'

export const useContentStore = defineStore('content', {
  state: () => ({
    projects: [],
    papers: [],
    media: [],
    loaded: false,
    loading: false,
    error: null,
  }),
  getters: {
    projectById: (s) => (id) => s.projects.find((p) => p.id === id),
    featured: (s) => s.projects.filter((p) => p.featured),
    papersOfProject: (s) => (id) => s.papers.filter((p) => p.project === id),
    mediaByProject: (s) => (id) => s.media.filter((m) => m.project === id),
    mediaKinds: () => (items) => ({
      video: items?.find((m) => m.kind === 'video'),
      frames: items?.find((m) => m.kind === 'frames'),
    }),
  },
  actions: {
    async load() {
      if (this.loaded || this.loading) return
      this.loading = true
      try {
        const [p, pa] = await Promise.all([
          api.get('/projects').then((r) => r.data),
          api.get('/papers').then((r) => r.data),
        ])
        this.projects = p
        this.papers = pa
        this.loaded = true
        // 媒体清单失败不阻塞主体内容 (缺图自动隐藏)
        api.get('/media/manifest')
          .then((r) => { this.media = r.data })
          .catch(() => {})
      } catch (e) {
        this.error = String(e?.message || e)
      } finally {
        this.loading = false
      }
    },
  },
})
