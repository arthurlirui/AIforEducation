import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { ThreeDemo, REDUCED_MOTION, disposeObject } from './engine.js'

function chandelierGlowTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 256
  const ctx = canvas.getContext('2d')
  const gradient = ctx.createRadialGradient(128, 128, 0, 128, 128, 128)
  gradient.addColorStop(0, 'rgba(255,250,230,1)')
  gradient.addColorStop(.18, 'rgba(255,228,172,.85)')
  gradient.addColorStop(.46, 'rgba(255,190,112,.3)')
  gradient.addColorStop(1, 'rgba(255,170,80,0)')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, 256, 256)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

function slotNormal(slot) {
  const ry = slot?.rotation_y || 0
  return new THREE.Vector3(Math.sin(ry), 0, Math.cos(ry))
}

export function fitWithin(aspect, maxWidth, maxHeight) {
  if (!Number.isFinite(aspect) || aspect <= 0) return { width: maxWidth, height: maxHeight }
  if (aspect >= maxWidth / maxHeight) return { width: maxWidth, height: maxWidth / aspect }
  return { width: maxHeight * aspect, height: maxHeight }
}

function formatCents(cents) {
  const value = Number(cents) || 0
  return `¥${(value / 100).toLocaleString('zh-CN', { maximumFractionDigits: value % 100 ? 2 : 0 })}`
}

function labelTexture(lines, { width = 640, height = 220, accent = '#d9c48a', background = 'rgba(18, 34, 36, .92)' } = {}) {
  const canvas = document.createElement('canvas')
  canvas.width = width
  canvas.height = height
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = background
  ctx.fillRect(0, 0, width, height)
  ctx.strokeStyle = accent
  ctx.lineWidth = 4
  ctx.strokeRect(8, 8, width - 16, height - 16)
  const count = lines.length
  lines.forEach((line, index) => {
    const size = index === 0 ? 46 : 34
    ctx.font = `${index === 0 ? '600 ' : ''}${size}px "Segoe UI", "Microsoft YaHei", sans-serif`
    ctx.fillStyle = index === 0 ? '#f7f3ea' : index === 2 ? accent : '#c7d8d2'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    const y = (height / (count + 1)) * (index + 1)
    let text = String(line)
    while (ctx.measureText(text).width > width - 56 && text.length > 4) text = text.slice(0, -2)
    ctx.fillText(text, width / 2, y)
  })
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}

/** Coordinate-safe visitor controller and accessible gallery raycasting. */
export class MuseumScene extends ThreeDemo {
  constructor(container, options = {}) {
    super(container, options)
  }

  setup() {
    const o = this.options
    // Manual WASD / drag-look stays interactive under reduced motion; only
    // automatic motion (fly-to duration, light flicker) is suppressed.
    o.keepInteractiveRendering = true
    this.onStatus = o.onStatus || (() => {})
    this.onSelect = o.onSelect || (() => {})
    this.onSelectInstallation = o.onSelectInstallation || (() => {})
    this.onSelectSlot = o.onSelectSlot || (() => {})
    this.onFreeMoveChange = o.onFreeMoveChange || (() => {})
    this.pointerLocked = false
    this.overlayOpen = false
    this.freeMoveFallback = false
    this.bounds = o.bounds || { x: 8.65, z: 12.45 }
    this.benches = o.benches || []
    this.slots = o.slots || []
    this.installations = o.installations || []
    this.showSlots = Boolean(o.showSlots)
    this.marketGeneration = 0
    this.keys = new Set()
    this.yaw = 0
    this.pitch = .03
    this.walkSpeed = 4.5
    this.flight = null
    this.chandelierTargets = new Set()
    this.chandelierSwing = { angle: 0, velocity: 0, direction: 1, elapsed: null }
    this.raycaster = new THREE.Raycaster()
    this.drag = null
    this.walkTouch = false
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.22
    this.camera.fov = 58
    this.camera.position.set(0, 2.15, 16.6)
    this.camera.updateProjectionMatrix()
    this.scene.background = new THREE.Color('#102d37')
    this.scene.add(new THREE.HemisphereLight(0xe3f1ed, 0x334147, 2.2))
    const key = new THREE.DirectionalLight(0xffe6c4, 2.5)
    key.position.set(-3, 7, 13)
    this.scene.add(key)
    const back = new THREE.PointLight(0x9fcdda, 60, 38, 1.2)
    back.position.set(0, 7, -10)
    this.scene.add(back)
    this.slotGroup = new THREE.Group()
    this.slotGroup.name = 'ArtilusRentableSlots'
    this.installationGroup = new THREE.Group()
    this.installationGroup.name = 'ArtilusGuestInstallations'
    this.scene.add(this.slotGroup, this.installationGroup)
    this.slotPickables = []
    this.installationPickables = []
    this.buildSlotMarkers()
    this.bindControls()
    this.load()
  }

  /* ---------- rentable booths & guest installations ---------- */

  setSlots(slots = [], options = {}) {
    this.slots = slots || []
    if ('show' in options) this.showSlots = Boolean(options.show)
    this.buildSlotMarkers()
  }

  setSlotMarkers(show) {
    this.showSlots = Boolean(show)
    if (this.slotGroup) this.slotGroup.visible = this.showSlots
  }

  setInstallations(installations = []) {
    this.installations = installations || []
    this.buildInstallations()
  }

  clearGroup(group) {
    while (group.children.length) {
      const child = group.children[0]
      group.remove(child)
      disposeObject(child)
    }
  }

  buildSlotMarkers() {
    if (!this.slotGroup) return
    this.clearGroup(this.slotGroup)
    this.slotPickables = []
    const occupied = new Set((this.installations || []).map(item => item.slot_id))
    for (const slot of this.slots || []) {
      if (occupied.has(slot.id)) continue
      const group = new THREE.Group()
      group.position.fromArray(slot.position)
      group.position.addScaledVector(slotNormal(slot), 0.12)
      group.rotation.y = slot.rotation_y || 0
      const geometry = new THREE.PlaneGeometry(slot.width, slot.height)
      const material = new THREE.MeshBasicMaterial({ color: 0x94c9bd, transparent: true, opacity: 0.1, side: THREE.DoubleSide, depthWrite: false })
      const panel = new THREE.Mesh(geometry, material)
      panel.userData.slot = slot
      panel.name = `Slot_${slot.id}`
      const edges = new THREE.LineSegments(
        new THREE.EdgesGeometry(geometry),
        new THREE.LineBasicMaterial({ color: 0xd9c48a, transparent: true, opacity: 0.85 }),
      )
      group.add(panel, edges)
      const price = formatCents(slot.rent_cents_per_day)
      const texture = labelTexture([`可租展位 · ${slot.id.slice(-2)}`, slot.label_zh || slot.label_en, `${price} / 天`], { background: 'rgba(16, 44, 48, .88)' })
      const label = new THREE.Sprite(new THREE.SpriteMaterial({ map: texture, transparent: true }))
      label.position.set(0, slot.height / 2 + 0.55, 0.04)
      label.scale.set(2.1, 0.72, 1)
      group.add(label)
      this.slotGroup.add(group)
      this.slotPickables.push(panel)
    }
    this.slotGroup.visible = this.showSlots
  }

  async buildInstallations() {
    if (!this.installationGroup) return
    const generation = ++this.marketGeneration
    this.clearGroup(this.installationGroup)
    this.installationPickables = []
    this.buildSlotMarkers()
    const loader = new THREE.TextureLoader()
    for (const installation of this.installations || []) {
      const slot = (this.slots || []).find(item => item.id === installation.slot_id) || installation.slot
      if (!slot) continue
      let texture = null
      try {
        texture = await loader.loadAsync(installation.image_url)
      } catch {
        texture = null
      }
      if (this.disposed || generation !== this.marketGeneration) {
        texture?.dispose()
        return
      }
      if (texture) {
        texture.colorSpace = THREE.SRGBColorSpace
        texture.anisotropy = Math.min(8, this.renderer.capabilities?.getMaxAnisotropy?.() || 1)
      }
      const aspect = texture?.image ? texture.image.width / texture.image.height : slot.width / slot.height
      const size = fitWithin(aspect, slot.width, slot.height)
      const group = new THREE.Group()
      group.position.fromArray(slot.position)
      group.position.addScaledVector(slotNormal(slot), 0.28)
      group.rotation.y = slot.rotation_y || 0
      group.name = `Install_${installation.id}`
      group.userData.installation = installation
      group.userData.slot = slot
      const plane = new THREE.Mesh(
        new THREE.PlaneGeometry(size.width, size.height),
        new THREE.MeshStandardMaterial({
          map: texture || null,
          color: texture ? 0xffffff : (installation.fallback_color || 0x2d6d93),
          roughness: 0.72,
          metalness: 0.02,
          emissive: texture ? 0xffffff : 0x000000,
          emissiveMap: texture || null,
          emissiveIntensity: texture ? 0.12 : 0,
        }),
      )
      plane.userData.installation = installation
      const frameMat = new THREE.MeshStandardMaterial({ color: 0x60503b, roughness: 0.36, metalness: 0.45 })
      const goldMat = new THREE.MeshStandardMaterial({ color: 0xb29b62, roughness: 0.3, metalness: 0.65 })
      const pad = 0.16
      const bar = 0.1
      const depth = 0.14
      const bars = [
        { pos: [0, size.height / 2 + pad, 0], scale: [size.width + pad * 2 + bar, bar * 0.9, depth], mat: goldMat },
        { pos: [0, -size.height / 2 - pad, 0], scale: [size.width + pad * 2 + bar, bar * 0.9, depth], mat: goldMat },
        { pos: [-size.width / 2 - pad, 0, 0], scale: [bar * 0.9, size.height + pad * 2, depth], mat: frameMat },
        { pos: [size.width / 2 + pad, 0, 0], scale: [bar * 0.9, size.height + pad * 2, depth], mat: frameMat },
      ]
      for (const spec of bars) {
        const mesh = new THREE.Mesh(new THREE.BoxGeometry(...spec.scale), spec.mat)
        mesh.position.fromArray(spec.pos)
        mesh.userData.installation = installation
        group.add(mesh)
      }
      const sold = installation.status === 'sold'
      const plate = labelTexture([
        installation.title,
        installation.artist_name || 'Artilus Artist',
        `${formatCents(installation.price_cents)} · ${sold ? '已售 SOLD' : '在售 FOR SALE'}`,
      ], { width: 640, height: 220 })
      const plateMesh = new THREE.Mesh(
        new THREE.PlaneGeometry(1.7, 0.585),
        new THREE.MeshBasicMaterial({ map: plate, transparent: true }),
      )
      plateMesh.position.set(0, -size.height / 2 - 0.82, 0.02)
      plateMesh.userData.installation = installation
      group.add(plane, plateMesh)
      this.installationGroup.add(group)
      this.installationPickables.push(plane, plateMesh, ...group.children.filter(child => child.isMesh && child !== plane && child !== plateMesh))
    }
  }

  async load() {
    this.onStatus('loading')
    try {
      const gltf = await new GLTFLoader()
        .setRequestHeader({ 'Cache-Control': 'no-cache' })
        .loadAsync(this.options.model)
      if (this.disposed) {
        gltf.scene.traverse(obj => {
          obj.geometry?.dispose()
          if (obj.material) obj.material.dispose()
        })
        return
      }
      this.model = gltf.scene
      this.model.traverse(obj => {
        if (!obj.isMesh) return
        const materials = Array.isArray(obj.material) ? obj.material : [obj.material]
        const isArtwork = obj.name?.endsWith('_Artwork')
        for (const mat of materials) {
          if (!mat) continue
          const name = mat.name || ''
          if (mat.map && mat.map.colorSpace !== THREE.SRGBColorSpace) mat.map.colorSpace = THREE.SRGBColorSpace
          if (isArtwork && mat.map) {
            mat.emissiveMap = mat.map
            mat.emissive.set('#ffffff')
            mat.emissiveIntensity = .16
            mat.needsUpdate = true
          }
          if (/crystal/i.test(name)) {
            mat.emissiveIntensity = Math.max(mat.emissiveIntensity || 1, .65)
            if ('roughness' in mat) mat.roughness = Math.min(mat.roughness, .1)
            mat.needsUpdate = true
          } else if (/inner warm light/i.test(name)) {
            mat.emissiveIntensity = Math.max(mat.emissiveIntensity || 1, 2.4)
            mat.needsUpdate = true
          }
        }
      })
      this.scene.add(this.model)
      this.setupChandelier()
      this.buildSlotMarkers()
      if ((this.installations || []).length) this.buildInstallations()
      this.updateLook()
      this.update(0)
      this.renderer.render(this.scene, this.camera)
      this.onStatus('ready')
    } catch (error) {
      console.error('Artilus museum scene failed to load', error)
      if (!this.disposed) this.onStatus('error', error.message)
    }
  }

  setupChandelier() {
    this.model.updateMatrixWorld(true)
    this.scene.updateMatrixWorld(true)
    const pivot = new THREE.Group()
    pivot.name = 'ChandelierPendulum'
    pivot.position.set(0, 9.10, 0)
    this.scene.add(pivot)
    this.chandelierGroup = pivot
    // The ceiling rose is mounted to the vault; only the suspended chandelier
    // and its crystal tiers swing around the attachment point.
    const parts = []
    this.model.traverse(obj => {
      if (!obj.isMesh || !obj.name?.startsWith('Chandelier')) return
      this.chandelierTargets.add(obj)
      if (obj.name === 'Chandelier ceiling rose' || obj.name === 'Chandelier rose boss' ||
          /^Chandelier[ _](ceiling[ _]rose|rose[ _]boss|rose[ _](ring|ray))/.test(obj.name)) return
      parts.push(obj)
    })
    // Don't detach nodes while Three.js is still traversing model.children.
    for (const part of parts) pivot.attach(part)
    const core = this.model.getObjectByName('Chandelier_Core')
    const position = core
      ? core.getWorldPosition(new THREE.Vector3())
      : new THREE.Vector3(0, 7.25, 0)
    pivot.worldToLocal(position)
    // Visit raycasting detects every crystal/flame mesh, while the emissive
    // inner lantern and glow follow the same moving parent as the chandelier.
    const lamp = new THREE.PointLight(0xffe0aa, 130, 34, 1.6)
    lamp.position.copy(position)
    lamp.name = 'ChandelierWarmLight'
    this.chandelierBaseIntensity = lamp.intensity
    this.chandelierPhase = 0
    this.chandelierLight = lamp
    pivot.add(lamp)
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({
      map: chandelierGlowTexture(),
      color: 0xffe7bf,
      transparent: true,
      opacity: .76,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    }))
    halo.position.copy(position)
    halo.scale.set(4.4, 4.4, 1)
    halo.name = 'ChandelierGlow'
    this.chandelierGlow = halo
    pivot.add(halo)
  }

  bindControls() {
    const canvas = this.renderer.domElement
    canvas.tabIndex = 0
    canvas.setAttribute('aria-label', 'Interactive museum: WASD to walk, drag to look, click a painting or its information podium, click the chandelier to swing it')
    this.listeners = []
    const listen = (element, name, fn, options) => {
      element.addEventListener(name, fn, options)
      this.listeners.push(() => element.removeEventListener(name, fn, options))
    }
    listen(canvas, 'pointerdown', event => {
      if (event.button !== 0) return
      // Pointer lock already routes look motion through movementX/Y; don't start
      // a drag/click-selection or request pointer capture on the locked canvas.
      if (document.pointerLockElement === canvas) return
      canvas.focus?.({ preventScroll: true })
      this.flight = null
      this.drag = { x: event.clientX, y: event.clientY, startX: event.clientX, startY: event.clientY }
      try { canvas.setPointerCapture?.(event.pointerId) } catch { /* capture unsupported */ }
    })
    listen(canvas, 'pointermove', event => {
      if (document.pointerLockElement === canvas) {
        this.look(event.movementX, event.movementY)
        return
      }
      if (!this.drag) return
      this.look(event.clientX - this.drag.x, event.clientY - this.drag.y)
      this.drag.x = event.clientX
      this.drag.y = event.clientY
    })
    listen(canvas, 'pointerup', event => {
      if (document.pointerLockElement === canvas) return
      if (this.drag) {
        const distance = Math.hypot(event.clientX - this.drag.startX, event.clientY - this.drag.startY)
        this.drag = null
        if (distance < 8) this.pickArtwork(event)
      }
      try {
        if (canvas.hasPointerCapture?.(event.pointerId)) canvas.releasePointerCapture(event.pointerId)
      } catch { /* capture unsupported */ }
    })
    listen(canvas, 'pointercancel', () => { this.drag = null })
    listen(window, 'keydown', event => {
      if (this.overlayOpen) return
      if (event.code === 'Escape' && this.freeMoveFallback) {
        this.exitDragLookFallback()
        return
      }
      if (event.target?.matches('input,textarea,select') || event.ctrlKey || event.metaKey || event.altKey) return
      const key = this.keyName(event.code)
      if (!key) return
      this.keys.add(key)
      this.flight = null
      event.preventDefault()
    })
    listen(window, 'keyup', event => {
      if (this.keyName(event.code)) this.keys.delete(this.keyName(event.code))
    })
    listen(window, 'blur', () => { this.keys.clear(); this.drag = null })
    listen(document, 'pointerlockchange', () => {
      this.drag = null
      const locked = document.pointerLockElement === canvas
      if (locked) canvas.focus?.({ preventScroll: true })
      this.pointerLocked = locked
      this.freeMoveFallback = false
      this.onFreeMoveChange(locked ? { active: true, mode: 'pointer-lock' } : { active: false, mode: '' })
    })
    listen(document, 'pointerlockerror', () => this.useDragLookFallback())
    listen(document, 'visibilitychange', () => { if (document.hidden) this.keys.clear() })
  }

  keyName(code) {
    return ({ KeyW: 'forward', ArrowUp: 'forward', KeyS: 'back', ArrowDown: 'back',
      KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right' })[code]
  }

  look(dx, dy) {
    if (this.overlayOpen) return
    // Direct, user-driven camera look stays available even under reduced motion;
    // only automatic camera flights are shortened elsewhere.
    this.flight = null
    this.yaw += dx * .0034
    this.pitch = THREE.MathUtils.clamp(this.pitch - dy * .0031, -1.26, 1.26)
    this.updateLook()
  }

  updateLook() {
    const direction = new THREE.Vector3(Math.sin(this.yaw) * Math.cos(this.pitch), Math.sin(this.pitch), -Math.cos(this.yaw) * Math.cos(this.pitch))
    this.camera.lookAt(this.camera.position.clone().add(direction))
  }

  useDragLookFallback() {
    if (this.disposed || this.freeMoveFallback) return
    this.freeMoveFallback = true
    this.pointerLocked = false
    this.renderer.domElement.focus?.({ preventScroll: true })
    this.onFreeMoveChange({ active: true, mode: 'drag' })
  }

  exitDragLookFallback() {
    if (!this.freeMoveFallback) return
    this.freeMoveFallback = false
    this.onFreeMoveChange({ active: false, mode: '' })
  }

  togglePointerLock() {
    const canvas = this.renderer.domElement
    if (document.pointerLockElement === canvas) {
      document.exitPointerLock?.()
      return
    }
    if (this.freeMoveFallback) {
      this.exitDragLookFallback()
      return
    }
    canvas.focus?.({ preventScroll: true })
    if (typeof canvas.requestPointerLock !== 'function') {
      this.useDragLookFallback()
      return
    }
    try {
      const pending = canvas.requestPointerLock()
      if (pending && typeof pending.catch === 'function') {
        pending.catch(() => this.useDragLookFallback())
      }
    } catch {
      this.useDragLookFallback()
    }
  }

  setOverlayOpen(open) {
    this.overlayOpen = Boolean(open)
    if (!this.overlayOpen) return
    this.keys.clear()
    this.drag = null
    this.flight = null
    if (document.pointerLockElement === this.renderer.domElement) document.exitPointerLock?.()
  }

  setWalk(key, pressed) {
    if (this.overlayOpen) return
    if (pressed) { this.flight = null; this.keys.add(key) }
    else this.keys.delete(key)
  }

  swingChandelier() {
    const swing = this.chandelierSwing
    swing.direction *= -1
    if (REDUCED_MOTION) {
      // Respect reduced motion: give direct visual feedback without the
      // subsequent large pendulum oscillation.
      swing.angle = swing.direction * .18
      swing.velocity = 0
      swing.elapsed = null
      this.updateChandelierSwing(0)
      return
    }
    swing.elapsed = 0
    swing.velocity = THREE.MathUtils.clamp(swing.velocity + swing.direction * 2.8, -3.4, 3.4)
  }

  updateChandelierSwing(dt) {
    if (!this.chandelierGroup) return
    const swing = this.chandelierSwing
    if (REDUCED_MOTION) {
      this.chandelierGroup.rotation.z = swing.angle
      this.chandelierGroup.rotation.x = swing.angle * .16
      return
    }
    if (swing.elapsed === null) return
    // One click starts a finite sway cycle. The spring follows natural damping
    // first, then a smooth tail-off guarantees an exact, permanent upright stop.
    swing.elapsed += Math.max(0, Math.min(dt || 0, .05)) * 1000
    let remaining = Math.max(0, Math.min(dt || 0, .05))
    while (remaining > 0) {
      const step = Math.min(remaining, 1 / 120)
      swing.velocity += (-7.8 * swing.angle - 1.15 * swing.velocity) * step
      swing.angle += swing.velocity * step
      remaining -= step
    }
    if (Math.abs(swing.angle) < .0005 && Math.abs(swing.velocity) < .005) {
      swing.angle = 0
      swing.velocity = 0
    }
    let angle = swing.angle
    if (swing.elapsed > 4000) {
      const phase = Math.min((swing.elapsed - 4000) / 1600, 1)
      angle *= 1 - phase * phase * (3 - 2 * phase)
    }
    if (swing.elapsed >= 5600) {
      swing.angle = 0
      swing.velocity = 0
      swing.elapsed = null
      angle = 0
    }
    this.chandelierGroup.rotation.z = angle
    this.chandelierGroup.rotation.x = angle * .16
  }

  artworkForObject(object) {
    for (let node = object; node; node = node.parent) {
      for (const art of this.options.artworks || []) {
        if (node.name === `${art.mesh}_Artwork`) return { art, source: 'artwork' }
        if (node.name === `${art.mesh}_Info` || node.name.startsWith(`${art.mesh}_Info_`)) return { art, source: 'appreciation' }
      }
    }
    return null
  }

  pickArtwork(event) {
    const rect = this.renderer.domElement.getBoundingClientRect()
    const point = new THREE.Vector2(
      ((event.clientX - rect.left) / rect.width) * 2 - 1,
      -(event.clientY - rect.top) / rect.height * 2 + 1,
    )
    this.raycaster.setFromCamera(point, this.camera)
    const selectable = [
      ...(this.chandelierTargets || []),
      ...(this.options?.artworks || []).flatMap(art => [
        this.model?.getObjectByName(`${art.mesh}_Artwork`),
        this.model?.getObjectByName(`${art.mesh}_Info_Plaque`),
      ]).filter(Boolean),
      ...(this.installationPickables || []),
      ...(this.showSlots ? (this.slotPickables || []) : []),
    ]
    for (const hit of this.raycaster.intersectObjects(selectable, true)) {
      if (this.chandelierTargets?.has(hit.object)) {
        this.swingChandelier()
        return
      }
      const match = this.artworkForObject(hit.object)
      if (match) { this.focusArtwork(match.art); this.onSelect(match.art, { source: match.source }); return }
      const installation = this.dataForObject(hit.object, 'installation')
      if (installation) {
        const slot = this.dataForObject(hit.object, 'slot') || (this.slots || []).find(item => item.id === installation.slot_id) || installation.slot
        if (slot) this.focusSlot(slot)
        this.onSelectInstallation(installation, slot)
        return
      }
      const slot = this.dataForObject(hit.object, 'slot')
      if (slot) { this.focusSlot(slot); this.onSelectSlot(slot); return }
    }
  }

  dataForObject(object, key) {
    for (let node = object; node; node = node.parent) {
      if (node.userData?.[key]) return node.userData[key]
    }
    return null
  }

  focusArtwork(art) {
    const position = new THREE.Vector3(...art.camera)
    const target = new THREE.Vector3(...art.target)
    this.flyTo(position, target)
  }

  focusSlot(slot) {
    if (!slot) return
    if (slot.camera && slot.target) {
      this.flyTo(new THREE.Vector3(...slot.camera), new THREE.Vector3(...slot.target))
      return
    }
    const normal = slotNormal(slot)
    const target = new THREE.Vector3(...slot.position)
    const position = target.clone().addScaledVector(normal, 4.2)
    position.y = 2.7
    this.flyTo(position, target)
  }

  flyTo(position, target, duration = 1400) {
    this.flight = {
      from: this.camera.position.clone(), to: position.clone(), target: target.clone(),
      yaw: Math.atan2(target.x - position.x, -(target.z - position.z)),
      pitch: Math.atan2(target.y - position.y, Math.hypot(target.x - position.x, target.z - position.z)),
      elapsed: 0, duration: REDUCED_MOTION ? 0 : duration,
    }
  }

  returnToEntrance() {
    this.flyTo(new THREE.Vector3(0, 2.15, 16.6), new THREE.Vector3(0, 2.8, -10))
  }

  allowed(x, z) {
    const r = .34
    if (Math.abs(x) > this.bounds.x - r || Math.abs(z) > this.bounds.z - r) return false
    return !this.benches.some(b => Math.abs(x - b.x) < b.width / 2 + r && Math.abs(z - b.z) < b.depth / 2 + r)
  }

  update(dt) {
    const forward = Number(this.keys.has('forward')) - Number(this.keys.has('back'))
    const right = Number(this.keys.has('right')) - Number(this.keys.has('left'))
    if (forward || right) {
      const len = Math.hypot(right, forward)
      const speed = this.walkSpeed * dt / len
      const x = this.camera.position.x + (Math.sin(this.yaw) * forward + Math.cos(this.yaw) * right) * speed
      const z = this.camera.position.z + (-Math.cos(this.yaw) * forward + Math.sin(this.yaw) * right) * speed
      if (this.allowed(x, this.camera.position.z)) this.camera.position.x = x
      if (this.allowed(this.camera.position.x, z)) this.camera.position.z = z
      this.updateLook()
    }
    if (this.flight) {
      const f = this.flight
      f.elapsed += dt * 1000
      const t = f.duration ? Math.min(1, f.elapsed / f.duration) : 1
      const e = t * t * (3 - 2 * t)
      this.camera.position.lerpVectors(f.from, f.to, e)
      this.yaw = THREE.MathUtils.lerp(this.yaw, f.yaw, e)
      this.pitch = THREE.MathUtils.lerp(this.pitch, f.pitch, e)
      this.updateLook()
      if (t === 1) this.flight = null
    }
    this.updateChandelierSwing(dt)
    if (!REDUCED_MOTION && this.chandelierLight) {
      this.chandelierPhase = (this.chandelierPhase || 0) + (Number.isFinite(dt) ? dt : 0)
      const pulse = 1 + Math.sin(this.chandelierPhase * 2.1) * .025 + Math.sin(this.chandelierPhase * 5.3) * .012
      this.chandelierLight.intensity = this.chandelierBaseIntensity * pulse
      if (this.chandelierGlow) this.chandelierGlow.material.opacity = .74 + Math.sin(this.chandelierPhase * 2.1) * .05
    }
  }

  dispose() {
    this.marketGeneration++
    if (document.pointerLockElement === this.renderer.domElement) document.exitPointerLock?.()
    this.freeMoveFallback = false
    this.pointerLocked = false
    this.onFreeMoveChange?.({ active: false, mode: '' })
    this.listeners?.forEach(remove => remove())
    this.keys.clear()
    this.chandelierLight = null
    this.chandelierGlow = null
    super.dispose()
  }
}
