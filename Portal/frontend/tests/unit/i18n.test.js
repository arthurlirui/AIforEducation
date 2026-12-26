import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  i18n,
  messages,
  setLocale,
  t,
  toggleLang,
} from '../../src/i18n.js'
import {
  applyLocaleDirection,
  localized,
  localizedList,
  normalizeLocale,
  supportedLocales,
} from '../../src/locale.js'
import { NodeGraphDemo } from '../../src/demos/NodeGraphDemo.js'

function seedMetadata() {
  document.head.innerHTML = `
    <meta name="description" content="default">
    <meta property="og:description" content="default OG">
  `
}

describe('portal locale messages and helpers', () => {
  beforeEach(() => {
    localStorage.clear()
    document.body.innerHTML = '<div id="app"></div>'
    seedMetadata()
    setLocale('zh')
  })

  it('keeps all four locale dictionaries symmetric and non-empty', () => {
    const reference = Object.keys(messages.zh).sort()
    expect(supportedLocales.map(item => item.code)).toEqual(['zh', 'en', 'de', 'ar'])
    for (const code of supportedLocales.map(item => item.code)) {
      expect(Object.keys(messages[code]).sort()).toEqual(reference)
      for (const key of reference) expect(messages[code][key].trim(), `${code}:${key}`).not.toBe('')
    }
  })

  it('localizes scalar fields and lists with explicit fallback behavior', () => {
    const record = {
      title: 'Canonical title',
      title_en: 'English title',
      title_de: 'Deutscher Titel',
      title_ar: 'عنوان عربي',
      tags: ['canonical'],
      tags_en: ['English'],
      tags_ar: ['عربي'],
    }
    expect(localized(record, 'title', 'de')).toBe('Deutscher Titel')
    expect(localized(record, 'title', 'ar')).toBe('عنوان عربي')
    expect(localized(record, 'title', 'zh')).toBe('English title')
    expect(localizedList(record, 'tags', 'ar')).toEqual(['عربي'])
    expect(localizedList(record, 'tags', 'de')).toEqual(['English'])
    expect(localized(record, 'missing', 'en')).toBe('')
  })

  it.each([
    ['zh', 'zh-CN', 'ltr'],
    ['en', 'en', 'ltr'],
    ['de', 'de', 'ltr'],
    ['ar', 'ar', 'rtl'],
  ])('applies %s storage, direction, translation and dynamic metadata', (code, lang, dir) => {
    expect(setLocale(code)).toBe(code)
    expect(localStorage.getItem('portal-lang')).toBe(code)
    expect(document.documentElement.lang).toBe(lang)
    expect(document.documentElement.dir).toBe(dir)
    expect(document.querySelector('meta[name="description"]').content).toBe(messages[code]['meta.description'])
    expect(document.querySelector('meta[property="og:description"]').content).toBe(messages[code]['meta.description'])
    expect(t('nav.main')).toBe(messages[code]['nav.main'])
    expect(i18n.lang).toBe(code)
  })

  it('cycles through every locale and applies RTL independently', () => {
    setLocale('zh')
    expect(toggleLang()).toBe('en')
    expect(toggleLang()).toBe('de')
    expect(toggleLang()).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
    expect(toggleLang()).toBe('zh')
    expect(document.documentElement.dir).toBe('ltr')
  })

  it('normalizes supported URL locale values and safely handles malformed NULL bytes', () => {
    expect(normalizeLocale('EN')).toBe('en')
    expect(normalizeLocale('de-DE')).toBe('de')
    expect(normalizeLocale('ar_EG')).toBe('ar')
    expect(normalizeLocale('fr-FR')).toBe('zh')
    expect(() => normalizeLocale('\u0000')).not.toThrow()
    expect(normalizeLocale('\u0000')).toBe('zh')
    applyLocaleDirection('ar')
    expect(document.documentElement.dir).toBe('rtl')
  })

  it('renders localized node-graph labels without shadowing the translator', () => {
    setLocale('ar')
    const ctx = {
      fillRect: vi.fn(), beginPath: vi.fn(), moveTo: vi.fn(), lineTo: vi.fn(),
      stroke: vi.fn(), arc: vi.fn(), fill: vi.fn(), fillText: vi.fn(),
    }
    const demo = Object.assign(Object.create(NodeGraphDemo.prototype), {
      ctx, w: 600, h: 380, _t: 0, edges: [],
      nodes: [{ type: 'agent', x: 300, y: 170, hx: 300, hy: 170, phase: 0, born: 0, settle: true }],
    })
    expect(() => demo.frame()).not.toThrow()
    expect(ctx.fillText.mock.calls[0][0]).toBe(messages.ar['demo.nodegraph.agent'])
    expect(ctx.fillText).toHaveBeenNthCalledWith(2, messages.ar['demo.nodegraph.hint'], 300, 368)
  })

  it('falls back to Chinese when persisted state is unsupported', async () => {
    localStorage.setItem('portal-lang', 'unsupported')
    vi.resetModules()
    const fresh = await import('../../src/i18n.js')
    expect(fresh.i18n.lang).toBe('zh')
    expect(document.documentElement.lang).toBe('zh-CN')
    expect(document.documentElement.dir).toBe('ltr')
  })

  it.each(['zh', 'en', 'de', 'ar'])('initializes main.js from ?lang=%s', async (code) => {
    vi.resetModules()
    window.history.replaceState({}, '', `/?lang=${code}`)
    vi.doMock('../../src/App.vue', () => ({ default: { render: () => null } }))
    vi.doMock('../../src/router/index.js', () => ({ router: { install: vi.fn() } }))
    vi.doMock('../../src/stores/ui.js', () => ({ useUiStore: () => ({ init: vi.fn(), theme: 'dark' }) }))

    await import('../../src/main.js')

    expect(localStorage.getItem('portal-lang')).toBe(code)
    expect(document.documentElement.dir).toBe(code === 'ar' ? 'rtl' : 'ltr')
    expect(document.querySelector('meta[name="description"]').content).toBe(messages[code]['meta.description'])
  })

  it('uses the Chinese initial fallback for an unsupported URL locale', async () => {
    vi.resetModules()
    window.history.replaceState({}, '', '/?lang=unsupported')
    vi.doMock('../../src/App.vue', () => ({ default: { render: () => null } }))
    vi.doMock('../../src/router/index.js', () => ({ router: { install: vi.fn() } }))
    vi.doMock('../../src/stores/ui.js', () => ({ useUiStore: () => ({ init: vi.fn(), theme: 'dark' }) }))

    await import('../../src/main.js')
    const { i18nInstance: freshInstance } = await import('../../src/i18n.js')

    expect(freshInstance.global.locale.value).toBe('zh')
    expect(localStorage.getItem('portal-lang')).toBe('zh')
    expect(document.documentElement.lang).toBe('zh-CN')
  })
})
