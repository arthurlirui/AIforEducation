import { describe, expect, it } from 'vitest'
import {
  MERCH_PRODUCTS,
  PLATFORMS,
  VIDEO_TEMPLATES,
  assetExtension,
  buildCaption,
  buildStoryboard,
  formatPrice,
  hashtag,
  productById,
} from '../../src/artilus/studio.js'

const starry = {
  id: 'starry-night',
  title_zh: '星月夜',
  title_en: 'The Starry Night',
  artist_zh: '文森特·梵高',
  artist_en: 'Vincent van Gogh',
  lesson_zh: '观察天空与村庄。',
  lesson_en: 'Observe sky and village.',
}

describe('remix studio helpers', () => {
  it('builds bilingual captions with sanitized, deduplicated hashtags', () => {
    const zh = buildCaption(starry, { kind: 'model3d', style: 'impasto', locale: 'zh' })
    expect(zh.caption).toContain('星月夜')
    expect(zh.caption).toContain('三维浮雕')
    expect(zh.hashtags).toContain('#星月夜')
    expect(zh.hashtags).toContain('#三维艺术')
    expect(zh.hashtags).toContain('#impasto')
    expect(new Set(zh.hashtags).size).toBe(zh.hashtags.length)
    const en = buildCaption(starry, { kind: 'short_video', style: 'kenburns', locale: 'en' })
    expect(en.caption).toContain('The Starry Night')
    expect(en.caption).toContain('9:16')
    expect(en.hashtags).toContain('#ArtShorts')
  })

  it('handles custom artwork titles without artist credit', () => {
    const custom = buildCaption({ title_zh: '我的练习', title_en: 'My study' }, { kind: 'merch', locale: 'zh' })
    expect(custom.caption).toContain('我的练习')
    expect(custom.caption).not.toContain('原作：')
    expect(custom.hashtags).toContain('#我的练习')
  })

  it('sanitizes hashtags and never returns an empty tag', () => {
    expect(hashtag('星月夜 1889!')).toBe('星月夜1889')
    expect(hashtag('  ')).toBe('')
  })

  it('creates a three-shot storyboard matching the selected duration', () => {
    const shots = buildStoryboard(starry, 'kinetic', 9, 'zh')
    expect(shots).toHaveLength(3)
    expect(shots[0].start).toBe(0)
    expect(shots[2].end).toBeCloseTo(9)
    expect(shots[0].title).toContain('01')
    expect(shots[1].text.length).toBeGreaterThan(4)
    const fallback = buildStoryboard(starry, 'unknown', 6, 'en')
    expect(fallback).toHaveLength(3)
  })

  it('exposes curated platform, template and product catalogues with real prices', () => {
    expect(PLATFORMS.length).toBeGreaterThanOrEqual(6)
    expect(PLATFORMS.every(item => item.id && item.home.startsWith('https://'))).toBe(true)
    expect(VIDEO_TEMPLATES.map(item => item.id)).toEqual(['kenburns', 'brush', 'kinetic', 'bokeh'])
    expect(MERCH_PRODUCTS).toHaveLength(6)
    expect(productById('tote').price_cents).toBe(9800)
    expect(productById('missing').id).toBe('poster')
    expect(formatPrice(6800, 'zh')).toBe('¥68')
    expect(formatPrice(12850, 'en')).toBe('¥128.5')
  })

  it('maps MIME types to safe asset extensions', () => {
    expect(assetExtension('model/gltf-binary')).toBe('glb')
    expect(assetExtension('video/webm')).toBe('webm')
    expect(assetExtension('image/png')).toBe('png')
    expect(assetExtension('application/octet-stream')).toBe('bin')
  })
})
