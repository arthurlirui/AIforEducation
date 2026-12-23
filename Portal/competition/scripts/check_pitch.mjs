import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import JSZip from 'jszip'

const file = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../Artilus_Startup_Competition.pptx')
const zip = await JSZip.loadAsync(fs.readFileSync(file))
const slides = Object.keys(zip.files).filter(name => /^ppt\/slides\/slide\d+\.xml$/.test(name))
const errors = [], warnings = [], fonts = new Map()

for (const slide of slides) {
  const xml = await zip.file(slide).async('string')
  if (/lorem|TODO|xxx|\[insert/i.test(xml)) errors.push(`${slide}: placeholder text`)
  for (const match of xml.matchAll(/sz="(\d+)"/g)) {
    const size = Number(match[1]) / 100
    fonts.set(size, (fonts.get(size) || 0) + 1)
    if (size < 12) warnings.push(`${slide}: ${size}pt text found (source lines may be intentionally smaller)`)
  }
  for (const shape of xml.matchAll(/<p:sp\b[\s\S]*?<\/p:sp>/g)) {
    const textNodes = [...shape[0].matchAll(/<a:t>([\s\S]*?)<\/a:t>/g)]
    if (!textNodes.length) continue
    const off = shape[0].match(/<a:off x="(-?\d+)" y="(-?\d+)"/)
    const size = shape[0].match(/<a:ext cx="(\d+)" cy="(\d+)"/)
    if (!off || !size) { errors.push(`${slide}: missing text-frame geometry`); continue }
    const x = Number(off[1]) / 914400, y = Number(off[2]) / 914400
    const w = Number(size[1]) / 914400, h = Number(size[2]) / 914400
    if (x < -.01 || y < -.01 || x + w > 13.34 || y + h > 7.501) {
      errors.push(`${slide}: text outside slide bounds: ${JSON.stringify({ x, y, w, h })}`)
    }
  }
}

const media = Object.keys(zip.files).filter(name => /^ppt\/media\/.+/.test(name) && !zip.files[name].dir)
const notes = Object.keys(zip.files).filter(name => /^ppt\/notesSlides\/notesSlide\d+\.xml$/.test(name))
if (slides.length !== 14) errors.push(`Expected 14 slides; received ${slides.length}`)
if (notes.length !== 14) errors.push(`Expected speaker notes on all 14 slides; received ${notes.length}`)
if (media.length < 12) errors.push(`Expected actual image assets; received only ${media.length}`)
for (const name of media) {
  const bytes = await zip.file(name).async('uint8array')
  if (!bytes.length) errors.push(`${name}: empty image`)
}
const report = {
  pptx: path.basename(file), fileBytes: fs.statSync(file).size,
  slides: slides.length, notes: notes.length, media: media.length,
  fontSizesPt: [...fonts].sort((a, b) => a[0] - b[0]).map(([size, count]) => ({ size, count })),
  errors, warnings,
}
fs.writeFileSync(path.resolve(path.dirname(file), 'deck-validation.json'), JSON.stringify(report, null, 2))
console.log(JSON.stringify(report, null, 2))
if (errors.length) process.exit(1)
