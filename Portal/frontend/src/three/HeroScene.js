/**
 * HeroScene — 首屏粒子流场: 致敬点彩派与《星月夜》。
 * 两层 Points: 细小星尘 (深蓝夜空) + 大号金点 (波点/星旋),
 * 伪 curl-noise 流场推动, 鼠标产生局部涡旋扰动。
 */
import * as THREE from 'three'
import { ThreeDemo } from './engine.js'

const NIGHT = ['#122a52', '#1d4477', '#2e5f9e', '#7fb3d5']
const GLOW = ['#e8b04b', '#f2d27a', '#f7e6b0', '#c98a2e']

function makePoints(count, size, palette, blending) {
  const geo = new THREE.BufferGeometry()
  const pos = new Float32Array(count * 3)
  const col = new Float32Array(count * 3)
  const c = new THREE.Color()
  for (let i = 0; i < count; i++) {
    pos[i * 3] = (Math.random() - 0.5) * 60
    pos[i * 3 + 1] = (Math.random() - 0.5) * 34
    pos[i * 3 + 2] = (Math.random() - 0.5) * 26
    c.set(palette[(Math.random() * palette.length) | 0])
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b
  }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3))
  const mat = new THREE.PointsMaterial({
    size,
    vertexColors: true,
    transparent: true,
    opacity: 0.9,
    depthWrite: false,
    blending,
    sizeAttenuation: true,
  })
  return new THREE.Points(geo, mat)
}

export class HeroScene extends ThreeDemo {
  constructor(container) {
    super(container)
    this.pointer = { x: 0, y: 0, active: false }
    this._onMove = (e) => {
      const rect = this.container.getBoundingClientRect()
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
      this.pointer.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1)
      this.pointer.active = true
    }
    this._onLeave = () => { this.pointer.active = false }
    container.addEventListener('pointermove', this._onMove)
    container.addEventListener('pointerleave', this._onLeave)
  }

  setup() {
    this.camera.position.set(0, 0, 30)
    this.camera.lookAt(0, 0, 0)
    this.scene.fog = new THREE.FogExp2(0x0a0a0f, 0.012)

    this.dust = makePoints(9000, 0.09, NIGHT, THREE.NormalBlending)
    this.dots = makePoints(1400, 0.34, GLOW, THREE.AdditiveBlending)
    this.scene.add(this.dust, this.dots)
    this._t = 0
  }

  update(dt) {
    this._t += dt
    const t = this._t
    const apply = (points, swirl) => {
      const arr = points.geometry.attributes.position.array
      const px = this.pointer.active ? this.pointer.x * 26 : 0
      const py = this.pointer.active ? this.pointer.y * 14 : 0
      for (let i = 0; i < arr.length; i += 3) {
        const x = arr[i], y = arr[i + 1]
        // 伪 curl-noise: 两组正交旋转场的叠加
        let vx = Math.sin(y * 0.14 + t * 0.5) + 0.6 * Math.cos(y * 0.32 - t * 0.3)
        let vy = Math.sin(x * 0.12 - t * 0.4) + 0.6 * Math.cos(x * 0.28 + t * 0.36)
        // 鼠标涡旋: 距离越近扰动越强
        const dx = x - px, dy = y - py
        const d2 = dx * dx + dy * dy
        if (this.pointer.active && d2 < 220) {
          const s = (swirl * dt * 40) / (1 + d2 * 0.06)
          vx += -dy * s * 0.12
          vy += dx * s * 0.12
        }
        arr[i] += vx * dt * 1.15
        arr[i + 1] += vy * dt * 1.15
        // 越界回绕
        if (arr[i] > 30) arr[i] = -30; else if (arr[i] < -30) arr[i] = 30
        if (arr[i + 1] > 17) arr[i + 1] = -17; else if (arr[i + 1] < -17) arr[i + 1] = 17
      }
      points.geometry.attributes.position.needsUpdate = true
    }
    apply(this.dust, 1)
    apply(this.dots, 1.8)
    this.camera.position.x = Math.sin(t * 0.08) * 1.6
    this.camera.position.y = Math.cos(t * 0.06) * 1.0
    this.camera.lookAt(0, 0, 0)
  }

  dispose() {
    this.container.removeEventListener('pointermove', this._onMove)
    this.container.removeEventListener('pointerleave', this._onLeave)
    super.dispose()
  }
}
