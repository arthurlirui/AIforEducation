import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { ThreeDemo } from './engine.js'

const VIEWS = {
  overview: { pos: [23, 15, 35], target: [-1, 6, -11] },
  cypress: { pos: [-1, 9, 16], target: [-9, 7, 0] },
  village: { pos: [9, 5.8, 12], target: [-1, 4.2, -12] },
  sky: { pos: [-5, 8, 15], target: [0, 23, -29] },
  expanded: { pos: [34, 19, 30], target: [4, 7, -21] },
}

/** Same Blender world for free exploration and curated camera paths. */
export class PaintingWorldScene extends ThreeDemo {
  constructor(container, options = {}) { super(container, options) }
  setup() {
    this.status = this.options.onStatus || (() => {})
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.25
    this.camera.fov = 48
    this.camera.position.fromArray(VIEWS.overview.pos)
    this.camera.updateProjectionMatrix()
    this.scene.background = new THREE.Color('#112c48')
    this.scene.add(new THREE.HemisphereLight(0xd7eafa, 0x15343e, 2.0))
    const key = new THREE.DirectionalLight(0xc9ddff, 1.9)
    key.position.set(10, 20, 12)
    this.scene.add(key)
    const fill = new THREE.DirectionalLight(0xffd6a0, .5)
    fill.position.set(-10, 7, -4)
    this.scene.add(fill)
    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    this.controls.dampingFactor = .075
    this.controls.minDistance = 5
    this.controls.maxDistance = 106
    this.controls.maxPolarAngle = Math.PI * .9
    this.controls.target.fromArray(VIEWS.overview.target)
    this.controls.addEventListener('start', () => { this.flight = null })
    this.controls.update()
    this.load()
  }

  async load() {
    this.status('loading')
    try {
      const model = (await new GLTFLoader().loadAsync(this.options.model)).scene
      if (this.disposed) return
      model.traverse(obj => {
        if (!obj.isMesh) return
        const materials = Array.isArray(obj.material) ? obj.material : [obj.material]
        for (const mat of materials) {
          if (!mat?.map) continue
          mat.map.colorSpace = THREE.SRGBColorSpace
          mat.emissiveMap = mat.map
          mat.emissive.set('#ffffff')
          mat.emissiveIntensity = .12
          mat.needsUpdate = true
        }
      })
      this.scene.add(model)
      this.model = model
      this.status('ready')
    } catch (error) {
      if (!this.disposed) this.status('error', error.message)
    }
  }

  setView(name) {
    const view = VIEWS[name] || VIEWS.overview
    this.flight = {
      from: this.camera.position.clone(), targetFrom: this.controls.target.clone(),
      to: new THREE.Vector3(...view.pos), targetTo: new THREE.Vector3(...view.target), elapsed: 0,
    }
  }

  setExpanded(enabled) { this.setView(enabled ? 'expanded' : 'overview') }

  setStyle(name) {
    if (name === 'warm') this.renderer.toneMappingExposure = 1.45
    else if (name === 'moonlit') this.renderer.toneMappingExposure = .8
    else this.renderer.toneMappingExposure = 1.25
  }

  update(dt) {
    if (this.flight) {
      const f = this.flight
      f.elapsed += dt * 1000
      const t = Math.min(1, f.elapsed / 1500)
      const e = t * t * (3 - 2 * t)
      this.camera.position.lerpVectors(f.from, f.to, e)
      this.controls.target.lerpVectors(f.targetFrom, f.targetTo, e)
      if (t === 1) this.flight = null
    }
    this.controls.update()
  }

  dispose() {
    this.controls?.dispose()
    super.dispose()
  }
}

export { VIEWS as WORLD_VIEWS }
