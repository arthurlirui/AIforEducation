/** Studio constants and deterministic helpers shared by the remix tools. */

export const PLATFORMS = [
  { id: 'xiaohongshu', name_zh: '小红书', name_en: 'Xiaohongshu', home: 'https://creator.xiaohongshu.com/creator/home' },
  { id: 'douyin', name_zh: '抖音', name_en: 'Douyin', home: 'https://creator.douyin.com/' },
  { id: 'wechat-channels', name_zh: '微信视频号', name_en: 'WeChat Channels', home: 'https://channels.weixin.qq.com/' },
  { id: 'bilibili', name_zh: '哔哩哔哩', name_en: 'Bilibili', home: 'https://member.bilibili.com/platform/upload/video/frame' },
  { id: 'instagram', name_zh: 'Instagram', name_en: 'Instagram', home: 'https://www.instagram.com/' },
  { id: 'youtube-shorts', name_zh: 'YouTube Shorts', name_en: 'YouTube Shorts', home: 'https://www.youtube.com/upload' },
  { id: 'x', name_zh: 'X / Twitter', name_en: 'X / Twitter', home: 'https://x.com/compose/post' },
]

export const VIDEO_TEMPLATES = [
  { id: 'kenburns', label_zh: '缓慢推近', label_en: 'Slow push-in' },
  { id: 'brush', label_zh: '笔触揭示', label_en: 'Brush reveal' },
  { id: 'kinetic', label_zh: '分屏律动', label_en: 'Kinetic triptych' },
  { id: 'bokeh', label_zh: '色光浮动', label_en: 'Floating palette' },
]

export const MERCH_PRODUCTS = [
  { id: 'poster', name_zh: '艺术海报', name_en: 'Art poster', size: 'A2 · 420×594 mm', material_zh: '250g 哑光艺术纸', material_en: '250gsm matte art paper', price_cents: 6800 },
  { id: 'tote', name_zh: '帆布托特包', name_en: 'Canvas tote', size: '38×42 cm', material_zh: '12 oz 水洗帆布', material_en: '12 oz washed canvas', price_cents: 9800 },
  { id: 'tee', name_zh: '艺术 T 恤', name_en: 'Art T-shirt', size: 'S–XXL', material_zh: '220g 精梳棉', material_en: '220gsm combed cotton', price_cents: 12800 },
  { id: 'phone', name_zh: '手机壳', name_en: 'Phone case', size: '适配主流机型', material_en: 'Matte PC hard shell', material_zh: '磨砂 PC 硬壳', price_cents: 5800 },
  { id: 'mug', name_zh: '陶瓷马克杯', name_en: 'Ceramic mug', size: '350 ml', material_zh: '陶瓷转印', material_en: 'Ceramic transfer print', price_cents: 6800 },
  { id: 'postcard', name_zh: '明信片套装', name_en: 'Postcard set', size: '148×105 mm ×6', material_zh: '300g 艺术卡纸', material_en: '300gsm art card', price_cents: 3800 },
]

export function local(record, field, locale) {
  if (!record) return ''
  return locale === 'zh' ? (record[`${field}_zh`] ?? record[field]) : (record[`${field}_en`] ?? record[field])
}

export function formatPrice(cents, locale = 'zh') {
  const value = Number(cents) || 0
  return `¥${(value / 100).toLocaleString(locale === 'zh' ? 'zh-CN' : 'en-US', { maximumFractionDigits: value % 100 ? 2 : 0 })}`
}

export function productById(id) {
  return MERCH_PRODUCTS.find(item => item.id === id) || MERCH_PRODUCTS[0]
}

export function hashtag(text) {
  return String(text || '').trim().replace(/[^\p{L}\p{N}_]+/gu, '')
}

export function buildCaption(artwork = {}, { kind = 'merch', style = '', locale = 'zh' } = {}) {
  const title = local(artwork, 'title', locale) || (locale === 'zh' ? '我的作品' : 'My artwork')
  const artist = local(artwork, 'artist', locale)
  const credit = artist ? (locale === 'zh' ? `（原作：${artist}）` : `(after ${artist})`) : ''
  const kindTag = kind === 'model3d' ? (locale === 'zh' ? '#三维艺术' : '#3DArt')
    : kind === 'short_video' ? (locale === 'zh' ? '#艺术短视频' : '#ArtShorts')
      : (locale === 'zh' ? '#艺术周边' : '#ArtMerch')
  let caption
  if (locale === 'zh') {
    if (kind === 'model3d') caption = `把《${title}》变成可以旋转的三维浮雕：画面明度被重新翻译成起伏网格，光线沿着笔触流动。${credit} 由 Artilus 创变工坊的本地算法生成，是一次再创作，并非文物扫描。`
    else if (kind === 'short_video') caption = `把《${title}》的节奏带进 9:16 竖屏短片。${credit} 跟着画面一起缓慢推近，在几秒钟里重新看一次这幅画。由 Artilus 创变工坊生成。`
    else caption = `把《${title}》的色彩与构图带进日常：这是从原作出发设计的艺术周边样机。${credit} 由 Artilus 创变工坊生成，欢迎一起把艺术带回家。`
  } else if (kind === 'model3d') {
    caption = `Turning “${title}” into a rotatable 3D relief: luminance becomes a sculpted mesh and light travels along the brushwork. ${credit} Made with local algorithms in Artilus Remix Studio — a creative reinterpretation, not a museum scan.`
  } else if (kind === 'short_video') {
    caption = `Bringing the rhythm of “${title}” into a 9:16 short video. ${credit} A slow push-in invites you to look again in just a few seconds. Generated in Artilus Remix Studio.`
  } else {
    caption = `Bringing the colour and composition of “${title}” into everyday objects: an art-merch mockup derived from the original. ${credit} Made in Artilus Remix Studio.`
  }
  const tags = ['#Artilus', '#AIforArtAndEducation', `#${hashtag(title)}`, kindTag, locale === 'zh' ? '#名画再创作' : '#ArtRemix', locale === 'zh' ? '#艺术教育' : '#ArtEducation']
  if (style) tags.push(`#${hashtag(style)}`)
  return { caption, hashtags: [...new Set(tags.filter(tag => tag.length > 1))] }
}

export function buildStoryboard(artwork = {}, templateId = 'kenburns', duration = 6, locale = 'zh') {
  const title = local(artwork, 'title', locale) || (locale === 'zh' ? '作品' : 'Artwork')
  const third = duration / 3
  const template = VIDEO_TEMPLATES.find(item => item.id === templateId) || VIDEO_TEMPLATES[0]
  const resolvedId = template.id
  if (locale === 'zh') {
    const shots = {
      kenburns: [
        { title: '01 · 靠近画面', text: `从全景缓慢推近《${title}》，让构图先进入视线。` },
        { title: '02 · 笔触流动', text: '镜头继续靠近，画面细节与色彩关系逐渐清晰。' },
        { title: '03 · 停留与标题', text: '停在主体附近，片名与创作者署名浮现。' },
      ],
      brush: [
        { title: '01 · 笔触扫开', text: '横向色带依次揭示画面，像笔刷掠过画布。' },
        { title: '02 · 完整画面', text: '遮挡退去，整幅作品在竖屏中显现。' },
        { title: '03 · 标题落版', text: '大字号片名压住画面下缘，留下观看余韵。' },
      ],
      kinetic: [
        { title: '01 · 三段切片', text: '画面被切成三条竖向切片，左右错位运动。' },
        { title: '02 · 节奏对齐', text: '切片逐渐对齐，形成完整的观看窗口。' },
        { title: '03 · 色彩节拍', text: '色板圆点与标题依次出现，形成节拍感。' },
      ],
      bokeh: [
        { title: '01 · 色光背景', text: '裁切色块化为柔和背景，作品像悬浮在展厅中。' },
        { title: '02 · 画框浮动', text: '作品在光斑中轻轻起伏，突出色彩关系。' },
        { title: '03 · 标题与署名', text: '片名与说明滑入，完成竖屏封面式收束。' },
      ],
    }[resolvedId] || []
    return shots.map((shot, index) => ({ ...shot, template: template.label_zh, start: index * third, end: (index + 1) * third }))
  }
  const shots = {
    kenburns: [
      { title: '01 · Enter the frame', text: `A slow push-in moves from the whole view toward “${title}”.` },
      { title: '02 · Brushwork in motion', text: 'The camera keeps closing in as texture and colour relations sharpen.' },
      { title: '03 · Hold and title', text: 'The move settles near the subject while title and credit appear.' },
    ],
    brush: [
      { title: '01 · Brush sweep', text: 'Horizontal bands reveal the picture like a brush crossing canvas.' },
      { title: '02 · Full image', text: 'The mask clears and the whole work appears in vertical framing.' },
      { title: '03 · Title lockup', text: 'A large title anchors the lower edge and leaves a visual pause.' },
    ],
    kinetic: [
      { title: '01 · Triptych slices', text: 'The image splits into three vertical strips moving out of sync.' },
      { title: '02 · Rhythm aligns', text: 'The strips settle into alignment to form one viewing window.' },
      { title: '03 · Colour beat', text: 'Palette dots and title appear in sequence for a rhythmic finish.' },
    ],
    bokeh: [
      { title: '01 · Colour field', text: 'Cropped colours become a soft backdrop with the work floating like in a gallery.' },
      { title: '02 · Floating frame', text: 'The framed work gently drifts among light spots, emphasising colour.' },
      { title: '03 · Title and credit', text: 'Title and caption slide in for a poster-like vertical close.' },
    ],
  }[resolvedId] || []
  return shots.map((shot, index) => ({ ...shot, template: template.label_en, start: index * third, end: (index + 1) * third }))
}

export function assetExtension(mime) {
  return ({ 'model/gltf-binary': 'glb', 'video/webm': 'webm', 'video/mp4': 'mp4', 'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp' })[mime] || 'bin'
}

export function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || ''))
    reader.onerror = () => reject(new Error('Could not read generated file'))
    reader.readAsDataURL(blob)
  })
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 4000)
}

export function canvasToBlob(canvas, mime = 'image/png', quality) {
  return new Promise(resolve => canvas.toBlob(blob => resolve(blob), mime, quality))
}
