import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { ThreeDemo, REDUCED_MOTION } from './engine.js'

/** Coordinate-safe visitor controller and accessible gallery raycasting. */
export class MuseumScene extends ThreeDemo {
  constructor(container, options = {}) {
    super(container, options)
  }

  setup() {
    const o = this.options
    this.onStatus = o.onStatus || (() => {})
    this.onSelect = o.onSelect || (() => {})
    this.bounds = o.bounds || { x: 8.65, z: 12.45 }
    this.benches = o.benches || []
    this.keys = new Set()
    this.yaw = 0
    this.pitch = .03
    this.walkSpeed = 4.5
    this.flight = null
    this.raycaster = new THREE.Raycaster()
    this.drag = null
    this.walkTouch = false
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.22
    this.camera.fov = 58
    this.camera.position.set(0, 2.15, 10.6)
    this.camera.updateProjectionMatrix()
    this.scene.background = new THREE.Color('#102d37')
    this.scene.add(new THREE.HemisphereLight(0xe3f1ed, 0x334147, 2.0))
    const key = new THREE.DirectionalLight(0xffe6c4, 2.5)
    key.position.set(-3, 7, 9)
    this.scene.add(key)
    const back = new THREE.PointLight(0x9fcdda, 46, 24, 1.2)
    back.position.set(0, 6.5, -7)
    this.scene.add(back)
    this.bindControls()
    this.load()
  }

  async load() {
    this.onStatus('loading')
    try {
      const gltf = await new GLTFLoader().loadAsync(this.options.model)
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
        for (const mat of materials) {
          if (!mat?.map) continue
          mat.map.colorSpace = THREE.SRGBColorSpace
          mat.emissiveMap = mat.map
          mat.emissive.set('#ffffff')
          mat.emissiveIntensity = .16
          mat.needsUpdate = true
        }
      })
      this.scene.add(this.model)
      this.updateLook()
      this.update(0)
      this.renderer.render(this.scene, this.camera)
      this.onStatus('ready')
    } catch (error) {
      if (!this.disposed) this.onStatus('error', error.message)
    }
  }

  bindControls() {
    const canvas = this.renderer.domElement
    canvas.tabIndex = 0
    canvas.setAttribute('aria-label', 'Interactive museum: WASD to walk, drag to look, click a painting to visit')
    this.listeners = []
    const listen = (element, name, fn, options) => {
      element.addEventListener(name, fn, options)
      this.listeners.push(() => element.removeEventListener(name, fn, options))
    }
    listen(canvas, 'pointerdown', event => {
      if (event.button !== 0) return
      canvas.focus()
      this.drag = { x: event.clientX, y: event.clientY, startX: event.clientX, startY: event.clientY }
      canvas.setPointerCapture(event.pointerId)
      this.flight = null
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
      if (this.drag) {
        const distance = Math.hypot(event.clientX - this.drag.startX, event.clientY - this.drag.startY)
        this.drag = null
        if (distance < 8) this.pickArtwork(event)
      }
      if (canvas.hasPointerCapture(event.pointerId)) canvas.releasePointerCapture(event.pointerId)
    })
    listen(canvas, 'pointercancel', () => { this.drag = null })
    listen(window, 'keydown', event => {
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
    listen(document, 'pointerlockchange', () => { this.drag = null })
    listen(document, 'visibilitychange', () => { if (document.hidden) this.keys.clear() })
  }

  keyName(code) {
    return ({ KeyW: 'forward', ArrowUp: 'forward', KeyS: 'back', ArrowDown: 'back',
      KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right' })[code]
  }

  look(dx, dy) {
    if (REDUCED_MOTION) return
    this.flight = null
    this.yaw += dx * .0034
    this.pitch = THREE.MathUtils.clamp(this.pitch - dy * .0031, -1.26, 1.26)
    this.updateLook()
  }

  updateLook() {
    const direction = new THREE.Vector3(Math.sin(this.yaw) * Math.cos(this.pitch), Math.sin(this.pitch), -Math.cos(this.yaw) * Math.cos(this.pitch))
    this.camera.lookAt(this.camera.position.clone().add(direction))
  }

  togglePointerLock() {
    if (document.pointerLockElement) document.exitPointerLock()
    else this.renderer.domElement.requestPointerLock?.()
  }

  setWalk(key, pressed) {
    if (pressed) { this.flight = null; this.keys.add(key) }
    else this.keys.delete(key)
  }

  pickArtwork(event) {
    const rect = this.renderer.domElement.getBoundingClientRect()
    const point = new THREE.Vector2(
      ((event.clientX - rect.left) / rect.width) * 2 - 1,
      -(event.clientY - rect.top) / rect.height * 2 + 1,
    )
    this.raycaster.setFromCamera(point, this.camera)
    for (const hit of this.raycaster.intersectObjects(this.options.artworks.map(art => this.model?.getObjectByName(`${art.mesh}_Artwork`)).filter(Boolean), true)) {
      const art = this.options.artworks.find(a => a.mesh === hit.object.name || a.mesh === hit.object.parent?.name)
      if (art) { this.focusArtwork(art); this.onSelect(art); return }
    }
  }

  focusArtwork(art) {
    const position = new THREE.Vector3(...art.camera)
    const target = new THREE.Vector3(...art.target)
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
    this.flyTo(new THREE.Vector3(0, 2.15, 10.6), new THREE.Vector3(0, 2.8, -8))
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
  }

  dispose() {
    this.listeners?.forEach(remove => remove())
    this.keys.clear()
    super.dispose()
  }
}
