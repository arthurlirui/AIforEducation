/**
 * PatternDemo — 傅里叶谐波纹样动画 (AIforChinesePatterns 的缩影)。
 * r(θ) = R·(1 + Σ aₖ·sin(nₖθ + φₖ)), nₖ 为对称数 folds 的倍数 → 玫瑰纹。
 * 一支"笔"沿曲线渐次描画, 完成后驻留、淡出, 再生成新纹样; 点击立即换新。
 */

import { i18n, t } from '../i18n.js'

export class PatternDemo {
  constructor(canvas) {
    this.canvas = canvas
    this.ctx = canvas.getContext('2d')
    this._raf = null
    this._t = 0
    this._onClick = () => this.newPattern()
    canvas.addEventListener('pointerdown', this._onClick)
    this.resize()
    this.newPattern()
  }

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

  newPattern() {
    this.folds = 5 + ((Math.random() * 6) | 0) // 5..10 重对称
    const harmonics = []
    const count = 2 + ((Math.random() * 2) | 0)
    for (let i = 0; i < count; i++) {
      harmonics.push({
        n: this.folds * (1 + ((Math.random() * 2) | 0)),
        a: 0.08 + Math.random() * 0.16,
        phase: Math.random() * Math.PI * 2,
      })
    }
    this.harmonics = harmonics
    this._t = 0
    this._alpha = 1
    this._state = 'draw' // draw → hold → fade → (新纹样)
  }

  radiusAt(theta, R) {
    let v = 1
    for (const h of this.harmonics) v += h.a * Math.sin(h.n * theta + h.phase)
    return R * v
  }

  frame() {
    this._t += 0.016
    const { ctx, w, h } = this
    const cx = w / 2, cy = h / 2
    const R = Math.min(w, h) * 0.34

    ctx.fillStyle = '#0d0b0e'
    ctx.fillRect(0, 0, w, h)

    // 辅助: 对称辐条 + 外接圆 (淡淡的结构感)
    ctx.save()
    ctx.globalAlpha = 0.12
    ctx.strokeStyle = '#d4553f'
    ctx.lineWidth = 1
    for (let i = 0; i < this.folds; i++) {
      const a = (i / this.folds) * Math.PI * 2
      ctx.beginPath()
      ctx.moveTo(cx, cy)
      ctx.lineTo(cx + Math.cos(a) * R * 1.3, cy + Math.sin(a) * R * 1.3)
      ctx.stroke()
    }
    ctx.beginPath()
    ctx.arc(cx, cy, R * 1.18, 0, Math.PI * 2)
    ctx.strokeStyle = 'rgba(232,176,75,0.35)'
    ctx.stroke()
    ctx.restore()

    // 状态推进: 渐次描画 → 驻留 1.6s → 淡出 0.8s
    const drawDur = 3.2, holdDur = 1.6, fadeDur = 0.8
    if (this._state === 'draw' && this._t > drawDur) this._state = 'hold'
    if (this._state === 'hold' && this._t > drawDur + holdDur) this._state = 'fade'
    if (this._state === 'fade' && this._t > drawDur + holdDur + fadeDur) this.newPattern()

    const progress =
      this._state === 'draw' ? this._t / drawDur
      : this._state === 'hold' ? 1
      : 1
    const alpha =
      this._state === 'fade' ? 1 - (this._t - drawDur - holdDur) / fadeDur : 1

    // 纹样主体: 双层描边 (金底 + 朱砂主笔)
    const drawPass = (scale, color, width) => {
      ctx.beginPath()
      const steps = 240
      const end = Math.PI * 2 * progress
      for (let i = 0; i <= steps; i++) {
        const theta = (i / steps) * end
        const r = this.radiusAt(theta, R) * scale
        const x = cx + Math.cos(theta) * r
        const y = cy + Math.sin(theta) * r
        if (i === 0) ctx.moveTo(x, y)
        else ctx.lineTo(x, y)
      }
      if (progress >= 1) ctx.closePath()
      ctx.strokeStyle = color
      ctx.lineWidth = width
      ctx.globalAlpha = alpha
      ctx.stroke()
      ctx.globalAlpha = 1
    }
    drawPass(1.06, 'rgba(232,176,75,0.5)', 5)
    drawPass(1.0, '#d4553f', 2.2)

    // 笔尖光点
    if (this._state === 'draw') {
      const theta = Math.PI * 2 * progress
      const r = this.radiusAt(theta, R)
      const x = cx + Math.cos(theta) * r
      const y = cy + Math.sin(theta) * r
      ctx.fillStyle = '#f7e6b0'
      ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.fill()
      ctx.globalAlpha = 0.35
      ctx.beginPath(); ctx.arc(x, y, 10, 0, Math.PI * 2); ctx.fill()
      ctx.globalAlpha = 1
    }

    // 中心印款
    ctx.fillStyle = 'rgba(242,226,220,0.6)'
    ctx.font = '11px "Cascadia Code", Consolas, monospace'
    ctx.textAlign = 'center'
    ctx.direction = i18n.lang === 'ar' ? 'rtl' : 'ltr'
    ctx.fillText(t('demo.pattern.summary', { folds: this.folds, count: this.harmonics.length }), cx, h - 12)
  }

  start() {
    this.frame() // 先画一帧 (隐藏页 rAF 节流时也保证有内容)
    if (this._raf !== null) return
    const loop = () => { this.frame(); this._raf = requestAnimationFrame(loop) }
    this._raf = requestAnimationFrame(loop)
  }

  stop() {
    if (this._raf !== null) { cancelAnimationFrame(this._raf); this._raf = null }
  }

  dispose() {
    this.stop()
    this.canvas.removeEventListener('pointerdown', this._onClick)
  }
}
