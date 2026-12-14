/**
 * LayeredPaintingDemo — 程序化多层视差油画 (零图片依赖, 呼应 ArtRealm3D 程序化渲染)。
 * CanvasTexture 生成 5 个 RGBA 画层 (天空涡旋/星月/远山/柏树/村庄),
 * 各层独立 z 轴 + 鼠标视差 + 呼吸浮动 + 缓慢镜头漂移。
 * preset: 'oil'      — 暖调夜空 + 无框 (油画动态化)
 *         'artrealm' — 星月夜蓝调 + 博物馆墙面 + 画框 (艺境)
 */
import * as THREE from 'three'
import { ThreeDemo } from './engine.js'

const PALETTES = {
  oil: {
    skyTop: '#2b1a3d', skyBottom: '#d98b4a',
    swirl: ['#f2c46b', '#e8934b', '#c9624e'], stars: '#f7e6b0',
    hills: ['#3d2a4f', '#2a1c38'], cypress: '#1d1428', village: '#f2d27a',
    backdrop: null,
  },
  artrealm: {
    skyTop: '#0d1b45', skyBottom: '#1d4477',
    swirl: ['#e8b04b', '#f2d27a', '#7fb3d5'], stars: '#f7f0d8',
    hills: ['#12295a', '#0d1b3d'], cypress: '#0a1428', village: '#f2d27a',
    backdrop: '#101018',
  },
}

function layerCanvas(draw) {
  const cv = document.createElement('canvas')
  cv.width = 1024
  cv.height = 768
  draw(cv.getContext('2d'), cv.width, cv.height)
  return cv
}

function drawSky(ctx, w, h, pal) {
  const g = ctx.createLinearGradient(0, 0, 0, h)
  g.addColorStop(0, pal.skyTop)
  g.addColorStop(1, pal.skyBottom)
  ctx.fillStyle = g
  ctx.fillRect(0, 0, w, h)
  // 涡旋笔触: 同心圆弧, 粗细与透明度渐变
  for (let s = 0; s < 3; s++) {
    const cx = w * (0.3 + s * 0.22), cy = h * (0.3 + s * 0.08)
    for (let i = 0; i < 26; i++) {
      ctx.beginPath()
      ctx.strokeStyle = pal.swirl[i % pal.swirl.length]
      ctx.globalAlpha = 0.16 + 0.1 * Math.sin(i * 0.7)
      ctx.lineWidth = 3 + (i % 4)
      const r = 8 + i * 7
      const a0 = i * 0.9 + s * 2
      ctx.arc(cx, cy, r, a0, a0 + 1.6 + Math.sin(i) * 0.6)
      ctx.stroke()
    }
  }
  ctx.globalAlpha = 1
}

function drawStars(ctx, w, h, pal) {
  ctx.fillStyle = pal.stars
  for (let i = 0; i < 90; i++) {
    const x = Math.random() * w, y = Math.random() * h * 0.62
    const r = Math.random() * 2.2 + 0.6
    ctx.globalAlpha = 0.35 + Math.random() * 0.6
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill()
  }
  // 月亮
  ctx.globalAlpha = 1
  ctx.fillStyle = pal.swirl[1]
  ctx.beginPath(); ctx.arc(w * 0.82, h * 0.16, 44, 0, Math.PI * 2); ctx.fill()
  ctx.fillStyle = pal.skyTop
  ctx.beginPath(); ctx.arc(w * 0.845, h * 0.145, 40, 0, Math.PI * 2); ctx.fill()
}

function drawHills(ctx, w, h, pal) {
  for (let k = 0; k < 2; k++) {
    ctx.fillStyle = pal.hills[k]
    ctx.beginPath()
    ctx.moveTo(0, h)
    const base = h * (0.68 + k * 0.1)
    for (let x = 0; x <= w; x += 16) {
      const y = base + Math.sin(x * 0.006 + k * 2.4) * 46 + Math.sin(x * 0.017 + k) * 18
      ctx.lineTo(x, y)
    }
    ctx.lineTo(w, h); ctx.closePath(); ctx.fill()
  }
}

function drawCypress(ctx, w, h, pal) {
  ctx.fillStyle = pal.cypress
  const flame = (cx, hgt, wid) => {
    ctx.beginPath()
    ctx.moveTo(cx, h - hgt)
    for (let i = 0; i <= 20; i++) {
      const t = i / 20
      const y = h - hgt + t * hgt
      const ww = wid * Math.sin(t * Math.PI * 0.62 + 0.34) * (1 - t * 0.25)
      ctx.lineTo(cx + ww * Math.sin(t * 9), y)
    }
    for (let i = 20; i >= 0; i--) {
      const t = i / 20
      const y = h - hgt + t * hgt
      const ww = wid * Math.sin(t * Math.PI * 0.62 + 0.34) * (1 - t * 0.25)
      ctx.lineTo(cx - ww * Math.sin(t * 9 + 0.6), y)
    }
    ctx.closePath(); ctx.fill()
  }
  flame(w * 0.13, h * 0.72, 46)
  flame(w * 0.21, h * 0.55, 30)
  flame(w * 0.075, h * 0.44, 24)
}

function drawVillage(ctx, w, h, pal) {
  for (let i = 0; i < 9; i++) {
    const bw = 26 + Math.random() * 34
    const bh = 20 + Math.random() * 30
    const x = w * 0.32 + i * (w * 0.052) + Math.random() * 10
    const y = h * 0.82 - bh
    ctx.fillStyle = '#141020'
    ctx.fillRect(x, y, bw, bh)
    // 尖顶
    ctx.beginPath()
    ctx.moveTo(x - 4, y); ctx.lineTo(x + bw / 2, y - bh * 0.55); ctx.lineTo(x + bw + 4, y)
    ctx.closePath(); ctx.fill()
    // 亮窗
    ctx.fillStyle = pal.village
    ctx.globalAlpha = 0.85
    ctx.fillRect(x + bw * 0.22, y + bh * 0.4, 6, 7)
    if (Math.random() > 0.5) ctx.fillRect(x + bw * 0.6, y + bh * 0.5, 5, 6)
    ctx.globalAlpha = 1
  }
}

export class LayeredPaintingDemo extends ThreeDemo {
  /**
   * @param {HTMLElement} container
   * @param {{preset?: 'oil'|'artrealm'}} opts
   */
  constructor(container, opts = {}) {
    super(container, opts)
    this.preset = opts.preset || 'oil'
    this.pointer = { x: 0, y: 0 }
    this._onMove = (e) => {
      const rect = this.container.getBoundingClientRect()
      this.pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
      this.pointer.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1)
    }
    this._onLeave = () => { this.pointer.x = 0; this.pointer.y = 0 }
    container.addEventListener('pointermove', this._onMove)
    container.addEventListener('pointerleave', this._onLeave)
  }

  setup() {
    const pal = PALETTES[this.options.preset || 'oil']
    this.camera.position.set(0, 0, 15)
    this.camera.lookAt(0, 0, 0)
    this.scene.fog = new THREE.FogExp2(0x0a0a0f, 0.02)

    if (pal.backdrop) {
      // artrealm: 博物馆墙面 + 射灯
      const wall = new THREE.Mesh(
        new THREE.PlaneGeometry(80, 48),
        new THREE.MeshStandardMaterial({ color: pal.backdrop, roughness: 0.95 }),
      )
      wall.position.z = -16
      this.scene.add(wall)
      this.scene.add(new THREE.SpotLight(0xfff2d0, 120, 60, 0.55, 0.6, 1.4).translateY(14))
    }
    this.scene.add(new THREE.AmbientLight(0xffffff, 1.2))

    const defs = [
      { draw: drawSky, z: -7, par: 0.25 },
      { draw: drawStars, z: -5.6, par: 0.4 },
      { draw: drawHills, z: -3.6, par: 0.7 },
      { draw: drawVillage, z: -2.2, par: 0.9 },
      { draw: drawCypress, z: -0.6, par: 1.25 },
    ]
    this.layers = defs.map(({ draw, z, par }, i) => {
      const tex = new THREE.CanvasTexture(layerCanvas((c, w, h) => draw(c, w, h, pal)))
      tex.colorSpace = THREE.SRGBColorSpace
      const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false })
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(15, 11.25), mat)
      mesh.position.z = z
      this.scene.add(mesh)
      return { mesh, z, par, baseY: 0, phase: i * 1.7 }
    })

    if (this.options.preset === 'artrealm') {
      // 画框 (PaintingScene 同款四杆)
      const frameMat = new THREE.MeshStandardMaterial({ color: 0x1b1712, roughness: 0.85 })
      const fw = 16.2, fh = 12.4, ft = 0.4
      const bars = [
        [0, fh / 2, fw, ft], [0, -fh / 2, fw, ft],
        [-fw / 2, 0, ft, fh], [fw / 2, 0, ft, fh],
      ]
      for (const [x, y, bw, bh] of bars) {
        const bar = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, 0.5), frameMat)
        bar.position.set(x, y, 0.4)
        this.scene.add(bar)
      }
    }
    this._t = 0
  }

  update(dt) {
    this._t += dt
    // 视差: 指针驱动 + 缓慢自动漂移
    const driftX = Math.sin(this._t * 0.12) * 0.35 + this.pointer.x * 1.1
    const driftY = Math.cos(this._t * 0.09) * 0.2 + this.pointer.y * 0.55
    for (const l of this.layers) {
      l.mesh.position.x = driftX * l.par * 0.55
      l.mesh.position.y = l.baseY + driftY * l.par * 0.35 + Math.sin(this._t * 0.5 + l.phase) * 0.05
    }
    this.camera.position.x = driftX * 0.4
    this.camera.position.y = driftY * 0.3
    this.camera.lookAt(0, 0, -2)
  }

  dispose() {
    this.container.removeEventListener('pointermove', this._onMove)
    this.container.removeEventListener('pointerleave', this._onLeave)
    super.dispose()
  }
}
