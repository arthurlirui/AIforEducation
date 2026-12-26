/** Programmatic 1200×1200 art-merch mockups drawn on Canvas (real PNG output). */
import { loadCanvasImage } from './SocialVideoMaker.js'

const imageCache = new Map()
const SIZE = 1200

async function cachedImage(src) {
  if (!imageCache.has(src)) imageCache.set(src, loadCanvasImage(src))
  return imageCache.get(src)
}

function roundedRect(ctx, x, y, w, h, r) {
  const radius = Math.min(r, w / 2, h / 2)
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.arcTo(x + w, y, x + w, y + h, radius)
  ctx.arcTo(x + w, y + h, x, y + h, radius)
  ctx.arcTo(x, y + h, x, y, radius)
  ctx.arcTo(x, y, x + w, y, radius)
  ctx.closePath()
}

function drawArt(ctx, img, x, y, w, h, { mode = 'cover', radius = 0 } = {}) {
  const iw = img.naturalWidth || img.width
  const ih = img.naturalHeight || img.height
  ctx.save()
  if (radius > 0) { roundedRect(ctx, x, y, w, h, radius); ctx.clip() }
  if (mode === 'contain') {
    const scale = Math.min(w / iw, h / ih)
    const dw = iw * scale
    const dh = ih * scale
    ctx.drawImage(img, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)
  } else {
    const scale = Math.max(w / iw, h / ih)
    const dw = iw * scale
    const dh = ih * scale
    ctx.drawImage(img, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh)
  }
  ctx.restore()
}

function fitText(ctx, text, maxWidth) {
  let value = String(text || '')
  while (ctx.measureText(value).width > maxWidth && value.length > 2) value = value.slice(0, -2)
  return value.length < String(text || '').length ? `${value}…` : value
}

function backdrop(ctx, from, to, accent) {
  const gradient = ctx.createLinearGradient(0, 0, SIZE, SIZE)
  gradient.addColorStop(0, from)
  gradient.addColorStop(1, to)
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, SIZE, SIZE)
  ctx.save()
  ctx.globalAlpha = 0.08
  ctx.fillStyle = accent
  ctx.beginPath()
  ctx.arc(SIZE * 0.86, SIZE * 0.12, 360, 0, Math.PI * 2)
  ctx.fill()
  ctx.beginPath()
  ctx.arc(SIZE * 0.08, SIZE * 0.92, 280, 0, Math.PI * 2)
  ctx.fill()
  ctx.restore()
}

function softShadow(ctx, x, y, w, h, alpha = 0.22) {
  ctx.save()
  const gradient = ctx.createRadialGradient(x + w / 2, y + h, 10, x + w / 2, y + h, w * 0.7)
  gradient.addColorStop(0, `rgba(20, 30, 30, ${alpha})`)
  gradient.addColorStop(1, 'rgba(20, 30, 30, 0)')
  ctx.fillStyle = gradient
  ctx.beginPath()
  ctx.ellipse(x + w / 2, y + h - 12, w * 0.52, 38, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.restore()
}

function paletteDots(ctx, palette, x, y, r = 16, gap = 44) {
  palette.slice(0, 5).forEach((color, index) => {
    ctx.save()
    ctx.beginPath()
    ctx.fillStyle = color
    ctx.arc(x + index * gap, y, r, 0, Math.PI * 2)
    ctx.fill()
    ctx.lineWidth = 4
    ctx.strokeStyle = 'rgba(255,255,255,.55)'
    ctx.stroke()
    ctx.restore()
  })
}

function drawPoster(ctx, img, opts) {
  backdrop(ctx, '#f3ecde', '#e5d9c4', opts.accent)
  softShadow(ctx, 250, 940, 700, 0)
  ctx.save()
  ctx.shadowColor = 'rgba(40, 46, 40, .28)'
  ctx.shadowBlur = 55
  ctx.shadowOffsetY = 24
  ctx.fillStyle = '#fbf8f1'
  ctx.fillRect(248, 108, 704, 920)
  ctx.restore()
  ctx.strokeStyle = '#2e4b4c'
  ctx.lineWidth = 8
  ctx.strokeRect(248, 108, 704, 920)
  ctx.fillStyle = '#f7f3ea'
  ctx.fillRect(304, 166, 592, 648)
  drawArt(ctx, img, 316, 178, 568, 624, { mode: 'contain' })
  ctx.fillStyle = '#173e46'
  ctx.textAlign = 'center'
  ctx.font = '600 64px "Georgia", "Songti SC", serif'
  ctx.fillText(fitText(ctx, opts.title, 600), 600, 900)
  ctx.font = '400 30px "Segoe UI", "Microsoft YaHei", sans-serif'
  ctx.fillStyle = '#57696a'
  ctx.fillText(fitText(ctx, opts.artist ? `${opts.artist} · Artilus Edition` : 'Artilus Edition', 600), 600, 952)
  paletteDots(ctx, opts.palette, 522, 1004, 11, 39)
  ctx.strokeStyle = '#b29b62'
  ctx.lineWidth = 3
  ctx.strokeRect(76, 76, 1048, 1048)
}

function drawTote(ctx, img, opts) {
  backdrop(ctx, '#e7e3d8', '#d3d9d1', opts.accent)
  softShadow(ctx, 290, 1000, 620, 0)
  ctx.strokeStyle = '#c7b48f'
  ctx.lineWidth = 30
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.moveTo(430, 370)
  ctx.bezierCurveTo(430, 120, 770, 120, 770, 370)
  ctx.stroke()
  ctx.save()
  ctx.shadowColor = 'rgba(40, 46, 40, .25)'
  ctx.shadowBlur = 36
  ctx.shadowOffsetY = 16
  ctx.fillStyle = '#f4ebda'
  roundedRect(ctx, 292, 340, 616, 680, 24)
  ctx.fill()
  ctx.restore()
  ctx.strokeStyle = '#d8c6a8'
  ctx.lineWidth = 5
  roundedRect(ctx, 292, 340, 616, 680, 24)
  ctx.stroke()
  // Stitching line
  ctx.setLineDash([10, 10])
  ctx.strokeStyle = 'rgba(122, 104, 74, .35)'
  ctx.lineWidth = 3
  roundedRect(ctx, 314, 362, 572, 636, 18)
  ctx.stroke()
  ctx.setLineDash([])
  ctx.fillStyle = '#fbf8f1'
  ctx.fillRect(380, 470, 440, 400)
  ctx.strokeStyle = '#d8c6a8'
  ctx.lineWidth = 3
  ctx.strokeRect(380, 470, 440, 400)
  drawArt(ctx, img, 392, 482, 416, 376, { mode: 'contain' })
  ctx.fillStyle = '#173e46'
  ctx.textAlign = 'center'
  ctx.font = '600 46px "Georgia", "Songti SC", serif'
  ctx.fillText(fitText(ctx, opts.title, 460), 600, 940)
  ctx.font = '500 24px "Segoe UI", sans-serif'
  ctx.fillStyle = '#5c6f6d'
  ctx.fillText('ARTILUS · CANVAS EDITION', 600, 984)
  paletteDots(ctx, opts.palette, 512, 1044, 12, 44)
}

function drawTee(ctx, img, opts) {
  backdrop(ctx, '#dfe8e6', '#c9d9d6', opts.accent)
  softShadow(ctx, 380, 1060, 460, 0, 0.2)
  ctx.save()
  ctx.fillStyle = '#f7f2e8'
  ctx.strokeStyle = '#d9d0bf'
  ctx.lineWidth = 6
  ctx.beginPath()
  ctx.moveTo(432, 248)
  ctx.lineTo(500, 206)
  ctx.quadraticCurveTo(600, 286, 700, 206)
  ctx.lineTo(768, 248)
  ctx.lineTo(884, 372)
  ctx.lineTo(792, 456)
  ctx.lineTo(752, 402)
  ctx.lineTo(752, 1004)
  ctx.lineTo(448, 1004)
  ctx.lineTo(448, 402)
  ctx.lineTo(408, 456)
  ctx.lineTo(316, 372)
  ctx.closePath()
  ctx.fill()
  ctx.stroke()
  ctx.restore()
  // Collar
  ctx.strokeStyle = '#d9d0bf'
  ctx.lineWidth = 8
  ctx.beginPath()
  ctx.moveTo(500, 210)
  ctx.quadraticCurveTo(600, 300, 700, 210)
  ctx.stroke()
  ctx.save()
  ctx.fillStyle = 'rgba(23, 62, 70, .06)'
  ctx.beginPath()
  ctx.moveTo(452, 430)
  ctx.lineTo(452, 1000)
  ctx.lineTo(520, 1000)
  ctx.lineTo(500, 430)
  ctx.closePath()
  ctx.fill()
  ctx.restore()
  ctx.fillStyle = '#fbf8f1'
  ctx.fillRect(470, 430, 260, 270)
  drawArt(ctx, img, 480, 440, 240, 250, { mode: 'contain' })
  ctx.fillStyle = '#173e46'
  ctx.textAlign = 'center'
  ctx.font = '600 44px "Georgia", "Songti SC", serif'
  ctx.fillText(fitText(ctx, opts.title, 420), 600, 756)
  ctx.font = '500 22px "Segoe UI", sans-serif'
  ctx.fillStyle = '#607271'
  ctx.fillText('ARTILUS · WEARABLE EDITION', 600, 792)
  paletteDots(ctx, opts.palette, 512, 856, 11, 44)
}

function drawPhone(ctx, img, opts) {
  backdrop(ctx, '#13343d', '#0a2028', opts.accent)
  softShadow(ctx, 400, 1080, 400, 0, 0.45)
  ctx.save()
  ctx.fillStyle = '#1b2529'
  ctx.shadowColor = 'rgba(0,0,0,.5)'
  ctx.shadowBlur = 60
  ctx.shadowOffsetY = 24
  roundedRect(ctx, 408, 128, 384, 940, 62)
  ctx.fill()
  ctx.restore()
  ctx.strokeStyle = '#3d4d52'
  ctx.lineWidth = 5
  roundedRect(ctx, 408, 128, 384, 940, 62)
  ctx.stroke()
  // Buttons on the side
  ctx.fillStyle = '#2c3b40'
  roundedRect(ctx, 396, 310, 12, 90, 6); ctx.fill()
  roundedRect(ctx, 396, 430, 12, 140, 6); ctx.fill()
  roundedRect(ctx, 792, 380, 12, 120, 6); ctx.fill()
  // Screen
  ctx.save()
  roundedRect(ctx, 428, 178, 344, 840, 44)
  ctx.clip()
  drawArt(ctx, img, 428, 178, 344, 840, { mode: 'cover' })
  const shade = ctx.createLinearGradient(0, 650, 0, 1018)
  shade.addColorStop(0, 'rgba(6,21,28,0)')
  shade.addColorStop(1, 'rgba(6,21,28,.86)')
  ctx.fillStyle = shade
  ctx.fillRect(428, 600, 344, 420)
  ctx.fillStyle = '#f7f3ea'
  ctx.font = '600 40px "Georgia", "Songti SC", serif'
  ctx.textAlign = 'left'
  ctx.fillText(fitText(ctx, opts.title, 270), 456, 906)
  ctx.font = '400 22px "Segoe UI", sans-serif'
  ctx.fillStyle = '#d3e2db'
  ctx.fillText(fitText(ctx, opts.artist || 'Artilus Edition', 270), 456, 946)
  ctx.restore()
  // Camera island
  ctx.fillStyle = '#0c1316'
  roundedRect(ctx, 456, 208, 128, 126, 34)
  ctx.fill()
  ctx.fillStyle = '#1f3b45'
  ctx.beginPath(); ctx.arc(494, 246, 30, 0, Math.PI * 2); ctx.fill()
  ctx.beginPath(); ctx.arc(494, 304, 30, 0, Math.PI * 2); ctx.fill()
  ctx.fillStyle = '#2b4d5b'
  ctx.beginPath(); ctx.arc(522, 240, 9, 0, Math.PI * 2); ctx.fill()
  // Palette on the side
  paletteDots(ctx, opts.palette, 858, 1040, 14, 0)
  paletteDots(ctx, opts.palette, 884, 600, 14, 0)
}

function drawMug(ctx, img, opts) {
  backdrop(ctx, '#eee7d8', '#ddcfb9', opts.accent)
  softShadow(ctx, 300, 900, 560, 0)
  // Handle
  ctx.save()
  ctx.strokeStyle = '#f4ecdd'
  ctx.lineWidth = 58
  ctx.beginPath()
  ctx.arc(790, 640, 150, -Math.PI * 0.42, Math.PI * 0.42)
  ctx.stroke()
  ctx.restore()
  // Body
  ctx.save()
  ctx.shadowColor = 'rgba(40, 46, 40, .25)'
  ctx.shadowBlur = 40
  ctx.shadowOffsetY = 16
  ctx.fillStyle = '#fbf6ec'
  roundedRect(ctx, 286, 380, 520, 520, 46)
  ctx.fill()
  ctx.restore()
  ctx.strokeStyle = '#e2d7c3'
  ctx.lineWidth = 5
  roundedRect(ctx, 286, 380, 520, 520, 46)
  ctx.stroke()
  // Rim
  ctx.save()
  ctx.fillStyle = '#e8dfcd'
  ctx.beginPath()
  ctx.ellipse(546, 386, 242, 36, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = '#7c6b52'
  ctx.beginPath()
  ctx.ellipse(546, 388, 216, 24, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.restore()
  // Artwork panel
  ctx.fillStyle = '#f7f3ea'
  ctx.fillRect(336, 470, 250, 270)
  drawArt(ctx, img, 346, 480, 230, 250, { mode: 'contain' })
  ctx.fillStyle = '#173e46'
  ctx.textAlign = 'left'
  ctx.font = '600 44px "Georgia", "Songti SC", serif'
  ctx.fillText(fitText(ctx, opts.title, 190), 622, 540)
  ctx.font = '500 22px "Segoe UI", sans-serif'
  ctx.fillStyle = '#6b7b77'
  ctx.fillText('ARTILUS', 622, 584)
  ctx.fillText('CERAMIC EDITION', 622, 616)
  paletteDots(ctx, opts.palette.slice(0, 3), 640, 680, 13, 40)
  // Steam
  ctx.save()
  ctx.strokeStyle = 'rgba(255,255,255,.7)'
  ctx.lineWidth = 10
  ctx.lineCap = 'round'
  for (let i = 0; i < 3; i++) {
    ctx.beginPath()
    ctx.moveTo(430 + i * 105, 330)
    ctx.bezierCurveTo(400 + i * 105, 280, 470 + i * 105, 250, 438 + i * 105, 196)
    ctx.stroke()
  }
  ctx.restore()
}

function drawPostcard(ctx, img, opts) {
  backdrop(ctx, '#e7e4d5', '#cfd8cd', opts.accent)
  const card = (cx, cy, angle, title) => {
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(angle)
    ctx.shadowColor = 'rgba(35, 45, 42, .28)'
    ctx.shadowBlur = 36
    ctx.shadowOffsetY = 16
    ctx.fillStyle = '#fbf8f1'
    ctx.fillRect(-280, -195, 560, 390)
    ctx.shadowColor = 'transparent'
    ctx.strokeStyle = '#d8ccb8'
    ctx.lineWidth = 4
    ctx.strokeRect(-280, -195, 560, 390)
    ctx.fillStyle = '#f7f3ea'
    ctx.fillRect(-252, -167, 330, 300)
    drawArt(ctx, img, -242, -157, 310, 280, { mode: 'contain' })
    ctx.fillStyle = '#173e46'
    ctx.textAlign = 'left'
    ctx.font = '600 30px "Georgia", "Songti SC", serif'
    ctx.fillText(fitText(ctx, title, 190), -252, 172)
    ctx.font = '400 17px "Segoe UI", sans-serif'
    ctx.fillStyle = '#6c7c79'
    ctx.fillText('ARTILUS POSTCARD', -252, 196)
    // Stamp box
    ctx.fillStyle = opts.palette[3] || '#f5d76e'
    ctx.fillRect(160, -160, 86, 106)
    ctx.strokeStyle = '#b7a98e'
    ctx.lineWidth = 3
    ctx.setLineDash([5, 5])
    ctx.strokeRect(160, -160, 86, 106)
    ctx.setLineDash([])
    ctx.fillStyle = '#6c7c79'
    for (let i = 0; i < 4; i++) {
      ctx.fillRect(70, -40 + i * 42, 170, 4)
    }
    ctx.restore()
  }
  card(400, 410, -0.09, opts.title)
  card(790, 800, 0.07, opts.title)
  ctx.save()
  ctx.fillStyle = '#173e46'
  ctx.font = '600 30px "Segoe UI", sans-serif'
  ctx.textAlign = 'left'
  ctx.fillText('ARTILUS · POSTCARD SET OF 6', 70, 1136)
  ctx.restore()
  paletteDots(ctx, opts.palette, 1000, 1126, 12, 0)
}

export async function renderMerch(canvas, productId, options = {}) {
  const img = await cachedImage(options.image)
  canvas.width = SIZE
  canvas.height = SIZE
  const ctx = canvas.getContext('2d')
  const palette = Array.isArray(options.palette) && options.palette.length ? options.palette : ['#0b1b3f', '#163b46', '#4a7fb5', '#f5d76e', '#d47b5e']
  const opts = {
    title: options.title || 'Artilus Artwork',
    artist: options.artist || '',
    palette,
    accent: palette[2] || '#4a7fb5',
  }
  ctx.clearRect(0, 0, SIZE, SIZE)
  if (productId === 'tote') drawTote(ctx, img, opts)
  else if (productId === 'tee') drawTee(ctx, img, opts)
  else if (productId === 'phone') drawPhone(ctx, img, opts)
  else if (productId === 'mug') drawMug(ctx, img, opts)
  else if (productId === 'postcard') drawPostcard(ctx, img, opts)
  else drawPoster(ctx, img, opts)
  return canvas
}
