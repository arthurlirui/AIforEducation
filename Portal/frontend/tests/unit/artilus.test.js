import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { MuseumScene } from '../../src/three/MuseumScene.js'
import { loadCurated } from '../../src/artilus/content.js'
import { useArtilusStore } from '../../src/stores/artilus.js'
import { getArtworkInfo } from '../../src/api/artwork.js'
import api from '../../src/api/index.js'

vi.mock('../../src/api/index.js', () => ({
  default: { get: vi.fn(async () => ({ data: { id: 'starry-night' } })) },
}))

function controller() {
  return Object.assign(Object.create(MuseumScene.prototype), {
    bounds: { x: 12.65, z: 18.45 },
    benches: [{ x: -4, z: -1, width: 1.7, depth: 4.1 }, { x: 4, z: 9.5, width: 1.7, depth: 4.1 }],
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
    expect(scene.allowed(12.55, 0)).toBe(false)
    expect(scene.allowed(0, 18.33)).toBe(false)
    expect(scene.allowed(-4, -1)).toBe(false)
    expect(scene.allowed(-2.85, -1)).toBe(false)
    expect(scene.allowed(-1.5, -1)).toBe(true)
    expect(scene.allowed(4, 9.5)).toBe(false)
  })

  it('allows keyboard-equivalent mobile buttons and flight cancellation', () => {
    const scene = controller()
    scene.setWalk('forward', true)
    expect(scene.keys.has('forward')).toBe(true)
    scene.setWalk('forward', false)
    expect(scene.keys.has('forward')).toBe(false)
  })

  it('gives the chandelier a damped pendulum impulse', () => {
    const scene = controller()
    const group = { rotation: { x: 0, z: 0 } }
    scene.chandelierGroup = group
    scene.chandelierSwing = { angle: 0, velocity: 0, direction: 1 }
    scene.swingChandelier()
    scene.updateChandelierSwing(.2)
    expect(group.rotation.z).toBeLessThan(0)
    scene.swingChandelier()
    expect(scene.chandelierSwing.direction).toBe(1)
    for (let index = 0; index < 350; index++) scene.updateChandelierSwing(1 / 60)
    expect(group.rotation.z).toBe(0)
    expect(scene.chandelierSwing.elapsed).toBeNull()
    scene.updateChandelierSwing(1)
    expect(group.rotation.z).toBe(0)
  })

  it('selects the chandelier separately from the gallery artworks', () => {
    const scene = controller()
    const crystal = { name: 'Chandelier crystal prisms' }
    scene.chandelierTargets = new Set([crystal])
    scene.renderer = { domElement: { getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 600 }) } }
    scene.camera = {}
    scene.raycaster = { setFromCamera: vi.fn(), intersectObjects: vi.fn(() => [{ object: crystal }]) }
    scene.swingChandelier = vi.fn()
    scene.pickArtwork({ clientX: 400, clientY: 300 })
    expect(scene.swingChandelier).toHaveBeenCalledOnce()
  })

  it('loads a plaque dossier through the backend artwork-detail API', async () => {
    const detail = await getArtworkInfo('starry-night')
    expect(detail.id).toBe('starry-night')
    expect(api.get).toHaveBeenCalledWith('/artilus/artworks/starry-night/detail')
  })

  it('pauses walk controls while reading the dossier, then resumes', () => {
    const scene = controller()
    scene.renderer = { domElement: {} }
    scene.yaw = 0
    scene.setWalk('forward', true)
    scene.setOverlayOpen(true)
    expect(scene.keys.size).toBe(0)
    scene.setWalk('forward', true)
    expect(scene.keys.has('forward')).toBe(false)
    scene.look(50, 0)
    expect(scene.yaw).toBe(0)
    scene.setOverlayOpen(false)
    scene.setWalk('forward', true)
    expect(scene.keys.has('forward')).toBe(true)
  })

  it('falls back to drag-look when pointer lock is unavailable', async () => {
    const scene = controller()
    scene.disposed = false
    scene.freeMoveFallback = false
    const events = []
    scene.onFreeMoveChange = state => events.push(state)
    scene.renderer = {
      domElement: {
        focus: vi.fn(),
        requestPointerLock: () => Promise.reject(new Error('blocked')),
      },
    }
    scene.togglePointerLock()
    await Promise.resolve()
    await Promise.resolve()
    expect(events.at(-1)).toEqual({ active: true, mode: 'drag' })
    scene.togglePointerLock()
    expect(events.at(-1)).toEqual({ active: false, mode: '' })
  })

  it('maps catalog camera targets to actual flights', () => {
    const target = controller()
    const flyTo = vi.fn()
    target.flyTo = flyTo
    target.focusArtwork({ camera: [0, 3, -13.3], target: [0, 3.05, -19.66] })
    expect(flyTo).toHaveBeenCalledOnce()
    expect(flyTo.mock.calls[0][0].toArray()).toEqual([0, 3, -13.3])
    expect(flyTo.mock.calls[0][1].toArray()).toEqual([0, 3.05, -19.66])
  })

  it('distinguishes original paintings from their appreciation podiums', () => {
    const scene = controller()
    const art = { id: 'starry-night', mesh: 'StarryNight' }
    scene.options = { artworks: [art] }
    expect(scene.artworkForObject({ name: 'StarryNight_Artwork' })).toEqual({ art, source: 'artwork' })
    expect(scene.artworkForObject({ name: 'StarryNight_Info_Plaque' })).toEqual({ art, source: 'appreciation' })
    expect(scene.artworkForObject({ name: 'StarryNight_Info_Text', parent: { name: 'StarryNight_Info' } })).toEqual({ art, source: 'appreciation' })
    expect(scene.artworkForObject({ name: 'Marble foundation' })).toBeNull()
  })

  it('opens appreciation and focuses the work when a podium is picked', () => {
    const scene = controller()
    const art = { id: 'starry-night', mesh: 'StarryNight' }
    const artwork = { name: 'StarryNight_Artwork' }
    const info = { name: 'StarryNight_Info' }
    const plaque = { name: 'StarryNight_Info_Plaque', parent: info }
    scene.options = { artworks: [art] }
    scene.model = { getObjectByName: name => ({ StarryNight_Artwork: artwork, StarryNight_Info_Plaque: plaque })[name] }
    scene.renderer = { domElement: { getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 600 }) } }
    scene.camera = {}
    scene.raycaster = { setFromCamera: vi.fn(), intersectObjects: vi.fn(() => [{ object: plaque }]) }
    scene.focusArtwork = vi.fn()
    scene.onSelect = vi.fn()
    scene.pickArtwork({ clientX: 400, clientY: 300 })
    expect(scene.raycaster.intersectObjects).toHaveBeenCalledWith([artwork, plaque], true)
    expect(scene.focusArtwork).toHaveBeenCalledWith(art)
    expect(scene.onSelect).toHaveBeenCalledWith(art, { source: 'appreciation' })
  })
})

describe('curated content and live-service state', () => {
  it('loads seven artworks with bilingual appreciations and six guide chapters', async () => {
    const appreciation = { sections: [{ id: 'overview', title_zh: '作品概览', title_en: 'Overview', text_zh: '中文赏析', text_en: 'English appreciation' }] }
    const data = {
      artworks: Array.from({ length: 7 }, (_, i) => ({ id: `p${i}`, title_zh: '一幅画', title_en: 'A painting', appreciation })),
      chapters: Array.from({ length: 6 }, () => ({})), scenes: { world: {}, gallery: {} },
    }
    globalThis.fetch = vi.fn(async () => ({ ok: true, json: async () => data }))
    const catalog = await loadCurated()
    expect(globalThis.fetch).toHaveBeenCalledWith('/artilus/curated.json', { cache: 'no-cache' })
    expect(catalog.artworks).toHaveLength(7)
    expect(catalog.artworks.every(art => art.appreciation.sections.length > 0 && art.appreciation.sections.every(part => part.text_zh && part.text_en))).toBe(true)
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
