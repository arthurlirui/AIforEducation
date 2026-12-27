import pptxgen from 'pptxgenjs'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const PUBLIC = path.resolve(ROOT, '../frontend/public')
const SCREEN = path.join(ROOT, 'assets/screenshots')
const BRAND = path.resolve(ROOT, '../../Artilus/brand')
const OUT = path.join(ROOT, 'Artilus_Startup_Competition.pptx')
const p = new pptxgen()
p.layout = 'LAYOUT_WIDE'
p.author = 'Artilus'
p.company = 'Artilus'
p.subject = '交互式艺术教育创业比赛路演'
p.title = 'Artilus · 让名画成为可以走进的世界'
p.lang = 'zh-CN'
p.theme = {
  headFontFace: 'Microsoft YaHei', bodyFontFace: 'Microsoft YaHei', lang: 'zh-CN',
}
p.defineLayout({ name: 'ARTILUS_WIDE', width: 13.33, height: 7.5 })
p.layout = 'ARTILUS_WIDE'
const W = 13.33, H = 7.5
const C = { deep: '163B46', teal: '1D8F87', aqua: '40C0B3', coral: 'F07152', shell: 'F7F3EA', text: '173A42', muted: '627D83', line: 'C9DAD3', pale: 'E9F2ED', dark: '0B252E' }
const FONT = 'Microsoft YaHei'
const LATIN = 'Avenir Next'
const assets = {
  logo: path.join(BRAND, 'artilus-logo-reversed.png'),
  logoLight: path.join(BRAND, 'artilus-logo.png'),
  mark: path.join(BRAND, 'artilus-mark.png'),
  museum: path.join(PUBLIC, 'artilus/assets/gallery-poster.png'),
  world: path.join(PUBLIC, 'artilus/assets/world-poster.png'),
  expanded: path.join(PUBLIC, 'artilus/assets/world-expanded.png'),
  sky: path.join(PUBLIC, 'artilus/assets/world-sky.png'),
  village: path.join(PUBLIC, 'artilus/assets/world-village.png'),
  painting: path.join(PUBLIC, 'artilus/paintings/starry-night.jpg'),
  galleryUI: path.join(SCREEN, 'gallery-ui.png'),
  tourUI: path.join(SCREEN, 'gallery-tour.png'),
  homeUI: path.join(SCREEN, 'home.png'),
  worldUI: path.join(SCREEN, 'world-ui.png'),
  filmUI: path.join(SCREEN, 'animation-ui.png'),
}
for (const [name, source] of Object.entries(assets)) {
  if (!fs.existsSync(source)) throw new Error(`Actual screenshot/asset missing: ${name} → ${source}`)
}

function text(slide, value, x, y, w, h, options = {}) {
  slide.addText(value, { x, y, w, h, fontFace: FONT, fontSize: 19, color: C.text,
    margin: 0, breakLine: false, fit: 'shrink', valign: 'mid', ...options })
}
function rect(slide, x, y, w, h, color, options = {}) {
  slide.addShape(p.shapes.RECTANGLE, { x, y, w, h,
    fill: { color }, line: { color: options.line || color, transparency: options.line ? 0 : 100 }, ...options })
}
function image(slide, asset, x, y, w, h, options = {}) {
  const opts = { path: asset, x, y, w, h, sizing: { type: 'cover', x, y, w, h } }
  if (options.border) opts.line = { color: options.border, width: 0.7 }
  slide.addImage(opts)
}
function subtitle(slide, value, x, y, w, h = .6, options = {}) {
  text(slide, value, x, y, w, h, { fontSize: 20, color: C.muted, lineSpacingMultiple: 1.08, ...options })
}
function label(slide, value, x, y, w, options = {}) {
  text(slide, value, x, y, w, .28, { fontSize: 12, color: C.teal, bold: true, charSpacing: 1.6, fontFace: LATIN, ...options })
}
function title(slide, value, options = {}) {
  text(slide, value, .65, .74, 12.03, .67, { fontSize: 32, color: C.deep, bold: true, breakLine: false, ...options })
}
function base(index, kicker, heading, notes, source = 'Artilus 真实演示与源文件；数据和功能取自本项目当前实现。', dark = false) {
  const s = p.addSlide()
  s.background = { color: dark ? C.dark : C.shell }
  label(s, `${String(index).padStart(2, '0')} / ${kicker}`, .65, .32, 9.5, { color: dark ? C.aqua : C.teal })
  text(s, String(index).padStart(2, '0'), 11.77, .25, .9, .33, { fontSize: 12, color: dark ? '81A3A5' : C.muted, align: 'right', fontFace: LATIN })
  if (heading) title(s, heading, dark ? { color: C.shell } : {})
  s.addShape(p.shapes.LINE, { x: .65, y: 6.97, w: 12.03, h: 0, line: { color: dark ? '305B61' : C.line, width: .6 } })
  text(s, 'ARTILUS · ART INSPIRES LEARNING', .65, 7.13, 4.18, .2, { fontSize: 12, color: dark ? '91B8B6' : C.muted, fontFace: LATIN, charSpacing: 1.15 })
  text(s, source, 5.15, 7.09, 7.53, .27, { fontSize: 12, color: dark ? '91B8B6' : C.muted, align: 'right', fit: 'shrink' })
  s.addNotes(`${notes[0]}\n${notes.slice(1).join('\n')}`)
  return s
}
function number(slide, n, x, y, color = C.coral) {
  text(slide, n, x, y, .6, .36, { fontSize: 18, color, fontFace: LATIN, bold: true })
}
function feature(slide, n, heading, body, x, y, w, dark = false) {
  number(slide, n, x, y)
  text(slide, heading, x + .64, y, w - .64, .42, { fontSize: 19, bold: true, color: dark ? C.shell : C.deep })
  text(slide, body, x + .64, y + .52, w - .64, .83, { fontSize: 14.5, color: dark ? 'BFD5D2' : C.muted, breakLine: false, valign: 'top', lineSpacingMultiple: 1.07 })
}
function badge(slide, value, x, y, w, dark = false) {
  rect(slide, x, y, w, .38, dark ? '234D58' : 'DDEDE4', { radius: .06, line: dark ? '376C72' : 'D6E4DB', lineWidth: .5 })
  text(slide, value, x + .12, y + .075, w - .24, .2, { fontSize: 11, color: dark ? C.shell : C.teal, fontFace: LATIN, align: 'center' })
}

// 01 — Opening: assert the learning proposition, not an AI feature list.
{
  const s = base(1, 'ARTILUS / STARTUP COMPETITION', '', ['约 30 秒', '从一个具体的观察问题开场：当我们看到一幅名作，之后还能做什么？', '介绍 Artilus：让观看进入空间，让空间激发再创作。明确这不是图片导航，也不是只展示 AI 结果的工具。'], '真实 Blender 展厅；Artilus 独立品牌与场景。', true)
  s.addImage({ path: assets.logo, x: .65, y: .56, w: 1.48, h: .43 })
  label(s, 'INTERACTIVE ART LEARNING', .65, 1.53, 4.7, { color: C.aqua })
  text(s, '让名画，\n成为可以\n走进的世界。', .65, 2.0, 4.45, 2.07, { fontSize: 41, color: C.shell, bold: true, breakLine: false, valign: 'top', lineSpacingMultiple: .91, margin: 0 })
  text(s, '从观看一幅画，到探索一个空间，\n再到创造一段属于自己的艺术叙事。', .65, 4.36, 4.35, .77, { fontSize: 19, color: 'C5DDDA', breakLine: false, lineSpacingMultiple: 1.13 })
  rect(s, 5.46, 1.01, 7.17, 4.74, '031921', { radius: .025, line: '31515A', lineWidth: .75 })
  image(s, assets.museum, 5.54, 1.1, 7.0, 4.55)
  label(s, 'OBSERVE → EXPLORE → CREATE', .65, 5.81, 4.9, { color: C.aqua })
  text(s, '艺术启迪，螺旋生长。', .65, 6.24, 4.65, .36, { fontSize: 13, color: 'B2C8C7' })
}

// 02 — Problem: no fabricated learning statistics.
{
  const s = base(2, 'WHY / THE LEARNING GAP', '画作被看见了，学习却容易停在表层。', ['约 35 秒', '不把作品数量当作学习成果。真正的难点，是观看之后没有可继续的动作。', '指出三个教学断点：内容说明、空间理解和创作实践脱节；为下一页的三段体验埋下需求。'], '产品问题定义；未使用未经实测的学习效果或用户规模数字。')
  text(s, '站在一幅画前，\n不等于真正看见。', .65, 1.68, 6.48, 1.52, { fontSize: 36, bold: true, color: C.teal, lineSpacingMultiple: .93 })
  image(s, assets.painting, 7.88, 1.62, 4.79, 4.84)
  label(s, 'FROM A VIEW TO A DISCOVERY', 7.98, 6.1, 4.45, { color: C.shell })
  const y = [3.38, 4.45, 5.52]
  const heads = ['观看是单向的', '空间难以触摸', '创作难以开始']
  const body = ['读懂作者、作品年代，不等于理解构图、光线与观察方法。', '画框中的近处、远处、虚实关系，往往只能停留在语言描述。', '从“我很喜欢”到“我想表达”之间，还缺一条可用的创作路径。']
  heads.forEach((h, i) => feature(s, `0${i + 1}`, h, body[i], .65, y[i], 6.7))
}

// 03 — Solution: the learning journey.
{
  const s = base(3, 'SOLUTION / THE PROMISE', 'Artilus 不只是展示作品，而是组织一次探索。', ['约 35 秒', '我们的核心不是“再叠加一个 AI 按钮”，而是把观察方式、空间互动与创作动作组织成一个学习旅程。', '用三步解释：先看懂怎样的观察，再选择怎样的探索，最后形成怎样的表达。'])
  text(s, '让每一次观看，都成为\n可以进入、提问、表达的学习旅程。', .65, 1.6, 8.7, 1.02, { fontSize: 24, color: C.teal, bold: true })
  const steps = [
    ['01', '观察 / OBSERVE', '在真实画作前停留。\n从色彩、构图、笔触和空间关系找到学习的线索。'],
    ['02', '探索 / EXPLORE', '不只听说明，而是换一种视角。\n在展厅和画境中主动移动、聚焦与比较。'],
    ['03', '创作 / CREATE', '把理解变成新的表达。\n设计镜头、组织空间，留下可以继续编辑的作品。'],
  ]
  steps.forEach(([no, head, body], i) => {
    const x = .65 + i * 4.09
    rect(s, x, 3.07, 3.72, 2.67, i === 1 ? 'DFEDE7' : 'EDF3EE', { radius: .06, line: 'C8DCD3', lineWidth: .6 })
    text(s, no, x + .25, 3.31, .6, .44, { fontSize: 23, color: C.coral, bold: true, fontFace: LATIN })
    text(s, head, x + .25, 3.97, 3.4, .43, { fontSize: 18, color: C.deep, bold: true })
    text(s, body, x + .25, 4.59, 3.22, .86, { fontSize: 15.5, color: C.muted, breakLine: false, valign: 'top', lineSpacingMultiple: 1.1 })
  })
  text(s, '教育的连续性，是技术整合的目标，而不是装饰。', .65, 6.2, 9.9, .35, { fontSize: 19, color: C.deep, bold: true })
}

// 04 — Home screenshot anchors the complete product.
{
  const s = base(4, 'PRODUCT / ONE CONNECTED JOURNEY', '三个体验，一条学习旅程。', ['约 35 秒', '这是实际网站，不是概念拼图。首页就是 Artilus 的统一入口。', '体验顺序是观察、探索、创作；每站都有可操作的核心，也有可继续观看与下载的真实结果。', '现场演示可以从这里直接开始，也可以下翻进入具体工作台。'])
  image(s, assets.homeUI, .65, 1.64, 7.55, 5.01, { border: C.line })
  const data = [
    ['01', '漫游展厅', '自由移动、选画、六章导览。'],
    ['02', '名画再创作', '原作对照、三维视角、画外延展。'],
    ['03', '油画世界', '实际渲染视频与同源交互场景。'],
  ]
  data.forEach(([n, h, b], i) => feature(s, n, h, b, 8.70, 2.04 + 1.24 * i, 3.95))
  label(s, 'REAL SCENES · REAL INTERACTION · SHARED SOURCE', .65, 6.54, 7.7)
}

// 05 — Museum quality and navigation.
{
  const s = base(5, 'DEMO 01 / IMMERSIVE MUSEUM', '画廊不是背景，而是一座可以漫步的空间。', ['约 45 秒', '展示 Blender 原创展厅的几何、灯光与材质，不把“古典背景图”称为虚拟画廊。', '可以从入口自由移动，也可以直接飞到一幅作品前。交互可键盘移动、拖动环视、点击选取，兼顾首次接触 3D 的观众。'], 'Blender 源场景与 GLB 均由本项目脚本生成；非卢浮宫测绘复刻。')
  image(s, assets.museum, .65, 1.68, 8.05, 4.79, { border: 'B6D0CB' })
  feature(s, '01', '真实的三维展厅', '拱顶、柱廊、拼花地面与画框均为可编辑的 Blender 几何。', 9.04, 1.94, 3.59)
  feature(s, '02', '自由选择观看方式', 'WASD / 方向键 / 拖动环视，也能一键走近选定的作品。', 9.04, 3.36, 3.59)
  feature(s, '03', '每个位置都有线索', '十八幅作品、作品信息、观察任务和数据来源共同构成策展空间。', 9.04, 4.78, 3.59)
  label(s, 'BLENDER MODELS · WALK · PICK · GUIDE', .65, 6.56, 7.75)
}

// 06 — The learning loop is made of chapters and questions.
{
  const s = base(6, 'DEMO 01 / LEARNING IN THE SCENE', '导览把“好看”，拆成能够回答的问题。', ['约 40 秒', '在展厅里，导览不是被一个长得看不到尽头的说明打断，而是通过六个章节逐步引导观察。', '展示《星月夜》六章结构，并用原画前景丝柏的观察题说明：从看见一个形象，转向看见构图中的关系。'])
  const chapters = ['进入画中', '翻腾的天空', '大地与火焰', '沉睡的小镇', '精神内核', '尾声']
  chapters.forEach((chapter, i) => {
    const y = 1.77 + i * .71
    text(s, String(i + 1).padStart(2, '0'), .65, y, .46, .25, { fontSize: 12, color: C.coral, fontFace: LATIN })
    text(s, chapter, 1.28, y - .05, 2.56, .36, { fontSize: 17, color: C.deep, bold: true })
    s.addShape(p.shapes.LINE, { x: 3.9, y: y + .63, w: .12, h: 0, line: { color: C.line, width: 1 } })
  })
  text(s, '“前景中如黑色火焰般的树，\n是什么树？”', 4.80, 1.81, 3.61, 1.17, { fontSize: 21, color: C.teal, bold: true, breakLine: false })
  text(s, '通过场景、问题与视角，形成\n观察 → 聚焦 → 思考 → 表达的学习闭环。', 4.80, 3.22, 3.53, 1.18, { fontSize: 17, color: C.muted, breakLine: false })
  rect(s, 4.80, 4.85, 3.5, 1.07, 'DFECE4', { radius: .06, line: 'CBE0D1', lineWidth: .6 })
  text(s, '答案：丝柏。\n从形象走向其空间意义。', 5.01, 5.04, 3.1, .73, { fontSize: 15, color: C.deep, breakLine: false })
  image(s, assets.tourUI, 8.78, 1.76, 3.89, 4.91, { border: C.line })
  label(s, '7 WORKS · 6 CHAPTERS · 3 OBSERVATION TASKS', 8.77, 6.49, 3.84)
}

// 07 — From painting to spatial creation.
{
  const s = base(7, 'DEMO 02 / REIMAGINE', '从二维原作，到可以探索的三维画境。', ['约 45 秒', '左边是原画，右边是我们用 Blender 编纂、延展的《星月夜》三维画境。场景强调配色、构图与空间层次，不把任何 RGB-D 或占位重建结果当作 TripoSplat。', '请大家关注前景、中景与远景如何获得空间关系。用户可以切换原作、三维画境和五个策展视角。'])
  image(s, assets.painting, .65, 1.83, 4.0, 4.68, { border: 'CCBFA3' })
  text(s, '→', 4.83, 3.64, 1.0, .59, { fontSize: 40, color: C.coral, align: 'center' })
  image(s, assets.worldUI, 5.83, 1.83, 6.84, 4.34, { border: C.line })
  label(s, 'ORIGINAL', .68, 6.61, 2.5)
  label(s, 'AN EDITABLE BLENDER REINTERPRETATION', 5.83, 6.36, 6.64)
  text(s, '从“画里有什么”，到“空间为什么这样组织”。', 5.83, 6.65, 6.77, .27, { fontSize: 16, color: C.teal, bold: true })
}

// 08 — Expansion without overclaiming infinite reconstruction.
{
  const s = base(8, 'DEMO 02 / BEYOND THE FRAME', '画框之外，是有边界的创作自由。', ['约 35 秒', '画外世界不是声称无限或精确还原原作，而是让视线与创作超越画框：进入更大的村落、地形和星空。', '这个边界也与会场的演示边界一致：作品是纯艺术再创作，空间可以编辑、扩展，不混淆为照片级测绘或模型训练效果。'], '策展式三维再创作；有界延展，不宣称原画的无限或精准重建。')
  image(s, assets.expanded, .65, 1.76, 12.02, 4.69, { border: C.line })
  text(s, '让视线越过原作边界，\n进入可探索、可再创作的世界。', .90, 5.10, 6.57, .93, { fontSize: 23, color: C.shell, bold: true, lineSpacingMultiple: 1.04 })
  text(s, 'FRAME → WORLD → STORY', .65, 6.60, 6.10, .3, { fontSize: 12, color: C.teal, charSpacing: 1.2, fontFace: LATIN })
  text(s, '策展式再创作，而非对原画的精准测绘。', 7.15, 6.56, 5.52, .35, { fontSize: 14, color: C.muted, align: 'right' })
}

// 09 — Actual film plus the same live scene.
{
  const s = base(9, 'DEMO 03 / LIVING CANVAS', '同一画境，既可操作，也可成为一段影像。', ['约 45 秒', '播放一分钟以内的视频片段，说明它与右侧的实时交互场景来自同一个 Blender 源文件。', '实际视频为 8 秒、12 fps、960×540 的 H.264 渲染，而不是已有的占位 MP4，也不是 Wan/LTX 生成的伪声明。', '可以下载视频、GLB 与 .blend，评委可以直接打开证据。'], '本项目 Blender 实际渲染：8 秒 · 12 fps · 960×540；MP4/GLB/源文件可下载。')
  image(s, assets.filmUI, .65, 1.80, 8.0, 4.88, { border: C.line })
  feature(s, '01', '实际渲染的动画', '沿镜头穿行于同一个三维画境，保留原画的色彩与笔触参照。', 9.02, 2.06, 3.56)
  feature(s, '02', '可继续操作的空间', '在视频与交互场景间切换，替换视角，而不只是反复播一段影片。', 9.02, 3.46, 3.56)
  feature(s, '03', '可验证、可下载的结果', '实际视频、GLB、Blender 源文件同源，均可在现场检查。', 9.02, 4.84, 3.56)
  label(s, 'RENDER → PLAY → INTERACT → DOWNLOAD', .65, 6.61, 7.76)
}

// 10 — Architecture, distinguishing delivered from configurable.
{
  const s = base(10, 'TECHNOLOGY / A SHARED SOURCE', '技术架构：理解画作，搭建场景，组织学习。', ['约 40 秒', '从前端到后端，强调的是同一套策展数据和场景规范如何流出多种真实产物，而不是多个互不相关的演示效果。', '同时明确两种能力：当前可离线操作的 Blender 资产与工作流，以及需要用户配置外部多模态和 ComfyUI 后才会开启的真实生成。'])
  const steps = [
    ['画作与知识', '原画 · 配色 · 构图\n策展内容'],
    ['SceneSpec', '可校验的场景规范\n多模态策划（可配置）'],
    ['Blender', '空间 · 层次 · 笔触\n可再编辑源场景'],
    ['同源产物', 'GLB · 海报 · 视频\n相机镜头与故事板'],
    ['交互式学习', 'Three.js 漫游\n观察任务与创作'],
  ]
  steps.forEach(([head, body], i) => {
    const x = .65 + i * 2.43
    rect(s, x, 1.81, 2.03, 1.62, i === 1 ? 'D9E9E2' : 'E8F0E9', { radius: .04, line: C.line, lineWidth: .7 })
    text(s, head, x + .16, 2.02, 1.7, .39, { fontSize: 16, bold: true, color: C.teal })
    text(s, body, x + .16, 2.65, 1.74, .63, { fontSize: 13, color: C.muted, breakLine: false, valign: 'top', lineSpacingMultiple: 1.04 })
    if (i < steps.length - 1) text(s, '→', x + 2.03, 2.37, .40, .39, { fontSize: 22, color: C.coral, align: 'center' })
  })
  rect(s, .65, 3.98, 5.81, 2.27, '153C47', { radius: .05, line: '31525C', lineWidth: .5 })
  label(s, 'DELIVERED / 已交付', .94, 4.24, 3.49, { color: C.aqua })
  text(s, '真实三维展厅与画境\nGLB、Blender、MP4 下载\n视频/浏览交互、断点回退', .94, 4.79, 4.88, 1.16, { fontSize: 16, color: C.shell, breakLine: false })
  rect(s, 6.79, 3.98, 5.88, 2.27, 'E3EEE7', { radius: .05, line: C.line, lineWidth: .7 })
  label(s, 'CONFIGURABLE / 可配置', 7.05, 4.24, 4.20)
  text(s, '多模态图像分析 → 场景策划\nBlender 几何支持\nComfyUI 真实风格化视频', 7.05, 4.79, 4.88, 1.16, { fontSize: 16, color: C.deep, breakLine: false })
  label(s, 'NO FABRICATED MODEL RESULTS / 未配置即明确提示，不以演示素材代替生成', .65, 6.52, 10.58)
}

// 11 — Moat as a reusable educational/scene asset system.
{
  const s = base(11, 'MOAT / REUSABLE ARTISANAL ASSETS', '可持续积累的，是艺术教育的场景资产。', ['约 35 秒', '我们不把调一个模型当成护城河的来源。真正可积累的是：可以复核的知识内容、可组合的场景、可编辑的工程文件与可重复的教学流程。', '这四类资产可以在学校课程、家庭探索和机构主题展之间复用，而不是只服务一次比赛。'])
  const data = [
    ['01', '策展知识', '作品、构图、笔触与问题都被组织为可编辑、可校验的内容。'],
    ['02', '场景规范', '空间层次、几何配置、配色与镜头形成可扩展的 SceneSpec。'],
    ['03', '同源工程文件', '.blend、GLB、视频与网页来自同一场景，便于继续生产与验证。'],
    ['04', '学习流程', '观察、提问、探索与表达形成可以重复部署的教育工作流。'],
  ]
  data.forEach(([number_, heading, body], i) => {
    const y = 1.65 + i * 1.09
    text(s, number_, .65, y, .55, .3, { fontSize: 15, fontFace: LATIN, color: C.coral, bold: true })
    text(s, heading, 1.45, y - .04, 2.1, .38, { fontSize: 20, bold: true, color: C.deep })
    text(s, body, 4.20, y, 8.44, .56, { fontSize: 17, color: C.muted })
    if (i < 3) s.addShape(p.shapes.LINE, { x: 1.45, y: y + .77, w: 10.94, h: 0, line: { color: C.line, width: .65 } })
  })
  rect(s, .65, 6.08, 12.02, .64, 'DCECE4', { radius: .05, line: 'C3DCD0', lineWidth: .55 })
  text(s, '从一次性内容生成，走向可编辑、可组合、可用于课堂的教学工作流。', .89, 6.26, 11.49, .27, { fontSize: 16, bold: true, color: C.teal })
}

// 12 — Personas, not claimed customers.
{
  const s = base(12, 'APPLICATION / THREE LEARNING SETTINGS', '从一堂课，到一座数字美术馆。', ['约 40 秒', '展示三个应用设想，而不是把尚待洽谈的课堂或机构合作说成现状。', '共同的特点是：同一套场景资产能够面向不同学习目标重新编排。', '当前优先级是找到共创课程的老师和艺术教育机构，验证“哪些交互真的帮助观察”而不是堆叠功能。'], '应用设想：教师、学习者与机构角色尚未经过课堂和机构用户验证。')
  const cases = [
    ['老师 / 一堂美术课', '从一幅画切入构图与色彩。', '选择导览与观察视角，让学生围绕问题分组探索，再回到自己的镜头与表达。'],
    ['学习者 / 一次自主探索', '从好奇心进入创作。', '在展厅中自由选画，完成观察题，进入画境对照原作，再把看到的结构变成动画。'],
    ['馆校与机构 / 一次次策展', '从经典作品衍生学习空间。', '围绕主题扩充展陈、章节与互动任务，以可管理的数字内容支持美育活动。'],
  ]
  cases.forEach(([head, sub, body], i) => {
    const x = .65 + i * 4.09
    if (i === 0) image(s, assets.museum, x, 1.85, 3.82, 2.15)
    else if (i === 1) image(s, assets.world, x, 1.85, 3.82, 2.15)
    else image(s, assets.sky, x, 1.85, 3.82, 2.15)
    text(s, head, x, 4.21, 3.80, .44, { fontSize: 18, bold: true, color: C.deep })
    text(s, sub, x, 4.77, 3.80, .34, { fontSize: 15, bold: true, color: C.teal })
    text(s, body, x, 5.27, 3.70, 1.13, { fontSize: 14.5, color: C.muted, breakLine: false, valign: 'top', lineSpacingMultiple: 1.08 })
  })
}

// 13 — Rollout and planning, transparent about what is unvalidated.
{
  const s = base(13, 'ROADMAP / BUILD WITH EDUCATORS', '从可用的 Demo，到真正可用的教育产品。', ['约 40 秒', '当前已经把真正可运行和能下载结果的基础做出来，下一步不是首先制造更多效果，而是与教师共同验证学习过程。', '商业模式只讲规划：机构定制、内容服务与授权；不虚构营收、报价、客户或签约。'])
  const doneList = ['真实文件与资产可下载', 'API、漫游、模式回退测试', '真实视频与交互场景', '稳定的本地演示路径']
  const nextList = ['与教师共创并迭代课程', '收集实际课堂使用反馈', '打磨多模态场景与动画生成', '验证机构化投放与课程收费']
  text(s, '已实现 / BUILDING', .65, 1.76, 5.10, .37, { fontSize: 17, color: C.teal, bold: true })
  doneList.forEach((v, i) => text(s, `✓  ${v}`, .65, 2.31 + i * .55, 5.4, .34, { fontSize: 17, color: C.deep }))
  text(s, '待验证 / VALIDATE WITH USERS', 6.92, 1.76, 5.64, .37, { fontSize: 17, color: C.coral, bold: true })
  nextList.forEach((v, i) => text(s, `→  ${v}`, 6.92, 2.31 + i * .55, 5.53, .34, { fontSize: 17, color: C.deep }))
  s.addShape(p.shapes.LINE, { x: .65, y: 4.71, w: 12.02, h: 0, line: { color: C.line, width: .7 } })
  label(s, 'BUSINESS MODEL / 规划中的合作方式', .65, 4.98, 4.35)
  text(s, '面向学校与教育机构的空间和课程定制\n面向博物馆/馆校活动的内容共创与授权\n面向家庭学习者的主题探索与创意课程包', .65, 5.50, 6.67, .91, { fontSize: 16, color: C.muted, breakLine: false })
  const pathData = [['01', '课程共创'], ['02', '场景扩展'], ['03', '机构落地']]
  pathData.forEach(([n, v], i) => {
    const x = 8.09 + i * 1.5
    rect(s, x, 5.46, 1.25, .83, i === 0 ? '214A53' : 'E1ECE4', { radius: .05, line: i === 0 ? '386770' : C.line, lineWidth: .5 })
    text(s, `${n}\n${v}`, x + .1, 5.60, 1.05, .5, { fontSize: 12.5, color: i === 0 ? C.shell : C.teal, breakLine: false, align: 'center' })
  })
  label(s, 'WHAT IS BUILT VS WHAT IS NEXT / 所有商业数据只按规划表达', .65, 6.56, 10.96)
}

// 14 — Credible finish, no invented team facts.
{
  const s = base(14, 'ARTILUS / ART INSPIRES LEARNING', '', ['约 35 秒', '回到开场：一幅画不应该只是被看见，而应该成为一次进入、理解与表达的机会。', 'Artilus 当前已经有可操作的真实体验、可下载的工程资料和可以持续扩展的技术与教育路径。', '欢迎与艺术教育者与机构一起，验证下一幅可以被真正走进的世界。'], '真实可运行 Demo；其余商业与课堂计划明确标注待验证。', true)
  s.addImage({ path: assets.logo, x: .65, y: .66, w: 1.77, h: .49 })
  text(s, '每一次观看，\n都可以成为一次探索。', .65, 1.76, 5.13, 1.61, { fontSize: 35, color: C.shell, bold: true, lineSpacingMultiple: .95 })
  text(s, 'Artilus 让艺术学习有空间、有问题，\n也有继续创作的可能。', .65, 3.81, 5.28, .83, { fontSize: 20, color: 'BED5D1', breakLine: false })
  image(s, assets.world, 6.48, 1.36, 6.23, 4.4, { border: '4A727A' })
  const counts = [['7', '幅策展作品'], ['6', '章艺术导览'], ['3', '种交互体验']]
  counts.forEach(([n, label], i) => {
    const x = .65 + i * 1.84
    text(s, n, x, 5.21, .74, .51, { fontSize: 31, color: C.aqua, fontFace: LATIN, bold: true })
    text(s, label, x, 5.84, 1.63, .37, { fontSize: 14, color: 'BED5D1' })
  })
  label(s, 'MUSEUM → REIMAGINE → LIVING CANVAS', .65, 6.49, 5.30, { color: C.aqua })
}

await p.writeFile({ fileName: OUT })
console.log(JSON.stringify({ slides: 14, output: OUT, duration: '约 9 分钟', actualAssets: true }, null, 2))
