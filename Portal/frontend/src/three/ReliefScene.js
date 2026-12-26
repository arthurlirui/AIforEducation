import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js'
import { ThreeDemo, REDUCED_MOTION, disposeObject } from './engine.js'

const STYLES = {
  original: { exposure: 1.18, roughness: 0.78, depth: 1, tint: 0xffffff },
  impasto: { exposure: 1.28, roughness: 0.55, depth: 1.45, tint: 0xffffff },
  moonlit: { exposure: 0.92, roughness: 0.7, depth: 1.1, tint: 0x9fb6dd },
}

/** Algorithmic 3D relief generated from the luminance of an artwork image, exportable as GLB. */
export class ReliefScene extends ThreeDemo {
  constructor(container, options = {}) {
    super(container, options)
  }

  setup() {
    const o = this.options
    this.onStatus = o.onStatus || (() => {})
    this.state = {
      depth: Number(o.depth) || 0.78,
      detail: Number(o.detail) || 96,
      style: STYLES[o.style] ? o.style : 'original',
    }
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = STYLES[this.state.style].exposure
    this.camera.fov = 42
    this.camera.position.set(0.2, 1.1, 5.8)
    this.camera.updateProjectionMatrix()
    this.scene.background = new THREE.Color('#0f2b34')
    this.scene.add(new THREE.HemisphereLight(0xe3f1ed, 0x223b43, 1.6))
    const key = new THREE.DirectionalLight(0xffe6c4, 2.3)
    key.position.set(-3, 4.5, 5)
    this.scene.add(key)
    const rim = new THREE.PointLight(0x8ecfe0, 30, 18, 1.4)
    rim.position.set(3, 1.6, -3)
    this.scene.add(rim)
    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.enableDamping = true
    this.controls.dampingFactor = 0.08
    this.controls.enablePan = false
    this.controls.minDistance = 2.5
    this.controls.maxDistance = 10
    this.controls.minPolarAngle = 0.5
    this.controls.maxPolarAngle = Math.PI * 0.62
    this.controls.target.set(0, 0, 0)
    this.root = new THREE.Group()
    this.scene.add(this.root)
    this.loadSource(o.image)
  }

  async loadSource(src) {
    if (!src) return
    this.onStatus('loading')
    try {
      const image = await new Promise((resolve, reject) => {
        const img = new Image()
        if (!String(src).startsWith('data:')) img.crossOrigin = 'anonymous'
        img.onload = () => resolve(img)
        img.onerror = () => reject(new Error('image could not be loaded'))
        img.src = src
      })
      if (this.disposed) return
      const maxEdge = 720
      const scale = Math.min(1, maxEdge / Math.max(image.naturalWidth, image.naturalHeight))
      const width = Math.max(2, Math.round(image.naturalWidth * scale))
      const height = Math.max(2, Math.round(image.naturalHeight * scale))
      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height
      const ctx = canvas.getContext('2d', { willReadFrequently: true })
      ctx.drawImage(image, 0, 0, width, height)
      this.canvas = canvas
      this.pixels = ctx.getImageData(0, 0, width, height).data
      this.aspect = width / height
      this.buildRelief()
      this.onStatus('ready')
    } catch (error) {
      if (!this.disposed) this.onStatus('error', error.message)
    }
  }

  sampleLuminance(u, v) {
    const canvas = this.canvas
    if (!canvas || !this.pixels) return 0.5
    const x = Math.min(canvas.width - 1, Math.max(0, Math.round(u * (canvas.width - 1))))
    const y = Math.min(canvas.height - 1, Math.max(0, Math.round((1 - v) * (canvas.height - 1))))
    const i = (y * canvas.width + x) * 4
    const r = this.pixels[i] / 255
    const g = this.pixels[i + 1] / 255
    const b = this.pixels[i + 2] / 255
    return 0.299 * r + 0.587 * g + 0.114 * b
  }

  buildRelief() {
    if (!this.canvas) return
    disposeObject(this.root)
    while (this.root.children.length) this.root.remove(this.root.children[0])
    const aspect = this.aspect || 1
    const maxW = 4.0
    const maxH = 3.2
    let width = maxW
    let height = maxW / aspect
    if (height > maxH) { height = maxH; width = maxH * aspect }
    const style = STYLES[this.state.style]
    const detail = Math.max(32, Math.min(192, this.state.detail))
    const segX = Math.round(detail)
    const segY = Math.max(32, Math.min(200, Math.round(detail / aspect)))
    const geometry = new THREE.PlaneGeometry(width, height, segX, segY)
    const position = geometry.attributes.position
    const uv = geometry.attributes.uv
    const depth = this.state.depth * style.depth
    for (let i = 0; i < position.count; i++) {
      const u = uv.getX(i)
      const v = uv.getY(i)
      const lum = this.sampleLuminance(u, v)
      // Slight edge-preserving curve so mid-tones stay readable while highlights rise.
      const shaped = (lum - 0.5) * 1.55
      position.setZ(i, shaped * depth)
    }
    position.needsUpdate = true
    geometry.computeVertexNormals()
    const texture = new THREE.CanvasTexture(this.canvas)
    texture.colorSpace = THREE.SRGBColorSpace
    texture.anisotropy = Math.min(8, this.renderer.capabilities?.getMaxAnisotropy?.() || 1)
    const material = new THREE.MeshStandardMaterial({
      map: texture,
      color: style.tint,
      roughness: style.roughness,
      metalness: 0.04,
      side: THREE.DoubleSide,
    })
    const group = new THREE.Group()
    const mesh = new THREE.Mesh(geometry, material)
    mesh.name = 'ArtilusRelief'
    const back = new THREE.Mesh(
      new THREE.BoxGeometry(width + 0.28, height + 0.28, 0.1),
      new THREE.MeshStandardMaterial({ color: 0x1b2424, roughness: 0.62, metalness: 0.18 }),
    )
    back.position.z = -Math.max(0.12, depth * 0.75)
    back.name = 'ReliefBackboard'
    group.add(back, mesh)
    const bronze = new THREE.MeshStandardMaterial({ color: 0x60503b, roughness: 0.34, metalness: 0.55 })
    const gold = new THREE.MeshStandardMaterial({ color: 0xb29b62, roughness: 0.28, metalness: 0.68 })
    const pad = 0.15
    const bar = 0.11
    const depthFrame = 0.16
    const bars = [
      { pos: [0, height / 2 + pad, 0], scale: [width + pad * 2 + bar, bar, depthFrame], mat: gold },
      { pos: [0, -height / 2 - pad, 0], scale: [width + pad * 2 + bar, bar, depthFrame], mat: gold },
      { pos: [-width / 2 - pad, 0, 0], scale: [bar, height + pad * 2, depthFrame], mat: bronze },
      { pos: [width / 2 + pad, 0, 0], scale: [bar, height + pad * 2, depthFrame], mat: bronze },
    ]
    for (const spec of bars) {
      const barMesh = new THREE.Mesh(new THREE.BoxGeometry(...spec.scale), spec.mat)
      barMesh.position.fromArray(spec.pos)
      barMesh.position.z = -0.02
      barMesh.name = 'ReliefFrame'
      group.add(barMesh)
    }
    this.reliefMesh = mesh
    this.reliefGroup = group
    this.reliefSize = { width, height }
    this.root.add(group)
    this.renderer.toneMappingExposure = style.exposure
    this.update(0)
    this.renderer.render(this.scene, this.camera)
  }

  configure({ depth, detail, style } = {}) {
    let rebuild = false
    if (depth !== undefined && Number.isFinite(Number(depth))) this.state.depth = Number(depth)
    if (detail !== undefined && Number(detail) !== this.state.detail) { this.state.detail = Number(detail); rebuild = true }
    if (style !== undefined && STYLES[style] && style !== this.state.style) { this.state.style = style; rebuild = true }
    if (this.canvas) this.buildRelief()
    else if (rebuild) this.buildRelief()
  }

  async exportGLB() {
    if (!this.reliefGroup) throw new Error('relief is not ready')
    const exporter = new GLTFExporter()
    const buffer = await exporter.parseAsync(this.reliefGroup, { binary: true, onlyVisible: true })
    return new Blob([buffer], { type: 'model/gltf-binary' })
  }

  async exportPNG() {
    this.renderer.render(this.scene, this.camera)
    return new Promise((resolve, reject) => {
      this.renderer.domElement.toBlob(blob => blob ? resolve(blob) : reject(new Error('canvas export failed')), 'image/png')
    })
  }

  update(dt) {
    if (REDUCED_MOTION) {
      this.controls.update()
      return
    }
    this.controls.update()
    if (this.reliefGroup && !this.controls.active) {
      // Very gentle idle float keeps the relief's depth legible without distracting motion.
      this.reliefGroup.rotation.y = Math.sin(performance.now() / 3200) * 0.06
    }
  }

  dispose() {
    this.controls?.dispose()
    super.dispose()
  }
}
