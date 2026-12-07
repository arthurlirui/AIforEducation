/** UI 状态: 明暗主题 (夜馆默认, 白昼可切), localStorage 持久化。 */
import { defineStore } from 'pinia'

const KEY = 'portal-theme'

function applyTheme(theme) {
  if (typeof document !== 'undefined') {
    document.documentElement.dataset.theme = theme
  }
}

export const useUiStore = defineStore('ui', {
  state: () => ({
    theme: (typeof localStorage !== 'undefined' && localStorage.getItem(KEY)) || 'dark',
  }),
  actions: {
    init() {
      applyTheme(this.theme)
    },
    toggleTheme() {
      this.theme = this.theme === 'dark' ? 'light' : 'dark'
      localStorage.setItem(KEY, this.theme)
      applyTheme(this.theme)
    },
  },
})
