// PaintingStudio 配色模板：全站共享，并通过 localStorage 持久化。
import { ref } from 'vue'

export const defaultTheme = 'ocean'

export const themePresets = [
  {
    id: 'ocean',
    colors: {
      bg: '#101318', panel: '#191e26', panel2: '#222835', bd: '#2d3547',
      tx: '#e9edf4', dim: '#8b95a8', inactive: '#3a4356',
      acc: '#5b8cff', onAcc: '#ffffff', pur: '#9d7bff', cy: '#45c8d8',
      'brand-orbit': '#61c3c5', 'brand-canvas': '#182b41',
      'brand-outline': '#e7eef4', 'brand-top': '#ffffff',
      'brand-side': '#a5bacd', 'brand-bottom': '#cbd9e5',
      'brand-stroke': '#c4aeda', 'brand-node': '#182b41',
    },
  },
  {
    id: 'forest',
    colors: {
      bg: '#101713', panel: '#17211c', panel2: '#213029', bd: '#31483c',
      tx: '#edf5f0', dim: '#95ab9f', inactive: '#3b5146',
      acc: '#78c9a4', onAcc: '#102119', pur: '#bda3e8', cy: '#64cbbb',
      'brand-orbit': '#68d5b6', 'brand-canvas': '#17352b',
      'brand-outline': '#e2f1e8', 'brand-top': '#f4faf6',
      'brand-side': '#acc8b9', 'brand-bottom': '#cde0d4',
      'brand-stroke': '#c5b2e8', 'brand-node': '#17352b',
    },
  },
  {
    id: 'ember',
    colors: {
      bg: '#191311', panel: '#241a17', panel2: '#31241e', bd: '#4a352d',
      tx: '#f5ece6', dim: '#b8a39a', inactive: '#584038',
      acc: '#e39a72', onAcc: '#251711', pur: '#d2a0c5', cy: '#e0bb73',
      'brand-orbit': '#edb17f', 'brand-canvas': '#3b2620',
      'brand-outline': '#f6e9df', 'brand-top': '#fff7f1',
      'brand-side': '#d8b8a6', 'brand-bottom': '#e9cfc0',
      'brand-stroke': '#e2b6d3', 'brand-node': '#3b2620',
    },
  },
  {
    id: 'iris',
    colors: {
      bg: '#17131f', panel: '#21192e', panel2: '#2d233d', bd: '#493a5e',
      tx: '#f1eaf9', dim: '#ac9cbc', inactive: '#514263',
      acc: '#b294f2', onAcc: '#1f152a', pur: '#d69be7', cy: '#71c9db',
      'brand-orbit': '#bea0f7', 'brand-canvas': '#302047',
      'brand-outline': '#eee5fa', 'brand-top': '#faf6ff',
      'brand-side': '#c4b2dc', 'brand-bottom': '#ddcfee',
      'brand-stroke': '#87d5e3', 'brand-node': '#302047',
    },
  },
]

function presetFor(id) {
  return themePresets.find((preset) => preset.id === id) || themePresets[0]
}

function applyTheme(id) {
  const preset = presetFor(id)
  const root = document.documentElement
  root.dataset.theme = preset.id
  for (const [name, value] of Object.entries(preset.colors)) {
    root.style.setProperty(`--${name}`, value)
  }
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', preset.colors.bg)
}

const savedTheme = localStorage.getItem('ps_theme')
export const theme = ref(presetFor(savedTheme).id)

export function setTheme(id) {
  const preset = presetFor(id)
  theme.value = preset.id
  applyTheme(preset.id)
  localStorage.setItem('ps_theme', preset.id)
}

applyTheme(theme.value)
