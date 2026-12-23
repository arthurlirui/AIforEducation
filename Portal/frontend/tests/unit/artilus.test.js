import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { MuseumScene } from '../../src/three/MuseumScene.js'
import { loadCurated } from '../../src/artilus/content.js'
import { useArtilusStore } from '../../src/stores/artilus.js'

function controller() {
  return Object.assign(Object.create(MuseumScene.prototype), {
    bounds: { x: 8.65, z: 12.45 },
    benches: [{ x: -4, z: -1, width: 1.7, depth: 4.1 }],
    keys: new Set(), flight: null,
  })
}

beforeEach(() => setActivePinia(createPinia()))

describe('museum visitor movement', () => {
  it('offers arrow and WASD equivalents', () => {
    const scene = controller()
    expect(scene.keyName('KeyW')).toBe('forward')
    expect(scene.keyName('ArrowUp')).toBe('forward')
    expect(scene.keyName('KeyA')).toBe('left')
    expect(scene.keyName('Escape')).toBeUndefined()
  })

  it('does not permit walking through walls or benches', () => {
    const scene = controller()
    expect(scene.allowed(0, 0)).toBe(true)
    expect(scene.allowed(8.55, 0)).toBe(false)
    expect(scene.allowed(0, 12.33)).toBe(false)
    expect(scene.allowed(-4, -1)).toBe(false)
    expect(scene.allowed(-2.85, -1)).toBe(false)
    expect(scene.allowed(-1.5, -1)).toBe(true)
  })

  it('allows keyboard-equivalent mobile buttons and flight cancellation', () => {
    const scene = controller()
    scene.setWalk('forward', true)
    expect(scene.keys.has('forward')).toBe(true)
    scene.setWalk('forward', false)
    expect(scene.keys.has('forward')).toBe(false)
  })

  it('maps catalog camera targets to actual flights', () => {
    const target = controller()
    const flyTo = vi.fn()
    target.flyTo = flyTo
    target.focusArtwork({ camera: [0, 3, -7.3], target: [0, 3, -13.66] })
    expect(flyTo).toHaveBeenCalledOnce()
    expect(flyTo.mock.calls[0][0].toArray()).toEqual([0, 3, -7.3])
    expect(flyTo.mock.calls[0][1].toArray()).toEqual([0, 3, -13.66])
  })
})

describe('curated content and live-service state', () => {
  it('loads the same seven artworks and six chapters used by the scene', async () => {
    const data = { artworks: Array.from({ length: 7 }, (_, i) => ({ id: `p${i}`, title_zh: '一幅画' })), chapters: Array.from({ length: 6 }, () => ({})), scenes: { world: {}, gallery: {} } }
    globalThis.fetch = vi.fn(async () => ({ ok: true, json: async () => data }))
    const catalog = await loadCurated()
    expect(catalog.artworks).toHaveLength(7)
    expect(catalog.chapters).toHaveLength(6)
  })

  it('fails closed when live services are not configured', async () => {
    globalThis.fetch = vi.fn(async () => ({ ok: true, json: async () => ({ live_generation: false, reason: '服务未配置' }) }))
    const store = useArtilusStore()
    expect(await store.useMode('live')).toBe(false)
    expect(store.mode).toBe('curated')
    expect(store.mode).not.toBe('live')
    expect(store.capabilities.reason).toBe('服务未配置')
  })

  it('submits real input only after the explicit live-mode preflight', async () => {
    globalThis.fetch = vi.fn(async input => {
      if (input === '/api/artilus/capabilities') return { ok: true, json: async () => ({ live_generation: true }) }
      return { ok: true, json: async () => ({ plan_id: 'real-request', spec: { title: '真实场景方案' } }) }
    })
    const store = useArtilusStore()
    const result = await store.generateScene({ painting: 'custom', image: 'data:image/png;base64,actual-user-image', intent: '配色观察' })
    expect(result.plan_id).toBe('real-request')
    expect(globalThis.fetch.mock.calls.at(-1)[1].body).toContain('actual-user-image')
  })
})
