import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { MuseumScene, fitWithin } from '../../src/three/MuseumScene.js'
import { useMarketStore } from '../../src/stores/market.js'

function controller() {
  return Object.assign(Object.create(MuseumScene.prototype), {
    bounds: { x: 8.65, z: 12.45 },
    benches: [],
    keys: new Set(), flight: null,
  })
}

function response(data) {
  return { ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => data }
}

beforeEach(() => {
  setActivePinia(createPinia())
  localStorage.clear()
})

describe('gallery booths and installations', () => {
  it('fits guest artwork into booth bounds preserving aspect ratio', () => {
    expect(fitWithin(1, 3, 2)).toEqual({ width: 2, height: 2 })
    expect(fitWithin(2, 3, 2)).toEqual({ width: 3, height: 1.5 })
    expect(fitWithin(Infinity, 3, 2)).toEqual({ width: 3, height: 2 })
  })

  it('resolves installation and slot data through ancestor userData', () => {
    const scene = controller()
    const installation = { id: 'inst-1', slot_id: 'booth-01' }
    const slot = { id: 'booth-01', camera: [-4, 3, 9], target: [-9, 3, 9] }
    const group = { userData: { installation, slot }, parent: null }
    const mesh = { userData: {}, parent: group }
    expect(scene.dataForObject(mesh, 'installation')).toBe(installation)
    expect(scene.dataForObject(mesh, 'slot')).toBe(slot)
    expect(scene.dataForObject(mesh, 'missing')).toBeNull()
  })

  it('focuses a booth camera when a rentable slot is selected', () => {
    const scene = controller()
    const flyTo = vi.fn()
    scene.flyTo = flyTo
    scene.focusSlot({ id: 'booth-06', position: [0, 3, 13.6], rotation_y: Math.PI, camera: [0, 2.7, 8.2], target: [0, 3, 13.6] })
    expect(flyTo).toHaveBeenCalledOnce()
    expect(flyTo.mock.calls[0][0].toArray()).toEqual([0, 2.7, 8.2])
    expect(flyTo.mock.calls[0][1].toArray()).toEqual([0, 3, 13.6])
  })

  it('derives a booth camera from slot position when no preset exists', () => {
    const scene = controller()
    const flyTo = vi.fn()
    scene.flyTo = flyTo
    scene.focusSlot({ id: 'booth-01', position: [-9.56, 3, 9.9], rotation_y: Math.PI / 2 })
    const [position, target] = flyTo.mock.calls[0]
    expect(position.x).toBeCloseTo(-5.36)
    expect(position.y).toBe(2.7)
    expect(target.x).toBeCloseTo(-9.56)
  })
})

describe('market store', () => {
  it('loads slots and gallery through bootstrap and treats sandbox payment as metadata', async () => {
    globalThis.fetch = vi.fn(async input => {
      if (String(input).includes('/api/market/slots')) {
        return response({ slots: [{ id: 'booth-01', available: true }], currency: 'CNY', min_days: 1, max_days: 90, days_presets: [7, 14, 30], payment_mode: 'sandbox' })
      }
      if (String(input).includes('/api/market/gallery')) return response([])
      throw new Error(`unexpected ${input}`)
    })
    const store = useMarketStore()
    await store.bootstrap()
    expect(store.ready).toBe(true)
    expect(store.slots).toHaveLength(1)
    expect(store.meta.payment_mode).toBe('sandbox')
  })

  it('registers, persists the token and logs out cleanly', async () => {
    globalThis.fetch = vi.fn(async (input, options) => {
      if (String(input).includes('/api/market/auth/register')) {
        expect(JSON.parse(options.body).email).toBe('artist@example.com')
        return response({ token: 'tok_123', user: { id: 'u1', name: 'Artist', email: 'artist@example.com' } })
      }
      return response({})
    })
    const store = useMarketStore()
    await store.register({ email: 'artist@example.com', name: 'Artist', password: 'artilus-pass-1' })
    expect(store.isLoggedIn).toBe(true)
    expect(localStorage.getItem('artilus-market-token')).toBe('tok_123')
    store.logout()
    expect(store.isLoggedIn).toBe(false)
    expect(localStorage.getItem('artilus-market-token')).toBeNull()
  })

  it('surfaces readable errors and keeps the store usable', async () => {
    globalThis.fetch = vi.fn(async () => ({
      ok: false, status: 409, headers: { get: () => 'application/json' }, json: async () => ({ detail: '该展位已被占用' }),
    }))
    const store = useMarketStore()
    await expect(store.register({ email: 'a@b.com', name: 'A', password: 'artilus-pass-1' })).rejects.toThrow('该展位已被占用')
    expect(store.user).toBeNull()
  })
})
