/**
 * TerrainDemo — 程序化地形缩微沙盘 (呼应 HistorySandbox)。
 * sin/cos 叠加高度场 → 顶点着色 (海→岸→原野→山), 雾 + 水面,
 * 缓慢自动环绕相机, 指针拖拽可手动旋转, 山巅插旗。
 */
import * as THREE from 'three'
import { ThreeDemo } from './engine.js'

const HEIGHT_COLORS = [
  { h: 0.0, c: new THREE.Color('#16324f') },  // 海
  { h: 0.18, c: new THREE.Color('#2e5f77') }, // 浅滩
  { h: 0.24, c: new THREE.Color('#8fae6b') }, // 岸
  { h: 0.45, c: new THREE.Color('#5c7a48') }, // 原野
  { h: 0.68, c: new THREE.Color('#8a7f6a') }, // 高地
  { h: 0.86, c: new THREE.Color('#c9c2b4') }, // 峰
]

function heightAt(x, y) {
  let h = 0
  h += Math.sin(x * 0.55) * Math.cos(y * 0.45) * 0.45
  h += Math.sin(x * 0.21 + 1.7) * Math.cos(y * 0.3 + 0.6) * 0.35
  h += Math.sin(x * 1.3 + y * 0.9) * 0.08
  h += Math.sin((x + y) * 0.08) * 0.25
  return (h + 1) / 2 // 0..1
}

function lerpColor(t) {
  for (let i = 0; i < HEIGHT_COLORS.length - 1; i++) {
    const a = HEIGHT_COLORS[i], b = HEIGHT_COLORS[i + 1]
    if (t <= b.h) {
      const k = Math.max(0, (t - a.h) / (b.h - a.h))
      return a.c.clone().lerp(b.c, k)
    }
  }
  return HEIGHT_COLORS[HEIGHT_COLORS.length - 1].c.clone()
}

export class TerrainDemo extends ThreeDemo {
  constructor(container) {
    super(container)
    this.orbit = { angle: 0.6, dist: 26, dragging: false, lastX: 0, autoSpeed: 0.1 }
    this._onDown = (e) => { this.orbit.dragging = true; this.orbit.lastX = e.clientX }
    this._onUp = () => { this.orbit.dragging = false }
    this._onMove = (e) => {
      if (!this.orbit.dragging) return
      this.orbit.angle -= (e.clientX - this.orbit.lastX) * 0.006
      this.orbit.lastX = e.clientX
    }
    container.addEventListener('pointerdown', this._onDown)
    window.addEventListener('pointerup', this._onUp)
    window.addEventListener('pointermove', this._onMove)
  }

  setup() {
    this.camera.position.set(0, 16, 26)
    this.camera.lookAt(0, 0, 0)
    this.scene.fog = new THREE.FogExp2(0x0a0f14, 0.018)
    this.scene.add(new THREE.AmbientLight(0xffffff, 0.85))
    const key = new THREE.DirectionalLight(0xffe8c0, 1.4)
    key.position.set(14, 22, 8)
    this.scene.add(key)

    // 地形
    const SIZE = 30, SEG = 110
    const geo = new THREE.PlaneGeometry(SIZE, SIZE, SEG, SEG)
    geo.rotateX(-Math.PI / 2)
    const pos = geo.attributes.position
    const colors = new Float32Array(pos.count * 3)
    let peak = { x: 0, z: 0, h: -1 }
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i)
      const t = heightAt(x, z)
      const y = Math.max(0, (t - 0.24) * 8.5) // 低于海岸线压平为海床
      pos.setY(i, y)
      const c = lerpColor(t)
      colors[i * 3] = c.r; colors[i * 3 + 1] = c.g; colors[i * 3 + 2] = c.b
      if (t > peak.h) peak = { x, z, h: t }
    }
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3))
    geo.computeVertexNormals()
    this.scene.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
      vertexColors: true, roughness: 0.95, flatShading: true,
    })))

    // 水面
    const water = new THREE.Mesh(
      new THREE.PlaneGeometry(60, 60),
      new THREE.MeshStandardMaterial({
        color: 0x1d4477, transparent: true, opacity: 0.55, roughness: 0.25, metalness: 0.1,
      }),
    )
    water.rotation.x = -Math.PI / 2
    water.position.y = 0.05
    this.water = water
    this.scene.add(water)

    // 山巅旗帜 (推演方的“阵营标记”)
    const flagGroup = new THREE.Group()
    const spots = []
    for (let i = 0; i < 4; i++) {
      let best = { x: 0, z: 0, h: -1 }
      for (let k = 0; k < 60; k++) {
        const x = (Math.random() - 0.5) * 26
        const z = (Math.random() - 0.5) * 26
        const t = heightAt(x, z)
        const y = Math.max(0, (t - 0.24) * 8.5)
        if (y > best.h && !spots.some((s) => Math.hypot(s.x - x, s.z - z) < 7)) best = { x, z, h: y }
      }
      if (best.h > 1.2) spots.push(best)
    }
    const flagColors = [0xc2586b, 0xe8b04b, 0x4ecdc4, 0x9a7bd1]
    spots.forEach((s, i) => {
      const pole = new THREE.Mesh(
        new THREE.CylinderGeometry(0.06, 0.06, 2.6, 6),
        new THREE.MeshStandardMaterial({ color: 0xd8d2c4 }),
      )
      pole.position.set(s.x, s.h + 1.3, s.z)
      const flag = new THREE.Mesh(
        new THREE.PlaneGeometry(1.2, 0.7),
        new THREE.MeshStandardMaterial({ color: flagColors[i % 4], side: THREE.DoubleSide }),
      )
      flag.position.set(s.x + 0.62, s.h + 2.25, s.z)
      flagGroup.add(pole, flag)
    })
    this.scene.add(flagGroup)
    this._t = 0
  }

  update(dt) {
    this._t += dt
    if (!this.orbit.dragging) this.orbit.angle += dt * this.orbit.autoSpeed
    const d = this.orbit.dist
    this.camera.position.set(Math.sin(this.orbit.angle) * d, 15 + Math.sin(this._t * 0.2) * 1.2, Math.cos(this.orbit.angle) * d)
    this.camera.lookAt(0, 1.5, 0)
  }

  dispose() {
    this.container.removeEventListener('pointerdown', this._onDown)
    window.removeEventListener('pointerup', this._onUp)
    window.removeEventListener('pointermove', this._onMove)
    super.dispose()
  }
}
