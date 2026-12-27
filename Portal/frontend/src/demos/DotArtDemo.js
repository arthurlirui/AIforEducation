/**
 * DotArtDemo — 交互式波点艺术生成器 (DotArtKit 的浏览器缩影)。
 * 程序化密度场 (南瓜 + 月亮) → 五种流派布局 (seurat/stipple/vogel/benday/polka)
 * + 深度即半径映射; 呼吸动画 + 指针扰动。
 */

export const STYLES = ['seurat', 'stipple', 'vogel', 'benday', 'polka']

export const PALETTES = [
  {
    id: 'night', bg: '#0d1022', dots: ['#e8b04b', '#f2d27a'], hi: '#f7f0d8',
    name_zh: '星夜金', name_en: 'Starry night gold', name_de: 'Sternennacht-Gold', name_ar: 'ذهب الليل المرصّع بالنجوم',
  },
  {
    id: 'red', bg: '#0e0a0a', dots: ['#d4403a', '#e87a56'], hi: '#f2e6dc',
    name_zh: '朱砂', name_en: 'Cinnabar', name_de: 'Zinnober', name_ar: 'زنجفر',
  },
  {
    id: 'teal', bg: '#08131a', dots: ['#4ecdc4', '#8fd8c9'], hi: '#e6f4f1',
    name_zh: '青瓷', name_en: 'Celadon', name_de: 'Celadon', name_ar: 'سيلادون',
  },
  {
    id: 'mono', bg: '#101010', dots: ['#f2f0ea', '#b8b5ac'], hi: '#ffffff',
    name_zh: '水墨', name_en: 'Ink wash', name_de: 'Tusche', name_ar: 'حبر مائي',
  },
]

// 密度场: 南瓜 (5 个椭圆瓣) + 月亮, 归一化坐标
const BLOBS = [
  { x: 0.46, y: 0.64, rx: 0.23, ry: 0.19, w: 1.0, kind: 'pumpkin' },
  { x: 0.42, y: 0.64, rx: 0.13, ry: 0.175, w: 0.9, kind: 'pumpkin' },
  { x: 0.50, y: 0.64, rx: 0.13, ry: 0.18, w: 0.95, kind: 'pumpkin' },
  { x: 0.36, y: 0.66, rx: 0.085, ry: 0.15, w: 0.8, kind: 'pumpkin' },
  { x: 0.56, y: 0.66, rx: 0.085, ry: 0.15, w: 0.8, kind: 'pumpkin' },
  { x: 0.46, y: 0.46, rx: 0.035, ry: 0.05, w: 1.0, kind: 'stem' },
  { x: 0.80, y: 0.20, rx: 0.075, ry: 0.075, w: 1.2, kind: 'moon' },
]

export function fieldAt(nx, ny) {
  // 返回 {inside, depth}: inside 判定 + 深度 (0 远景..1 近景, 用于半径映射)
  let sum = 0
  let isPumpkin = 0
  for (const b of BLOBS) {
    const dx = (nx - b.x) / b.rx
    const dy = (ny - b.y) / b.ry
    let d2 = dx * dx + dy * dy
    if (d2 < 0.001) d2 = 0.001
    const v = (b.w * b.w) / d2
    sum += v
    if (b.kind === 'pumpkin' && v > 1) isPumpkin = 1
  }
  if (sum < 1) return { inside: false, depth: 0 }
  // 深度: 南瓜中心最“近”, 边缘/月亮为远景
  const dp = Math.hypot((nx - 0.46) * 1.6, (ny - 0.64)) / 0.32
  const depth = isPumpkin ? Math.max(0, Math.min(1, 1.15 - dp)) * 0.85 + 0.15 : 0.18
  return { inside: true, depth }
}

export class DotArtDemo {
  constructor(canvas) {
    this.canvas = canvas
    this.ctx = canvas.getContext('2d')
    this.style = 'stipple'
    this.palette = PALETTES[0]
    this.pointer = { x: -999, y: -999 }
    this._t = 0
    this._raf = null
    this.points = []

    this._onMove = (e) => {
      const r = canvas.getBoundingClientRect()
      this.pointer.x = e.clientX - r.left
      this.pointer.y = e.clientY - r.top
    }
    this._onLeave = () => { this.pointer.x = -999; this.pointer.y = -999 }
    canvas.addEventListener('pointermove', this._onMove)
    canvas.addEventListener('pointerleave', this._onLeave)

    this.resize()
    this.regenerate()
  }

  setStyle(s) {
    if (STYLES.includes(s)) {
      this.style = s
      this.regenerate()
      this.frame() // 立即重绘一帧, 不等 rAF 循环
    }
  }
  setPalette(id) {
    const p = PALETTES.find((x) => x.id === id)
    if (p) {
      this.palette = p
      this.regenerate()
      this.frame()
    }
  }
  static get styles() { return STYLES }
  static get palettes() { return PALETTES }

  resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2)
    const w = this.canvas.clientWidth || 600
    const h = this.canvas.clientHeight || 380
    this.canvas.width = w * dpr
    this.canvas.height = h * dpr
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    this.w = w
    this.h = h
  }

  regenerate() {
    this.resize()
    const pts = []
    const { w, h } = this
    const { ctx } = this

    if (this.style === 'benday') {
      const gap = Math.max(9, Math.min(w, h) / 46)
      for (let y = gap / 2; y < h; y += gap) {
        for (let x = gap / 2; x < w; x += gap) {
          const f = fieldAt(x / w, y / h)
          if (f.inside) pts.push(this._mk(x, y, gap * 0.34 * (0.45 + f.depth)))
        }
      }
    } else if (this.style === 'vogel') {
      // 黄金叶序螺旋
      const GA = Math.PI * (3 - Math.sqrt(5))
      const R = Math.hypot(w, h) / 2
      const c = Math.max(4, Math.min(w, h) / 150)
      for (let i = 1; i < 5200; i++) {
        const r = c * Math.sqrt(i)
        if (r > R) break
        const a = i * GA
        const x = w / 2 + Math.cos(a) * r
        const y = h / 2 + Math.sin(a) * r * 0.72
        if (x < 0 || x > w || y < 0 || y > h) continue
        const f = fieldAt(x / w, y / h)
        if (f.inside) pts.push(this._mk(x, y, c * 0.62 * (0.5 + f.depth)))
      }
    } else {
      // dart-throwing 加权采样 (seurat 松散 / stipple 带最小间距 / polka 双峰)
      const target = this.style === 'seurat' ? 2600 : 1500
      const minDist = this.style === 'stipple' ? Math.max(7, Math.min(w, h) / 64) : 3
      const grid = Math.ceil(Math.max(w, h) / minDist) + 2
      const cell = new Array(grid * grid).fill(false)
      let tries = 0
      while (pts.length < target && tries < target * 60) {
        tries++
        const x = Math.random() * w
        const y = Math.random() * h
        const f = fieldAt(x / w, y / h)
        if (!f.inside) continue
        const gx = Math.floor(x / minDist), gy = Math.floor(y / minDist)
        if (cell[gx + gy * grid]) continue
        cell[gx + gy * grid] = true
        let r
        if (this.style === 'polka') {
          // 草间弥生双峰: 大点/小点二值
          r = Math.random() < 0.4 ? minDist * 1.7 : minDist * 0.5
        } else {
          r = minDist * (0.42 + f.depth * 0.65)
        }
        pts.push(this._mk(x, y, r))
      }
    }
    // 上下文仅用于测量; 派生色板索引
    ctx.fillStyle = this.palette.bg
    this.points = pts
    this._t = 0
    this.frame() // 同步画一帧: 引擎尚未 start (或 rAF 被节流) 时也立即有画面
  }

  _mk(x, y, r) {
    return { x, y, r, phase: Math.random() * Math.PI * 2, big: Math.random() < 0.5 }
  }

  start() {
    this.frame() // 先画一帧 (隐藏页 rAF 节流时也保证有内容)
    if (this._raf !== null) return
    const loop = () => {
      this.frame()
      this._raf = requestAnimationFrame(loop)
    }
    this._raf = requestAnimationFrame(loop)
  }

  stop() {
    if (this._raf !== null) { cancelAnimationFrame(this._raf); this._raf = null }
  }

  frame() {
    this._t += 0.016
    const { ctx, w, h } = this
    const pal = this.palette
    ctx.fillStyle = pal.bg
    ctx.fillRect(0, 0, w, h)

    // 底纹: 细网格暗示画布
    ctx.strokeStyle = 'rgba(255,255,255,0.03)'
    ctx.lineWidth = 1
    for (let gx = 0; gx < w; gx += 40) { ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, h); ctx.stroke() }

    for (const p of this.points) {
      // 呼吸
      const br = 1 + Math.sin(this._t * 1.4 + p.phase) * 0.08
      // 指针扰动: 斥力
      const dx = p.x - this.pointer.x, dy = p.y - this.pointer.y
      const d2 = dx * dx + dy * dy
      let ox = 0, oy = 0
      if (d2 < 3600) {
        const d = Math.sqrt(d2) || 1
        const push = (60 - d) / 60 * 9
        ox = (dx / d) * push
        oy = (dy / d) * push
      }
      const r = p.r * br
      // 色彩: seurat 用互补抖动, polka 用双色, 其余主色 + 高光
      let color
      if (this.style === 'seurat') color = p.big ? pal.dots[0] : pal.dots[1]
      else if (this.style === 'polka') color = p.r > 8 ? pal.dots[0] : pal.hi
      else color = pal.dots[p.big ? 0 : 1]
      ctx.fillStyle = color
      ctx.globalAlpha = this.style === 'seurat' ? 0.82 : 0.95
      ctx.beginPath()
      ctx.arc(p.x + ox, p.y + oy, Math.max(0.5, r), 0, Math.PI * 2)
      ctx.fill()
    }
    ctx.globalAlpha = 1
  }

  dispose() {
    this.stop()
    this.canvas.removeEventListener('pointermove', this._onMove)
    this.canvas.removeEventListener('pointerleave', this._onLeave)
  }
}
