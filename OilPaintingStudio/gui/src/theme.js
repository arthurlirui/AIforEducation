// Artilus 配色模板：全站共享，并通过 localStorage 持久化。
import { ref } from 'vue'

export const defaultTheme = 'ocean'

export const themePresets = [
  {
    id: 'ocean',
    colors: {
      bg: '#0d1a26', panel: '#142b39', panel2: '#1e3a48', bd: '#345362',
      tx: '#edf1ec', dim: '#9bb1b5', inactive: '#375060',
      acc: '#7aafb0', 'on-acc': '#0f272f', pur: '#c9a66c', cy: '#72b4bc',
      'brand-orbit': '#73b5b7', 'brand-canvas': '#173f5c',
      'brand-outline': '#edf0e4', 'brand-top': '#f5f1e8',
      'brand-side': '#9fb9c5', 'brand-bottom': '#c3d5dc',
      'brand-stroke': '#c5a46d', 'brand-node': '#173f5c',
      'artilus-deep': '#173f5c', 'artilus-blue': '#285e77',
      'artilus-teal': '#87b4b2', 'artilus-gold': '#c5a46d',
      'artilus-light': '#edf0e4', 'artilus-paper': '#f5f1e8',
      'artilus-paper-soft': '#e2ece7', 'artilus-ink': '#183a52',
      'artilus-muted': '#5a6d73',
    },
  },
  {
    id: 'forest',
    colors: {
      bg: '#101713', panel: '#17211c', panel2: '#213029', bd: '#31483c',
      tx: '#edf5f0', dim: '#95ab9f', inactive: '#3b5146',
      acc: '#78c9a4', 'on-acc': '#102119', pur: '#bda3e8', cy: '#64cbbb',
      'brand-orbit': '#68d5b6', 'brand-canvas': '#17352b',
      'brand-outline': '#e2f1e8', 'brand-top': '#f4faf6',
      'brand-side': '#acc8b9', 'brand-bottom': '#cde0d4',
      'brand-stroke': '#c5b2e8', 'brand-node': '#17352b',
      'artilus-deep': '#204638', 'artilus-blue': '#367361',
      'artilus-teal': '#71b8a4', 'artilus-gold': '#bdab75',
      'artilus-light': '#eaf2e9', 'artilus-paper': '#f0f4e9',
      'artilus-paper-soft': '#dce9de', 'artilus-ink': '#203f35',
      'artilus-muted': '#64776a',
    },
  },
  {
    id: 'ember',
    colors: {
      bg: '#191311', panel: '#241a17', panel2: '#31241e', bd: '#4a352d',
      tx: '#f5ece6', dim: '#b8a39a', inactive: '#584038',
      acc: '#e39a72', 'on-acc': '#251711', pur: '#d2a0c5', cy: '#e0bb73',
      'brand-orbit': '#edb17f', 'brand-canvas': '#3b2620',
      'brand-outline': '#f6e9df', 'brand-top': '#fff7f1',
      'brand-side': '#d8b8a6', 'brand-bottom': '#e9cfc0',
      'brand-stroke': '#e2b6d3', 'brand-node': '#3b2620',
      'artilus-deep': '#6a3e30', 'artilus-blue': '#94604a',
      'artilus-teal': '#ca9a7d', 'artilus-gold': '#cfa96c',
      'artilus-light': '#f7ebe0', 'artilus-paper': '#f9eee4',
      'artilus-paper-soft': '#f1e1d3', 'artilus-ink': '#63372b',
      'artilus-muted': '#876a60',
    },
  },
  {
    id: 'iris',
    colors: {
      bg: '#17131f', panel: '#21192e', panel2: '#2d233d', bd: '#493a5e',
      tx: '#f1eaf9', dim: '#ac9cbc', inactive: '#514263',
      acc: '#b294f2', 'on-acc': '#1f152a', pur: '#d69be7', cy: '#71c9db',
      'brand-orbit': '#bea0f7', 'brand-canvas': '#302047',
      'brand-outline': '#eee5fa', 'brand-top': '#faf6ff',
      'brand-side': '#c4b2dc', 'brand-bottom': '#ddcfee',
      'brand-stroke': '#87d5e3', 'brand-node': '#302047',
      'artilus-deep': '#4c3b70', 'artilus-blue': '#6c5591',
      'artilus-teal': '#b4a2d4', 'artilus-gold': '#c6ac78',
      'artilus-light': '#ede6f8', 'artilus-paper': '#f3eef9',
      'artilus-paper-soft': '#e7dff3', 'artilus-ink': '#43345e',
      'artilus-muted': '#786c89',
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
