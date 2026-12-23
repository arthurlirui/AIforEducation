import { defineStore } from 'pinia'

export const useArtilusStore = defineStore('artilus', {
  state: () => ({
    mode: 'curated',
    capabilities: null,
    healthError: '',
    checking: false,
    busy: false,
    task: null,
    notice: '',
  }),
  getters: {
    liveReady: state => Boolean(state.capabilities?.live_generation),
  },
  actions: {
    async checkCapabilities() {
      this.checking = true
      this.healthError = ''
      try {
        const response = await fetch('/api/artilus/capabilities')
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        this.capabilities = await response.json()
      } catch (error) {
        this.capabilities = { live_generation: false, reason: '服务未响应，请检查后端启动状态。' }
        this.healthError = error.message
      } finally {
        this.checking = false
      }
    },
    async useMode(mode) {
      if (mode === 'curated') { this.mode = mode; return true }
      await this.checkCapabilities()
      if (this.liveReady) { this.mode = mode; return true }
      this.notice = this.capabilities?.reason || '真实生成服务尚未配置'
      return false
    },
    async generateScene(payload) {
      await this.useMode('live')
      if (!this.liveReady) throw new Error(this.capabilities?.reason || '真实生成未配置')
      this.busy = true
      this.notice = ''
      try {
        const response = await fetch('/api/artilus/scene-plans', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
        })
        const data = await response.json()
        if (!response.ok) throw new Error(data.detail || '真实生成失败')
        this.task = data
        return data
      } catch (error) {
        this.notice = error.message
        throw error
      } finally {
        this.busy = false
      }
    },
  },
})
