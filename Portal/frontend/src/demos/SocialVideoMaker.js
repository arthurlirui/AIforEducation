/** 9:16 social-video renderer + MediaRecorder exporter (pure Canvas, no external service). */

const W = 1080
const H = 1920

export function loadCanvasImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    if (!String(src).startsWith('data:')) img.crossOrigin = 'anonymous'
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('image could not be loaded'))
    img.src = src
  })
}

function clamp(value, min = 0, max = 1) {
  return Math.min(max, Math.max(min, value))
}
function ease(t) {
  return t * t * (3 - 2 * t)
}
function roundedRectPath(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}
function wrapLines(ctx, text, maxWidth) {
  const lines = []
  const paragraphs = String(text || '').split('\n')
  for (const paragraph of paragraphs) {
    const chars = Array.from(paragraph)
    let line = ''
    for (const char of chars) {
      if (ctx.measureText(line + char).width > maxWidth && line) {
        lines.push(line)
        line = char
      } else line += char
    }
    if (line) lines.push(line)
  }
  return lines.slice(0, 4)
}
function drawWrapped(ctx, text, x, y, { maxWidth, size, lineHeight, weight = '600', family = '"Georgia", "Songti SC", serif', color = '#f7f3ea', align = 'left', maxLines = 4 }) {
  ctx.save()
  ctx.font = `${weight} ${size}px ${family}`
  ctx.fillStyle = color
  ctx.textAlign = align
  ctx.textBaseline = 'top'
  const lines = wrapLines(ctx, text, maxWidth).slice(0, maxLines)
  lines.forEach((line, index) => ctx.fillText(line, x, y + index * lineHeight))
  ctx.restore()
  return lines.length
}
function drawCover(ctx, img, x, y, w, h, { zoom = 1, panX = 0, panY = 0 } = {}) {
  const iw = img.naturalWidth || img.width
  const ih = img.naturalHeight || img.height
  const scale = Math.max(w / iw, h / ih) * zoom
  const dw = iw * scale
  const dh = ih * scale
  const dx = x + (w - dw) / 2 + panX * (dw - w) / 2
  const dy = y + (h - dh) / 2 + panY * (dh - h) / 2
  ctx.drawImage(img, dx, dy, dw, dh)
}
function paletteOf(options) {
  const base = Array.isArray(options.palette) && options.palette.length ? options.palette : []
  const fallback = ['#0b1b3f', '#163b46', '#4a7fb5', '#f5d76e', '#d47b5e']
  return [...base, ...fallback].slice(0, 5)
}

export class SocialVideoMaker {
  constructor(canvas, options = {}) {
    this.canvas = canvas
    this.canvas.width = W
    this.canvas.height = H
    this.ctx = canvas.getContext('2d')
    this.options = {
      image: '', title: '', subtitle: '', template: 'kenburns', duration: 6, locale: 'zh',
      artist: '', palette: [], ...options,
    }
    this.image = null
    this.playing = false
    this.recording = false
    this.time = 0
    this._raf = null
    this._start = 0
    this._recorder = null
    this._recordDone = null
    this._chunks = []
  }

  async prepare() {
    this.image = await loadCanvasImage(this.options.image)
    this.draw(0)
    return this
  }

  update(options = {}) {
    Object.assign(this.options, options)
    if (this.image) this.draw(Math.min(this.time, this.options.duration))
  }

  /* ---------- drawing ---------- */

  draw(time = 0) {
    const ctx = this.ctx
    const img = this.image
    if (!ctx) return
    this.time = time
    const duration = Math.max(1, Number(this.options.duration) || 6)
    const p = clamp(time / duration)
    const palette = paletteOf(this.options)
    ctx.save()
    ctx.clearRect(0, 0, W, H)
    if (!img) {
      const gradient = ctx.createLinearGradient(0, 0, W, H)
      gradient.addColorStop(0, '#0b2028')
      gradient.addColorStop(1, '#173e46')
      ctx.fillStyle = gradient
      ctx.fillRect(0, 0, W, H)
      ctx.restore()
      return
    }
    const template = this.options.template
    if (template === 'brush') this.drawBrush(ctx, img, p, palette)
    else if (template === 'kinetic') this.drawKinetic(ctx, img, p, palette)
    else if (template === 'bokeh') this.drawBokeh(ctx, img, p, palette)
    else this.drawKenBurns(ctx, img, p, palette)
    this.drawChrome(ctx, p, palette)
    ctx.restore()
  }

  drawKenBurns(ctx, img, p, palette) {
    const zoom = 1.05 + ease(p) * 0.2
    ctx.fillStyle = '#0b1b3f'
    ctx.fillRect(0, 0, W, H)
    drawCover(ctx, img, 0, 0, W, H, { zoom, panX: (p - 0.5) * 0.18, panY: Math.sin(p * Math.PI) * 0.08 })
    const shade = ctx.createLinearGradient(0, H * 0.48, 0, H)
    shade.addColorStop(0, 'rgba(6, 21, 28, 0)')
    shade.addColorStop(0.55, 'rgba(6, 21, 28, .55)')
    shade.addColorStop(1, 'rgba(6, 21, 28, .94)')
    ctx.fillStyle = shade
    ctx.fillRect(0, 0, W, H)
    const appear = ease(clamp((p - 0.12) / 0.3))
    ctx.save()
    ctx.globalAlpha = appear
    ctx.translate(0, (1 - appear) * 46)
    drawWrapped(ctx, this.options.title, 84, H - 560, { maxWidth: W - 168, size: 108, lineHeight: 124, maxLines: 3 })
    drawWrapped(ctx, this.options.subtitle, 84, H - 300, { maxWidth: W - 168, size: 38, lineHeight: 54, weight: '400', family: '"Segoe UI", "Microsoft YaHei", sans-serif', color: '#d7e4de', maxLines: 3 })
    ctx.restore()
  }

  drawBrush(ctx, img, p, palette) {
    ctx.fillStyle = palette[0]
    ctx.fillRect(0, 0, W, H)
    const bands = 16
    const bandH = H / bands
    for (let i = 0; i < bands; i++) {
      const local = clamp(p * 1.65 - (i / bands) * 0.62)
      if (local <= 0) continue
      const wave = Math.sin((i / bands) * Math.PI * 2 + p * 8) * 18
      const visibleH = bandH * ease(local)
      ctx.save()
      ctx.beginPath()
      ctx.rect(0, i * bandH + (bandH - visibleH) * 0.5, W, visibleH)
      ctx.clip()
      drawCover(ctx, img, wave, 0, W, H, { zoom: 1.08 + p * 0.08 })
      ctx.restore()
      ctx.fillStyle = palette[i % palette.length]
      ctx.globalAlpha = 0.22 * (1 - local)
      ctx.fillRect(0, i * bandH + bandH / 2 - 4, W * (1 - local), 8)
      ctx.globalAlpha = 1
    }
    const shade = ctx.createLinearGradient(0, H * 0.62, 0, H)
    shade.addColorStop(0, 'rgba(6, 21, 28, 0)')
    shade.addColorStop(1, 'rgba(6, 21, 28, .9)')
    ctx.fillStyle = shade
    ctx.fillRect(0, 0, W, H)
    const appear = ease(clamp((p - 0.45) / 0.3))
    if (appear > 0) {
      ctx.save()
      ctx.globalAlpha = appear
      ctx.translate(0, (1 - appear) * 70)
      drawWrapped(ctx, this.options.title, 84, H - 520, { maxWidth: W - 168, size: 124, lineHeight: 136, maxLines: 2 })
      drawWrapped(ctx, this.options.subtitle, 84, H - 260, { maxWidth: W - 168, size: 38, lineHeight: 54, weight: '400', family: '"Segoe UI", "Microsoft YaHei", sans-serif', color: '#d7e4de', maxLines: 2 })
      ctx.restore()
    }
  }

  drawKinetic(ctx, img, p, palette) {
    const gradient = ctx.createLinearGradient(0, 0, W, H)
    gradient.addColorStop(0, '#0a1c26')
    gradient.addColorStop(1, palette[1] || '#163b46')
    ctx.fillStyle = gradient
    ctx.fillRect(0, 0, W, H)
    const gap = 14
    const colW = (W - gap * 2) / 3
    for (let i = 0; i < 3; i++) {
      const x = i * (colW + gap)
      const shiftY = (i === 0 ? -1 : i === 2 ? 1 : 0) * ease(clamp(p / 0.6)) * 120 + Math.sin(p * Math.PI * 2 + i) * 8
      ctx.save()
      ctx.beginPath()
      ctx.rect(x, 0, colW, H)
      ctx.clip()
      drawCover(ctx, img, x, shiftY - 90, colW, H + 180, { zoom: 1.22 + p * 0.1, panX: (i - 1) * 0.7 })
      ctx.restore()
      ctx.fillStyle = 'rgba(6,21,28,.16)'
      ctx.fillRect(x, 0, colW, H)
    }
    const align = ease(clamp((p - 0.35) / 0.3))
    ctx.fillStyle = `rgba(6, 21, 28, ${0.35 * align})`
    ctx.fillRect(0, 0, W, H)
    const appear = ease(clamp((p - 0.25) / 0.3))
    ctx.save()
    ctx.globalAlpha = appear
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.font = '700 142px "Georgia", "Songti SC", serif'
    ctx.lineWidth = 14
    ctx.strokeStyle = 'rgba(8, 24, 30, .8)'
    const lines = wrapLines(ctx, this.options.title, W - 150).slice(0, 2)
    lines.forEach((line, index) => {
      const y = H * 0.42 + index * 156
      ctx.strokeText(line, W / 2, y)
      ctx.fillStyle = '#f7f3ea'
      ctx.fillText(line, W / 2, y)
    })
    ctx.restore()
    const dots = palette.length
    for (let i = 0; i < dots; i++) {
      const d = ease(clamp((p - 0.45 - i * 0.05) / 0.2))
      ctx.beginPath()
      ctx.fillStyle = palette[i]
      ctx.globalAlpha = d
      ctx.arc(W / 2 + (i - (dots - 1) / 2) * 74, H * 0.66, 22 * d, 0, Math.PI * 2)
      ctx.fill()
      ctx.globalAlpha = 1
    }
    drawWrapped(ctx, this.options.subtitle, W / 2, H * 0.72, { maxWidth: W - 220, size: 40, lineHeight: 58, weight: '400', family: '"Segoe UI", "Microsoft YaHei", sans-serif', color: '#d7e4de', align: 'center', maxLines: 3 })
  }

  drawBokeh(ctx, img, p, palette) {
    const gradient = ctx.createLinearGradient(0, 0, 0, H)
    gradient.addColorStop(0, palette[0] || '#0b1b3f')
    gradient.addColorStop(1, palette[1] || '#163b46')
    ctx.fillStyle = gradient
    ctx.fillRect(0, 0, W, H)
    for (let i = 0; i < 7; i++) {
      const color = palette[(i + 2) % palette.length]
      const cx = W / 2 + Math.sin(p * Math.PI * 2 * 0.6 + i * 1.7) * 340
      const cy = H * 0.52 + Math.cos(p * Math.PI * 2 * 0.45 + i * 1.3) * 560
      const radius = 170 + (i % 3) * 90
      const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, radius)
      glow.addColorStop(0, `${color}cc`)
      glow.addColorStop(1, `${color}00`)
      ctx.fillStyle = glow
      ctx.beginPath()
      ctx.arc(cx, cy, radius, 0, Math.PI * 2)
      ctx.fill()
    }
    const float = Math.sin(p * Math.PI * 2) * 14
    const frameW = 880
    const frameH = 1100
    const fx = (W - frameW) / 2
    const fy = 260 + float
    ctx.save()
    ctx.shadowColor = 'rgba(0,0,0,.5)'
    ctx.shadowBlur = 70
    ctx.shadowOffsetY = 34
    ctx.fillStyle = '#f7f3ea'
    roundedRectPath(ctx, fx - 22, fy - 22, frameW + 44, frameH + 44, 26)
    ctx.fill()
    ctx.restore()
    ctx.save()
    roundedRectPath(ctx, fx, fy, frameW, frameH, 12)
    ctx.clip()
    drawCover(ctx, img, fx, fy, frameW, frameH, { zoom: 1.04 + p * 0.08 })
    ctx.restore()
    const appear = ease(clamp((p - 0.15) / 0.35))
    ctx.save()
    ctx.globalAlpha = appear
    ctx.fillStyle = '#f7f3ea'
    ctx.font = '600 84px "Georgia", "Songti SC", serif'
    ctx.textAlign = 'center'
    const titleLines = wrapLines(ctx, this.options.title, W - 180).slice(0, 2)
    titleLines.forEach((line, i) => ctx.fillText(line, W / 2, H - 360 + i * 98))
    ctx.restore()
    drawWrapped(ctx, this.options.subtitle, W / 2, H - 190, { maxWidth: W - 220, size: 36, lineHeight: 50, weight: '400', family: '"Segoe UI", "Microsoft YaHei", sans-serif', color: '#d7e4de', align: 'center', maxLines: 2 })
  }

  drawChrome(ctx, p, palette) {
    ctx.save()
    ctx.fillStyle = 'rgba(247, 243, 234, .86)'
    ctx.font = '600 26px "Segoe UI", "Microsoft YaHei", sans-serif'
    ctx.textBaseline = 'middle'
    ctx.textAlign = 'left'
    ctx.fillText('ARTILUS · REMIX STUDIO', 68, 84)
    ctx.textAlign = 'right'
    ctx.fillStyle = 'rgba(247, 243, 234, .62)'
    ctx.font = '400 24px "Segoe UI", "Microsoft YaHei", sans-serif'
    ctx.fillText('9:16 · ART IN MOTION', W - 68, 84)
    ctx.restore()
    // Bottom progress bar
    const margin = 68
    ctx.fillStyle = 'rgba(247, 243, 234, .24)'
    roundedRectPath(ctx, margin, H - 78, W - margin * 2, 8, 4)
    ctx.fill()
    ctx.fillStyle = palette[3] || '#f5d76e'
    roundedRectPath(ctx, margin, H - 78, Math.max(8, (W - margin * 2) * p), 8, 4)
    ctx.fill()
  }

  /* ---------- playback & export ---------- */

  play() {
    if (this.playing || !this.image) return
    this.playing = true
    this._start = performance.now() - this.time * 1000
    this._tick()
  }

  pause() {
    this.playing = false
    if (this._raf !== null) { cancelAnimationFrame(this._raf); this._raf = null }
  }

  stop() {
    this.pause()
    this.time = 0
    if (this.image) this.draw(0)
  }

  _tick() {
    if (!this.playing) return
    const now = performance.now()
    const duration = Math.max(1, Number(this.options.duration) || 6)
    const elapsed = (now - this._start) / 1000
    if (this.recording) {
      const t = Math.min(elapsed, duration)
      this.draw(t)
      if (elapsed >= duration) {
        this.playing = false
        this._raf = null
        this.recording = false
        try { this._recorder?.state !== 'inactive' && this._recorder.stop() } catch { /* already stopped */ }
        return
      }
    } else {
      this.draw(elapsed % duration)
    }
    this._raf = requestAnimationFrame(() => this._tick())
  }

  async record() {
    if (typeof MediaRecorder === 'undefined' || typeof this.canvas.captureStream !== 'function') {
      throw new Error('MediaRecorder is not available in this browser')
    }
    if (!this.image) throw new Error('video source image is not ready')
    this.pause()
    this.time = 0
    this.draw(0)
    const stream = this.canvas.captureStream(30)
    const candidates = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm']
    const mime = candidates.find(type => !MediaRecorder.isTypeSupported || MediaRecorder.isTypeSupported(type)) || ''
    const recorder = mime ? new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 6_000_000 }) : new MediaRecorder(stream)
    this._recorder = recorder
    this._chunks = []
    const done = new Promise((resolve, reject) => {
      recorder.ondataavailable = event => { if (event.data && event.data.size) this._chunks.push(event.data) }
      // Report the container MIME without codec parameters so data URLs match the API contract.
      recorder.onstop = () => resolve(new Blob(this._chunks, { type: 'video/webm' }))
      recorder.onerror = event => reject(event.error || new Error('recording failed'))
    })
    recorder.start(120)
    this.recording = true
    this.playing = true
    this._start = performance.now()
    this._raf = requestAnimationFrame(() => this._tick())
    const duration = Math.max(1, Number(this.options.duration) || 6)
    const guard = new Promise((_, reject) => {
      window.setTimeout(() => {
        if (this.recording) {
          this.recording = false
          this.pause()
          try { recorder.stop() } catch { /* ignore */ }
          reject(new Error('recording timed out'))
        }
      }, (duration + 4) * 1000)
    })
    return Promise.race([done, guard])
  }

  async exportCover() {
    if (!this.image) throw new Error('video source image is not ready')
    const resume = this.playing
    this.pause()
    const duration = Math.max(1, Number(this.options.duration) || 6)
    this.draw(duration * 0.42)
    const blob = await new Promise(resolve => this.canvas.toBlob(result => resolve(result), 'image/png'))
    if (resume) { this.playing = true; this._start = performance.now() - this.time * 1000; this._tick() }
    return blob
  }
}
