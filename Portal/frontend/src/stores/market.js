import { defineStore } from 'pinia'
import * as api from '../api/market.js'

export const useMarketStore = defineStore('market', {
  state: () => ({
    token: api.getToken(),
    user: null,
    slots: [],
    gallery: [],
    meta: { currency: 'CNY', min_days: 1, max_days: 90, days_presets: [7, 14, 30], payment_mode: 'sandbox' },
    loading: false,
    ready: false,
    error: '',
    notice: '',
  }),
  getters: {
    isLoggedIn: state => Boolean(state.token && state.user),
    occupiedSlotIds: state => new Set(state.slots.filter(slot => !slot.available).map(slot => slot.id)),
  },
  actions: {
    async refresh() {
      this.loading = true
      this.error = ''
      try {
        const [slotData, galleryData] = await Promise.all([api.slots(), api.gallery()])
        this.slots = slotData.slots || []
        this.gallery = galleryData || []
        this.meta = {
          currency: slotData.currency || 'CNY',
          min_days: slotData.min_days || 1,
          max_days: slotData.max_days || 90,
          days_presets: slotData.days_presets || [7, 14, 30],
          payment_mode: slotData.payment_mode || 'sandbox',
        }
        this.ready = true
      } catch (error) {
        this.error = error.message
      } finally {
        this.loading = false
      }
    },
    async bootstrap() {
      if (this.token && !this.user) await this.restore()
      await this.refresh()
    },
    async restore() {
      if (!this.token) return
      try {
        const data = await api.me()
        this.user = data.user
      } catch {
        this.logout()
      }
    },
    async register(payload) {
      const data = await api.register(payload)
      this.applyAuth(data)
      return data.user
    },
    async login(payload) {
      const data = await api.login(payload)
      this.applyAuth(data)
      return data.user
    },
    applyAuth(data) {
      this.token = data.token
      this.user = data.user
      api.setToken(data.token)
    },
    logout() {
      this.token = ''
      this.user = null
      api.setToken('')
    },
  },
})
