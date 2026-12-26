<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { renderMerch } from '../../demos/MerchMockup.js'
import { MERCH_PRODUCTS, buildCaption, canvasToBlob, downloadBlob, formatPrice, local, productById } from '../../artilus/studio.js'

const props = defineProps({
  source: { type: Object, required: true },
  text: { type: Object, required: true },
  locale: { type: String, default: 'zh' },
})
const emit = defineEmits(['publish'])

const canvas = ref(null)
const product = ref('poster')
const titleInput = ref('')
const artistInput = ref('')
const ready = ref(false)
const rendering = ref(false)
const error = ref('')
const message = ref('')
const lastBlob = ref(null)
let generation = 0

const productInfo = computed(() => productById(product.value))
const sourceTitle = computed(() => local(props.source, 'title', props.locale))
const sourceArtist = computed(() => local(props.source, 'artist', props.locale))
const productName = computed(() => props.locale === 'zh' ? productInfo.value.name_zh : productInfo.value.name_en)

async function render() {
  if (!canvas.value || !props.source?.image) return
  const token = ++generation
  rendering.value = true
  error.value = ''
  try {
    await renderMerch(canvas.value, product.value, {
      image: props.source.image,
      title: titleInput.value || sourceTitle.value,
      artist: artistInput.value || sourceArtist.value,
      palette: props.source.palette,
    })
    if (token !== generation) return
    const blob = await canvasToBlob(canvas.value, 'image/png')
    if (token !== generation) return
    lastBlob.value = blob
    ready.value = true
  } catch (err) { error.value = err.message } finally { if (token === generation) rendering.value = false }
}
async function ensureBlob() {
  if (lastBlob.value) return lastBlob.value
  await render()
  if (!lastBlob.value) throw new Error(props.text.studioMerchHint)
  return lastBlob.value
}
function filename() {
  return `artilus-${props.source.id || 'custom'}-${product.value}.png`
}
async function download() {
  try {
    const blob = await ensureBlob()
    downloadBlob(blob, filename())
    message.value = `${props.text.studioDownloadPNG} · ${(blob.size / 1024).toFixed(0)} KB`
  } catch (err) { error.value = err.message }
}
async function publish() {
  rendering.value = true
  error.value = ''
  try {
    const blob = await ensureBlob()
    const caption = buildCaption(props.source, { kind: 'merch', style: product.value, locale: props.locale })
    emit('publish', {
      kind: 'merch',
      title: `${titleInput.value || sourceTitle.value} · ${productName.value}`,
      style: product.value,
      caption: caption.caption,
      hashtags: caption.hashtags,
      platform: 'xiaohongshu',
      blob,
      mime: 'image/png',
      filename: filename(),
      agency: 'algorithmic-local',
      meta: { product: product.value, size: productInfo.value.size, price_cents: productInfo.value.price_cents },
    })
  } catch (err) { error.value = err.message } finally { rendering.value = false }
}

watch([product, titleInput, artistInput, () => props.source.image, () => props.locale], async () => {
  await render()
})
onMounted(async () => {
  titleInput.value = sourceTitle.value
  artistInput.value = sourceArtist.value
  await render()
})
onBeforeUnmount(() => { generation++ })
</script>

<template>
  <div class="merch-layout">
    <div class="merch-stage-wrap">
      <div class="mockup-frame">
        <canvas ref="canvas" class="mockup-canvas" :aria-label="`${productName} mockup`" />
        <div class="stage-tag"><span></span>MERCH MOCKUP · {{ productName }}</div>
        <div v-if="rendering && !ready" class="canvas-loading">{{ text.studioPreparing }}</div>
      </div>
      <div class="stage-caption">
        <span>{{ text.studioMerchHint }}</span>
        <span class="mono">{{ text.studioAgencyLocal }} · Canvas 1200×1200</span>
      </div>
    </div>

    <aside class="merch-controls">
      <section class="control-card">
        <span class="control-label">{{ text.studioProduct }}</span>
        <div class="product-grid">
          <button v-for="item in MERCH_PRODUCTS" :key="item.id" type="button" :class="{ active: product === item.id }" @click="product = item.id">
            <strong>{{ locale === 'zh' ? item.name_zh : item.name_en }}</strong>
            <small>{{ formatPrice(item.price_cents, locale) }}</small>
          </button>
        </div>
        <label class="field">{{ text.studioTitleText }}<input v-model="titleInput" maxlength="40" :placeholder="sourceTitle" /></label>
        <label class="field">{{ text.studioSubtitleText }}<input v-model="artistInput" maxlength="40" :placeholder="sourceArtist" /></label>
      </section>

      <section class="control-card spec-card">
        <span class="control-label">{{ text.studioSpec }}</span>
        <dl class="spec-list">
          <div><dt>{{ text.studioMerchSize }}</dt><dd>{{ productInfo.size }}</dd></div>
          <div><dt>{{ text.studioMerchMaterial }}</dt><dd>{{ locale === 'zh' ? productInfo.material_zh : productInfo.material_en }}</dd></div>
          <div><dt>{{ text.studioSuggestedPrice }}</dt><dd>{{ formatPrice(productInfo.price_cents, locale) }}</dd></div>
        </dl>
        <div class="action-row">
          <button type="button" class="button-primary" :disabled="rendering" @click="download">{{ text.studioDownloadPNG }} ↓</button>
          <button type="button" class="button-tonal" :disabled="rendering" @click="publish">{{ text.studioSaveDraft }} ↗</button>
        </div>
        <p v-if="message" class="control-note success" role="status">{{ message }}</p>
        <p v-if="error" class="control-note error" role="alert">{{ error }}</p>
        <p class="control-note">{{ locale === 'zh' ? '样机图由本地 Canvas 实时生成，仅作设计打样与上架素材，不包含真实商品库存或下单通道。' : 'Mockups are composed locally on Canvas for sampling and listing assets; no physical stock or checkout is implied.' }}</p>
      </section>
    </aside>
  </div>
</template>

<style scoped>
.merch-layout { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 22px; align-items: start; }
.merch-stage-wrap { min-width: 0; }
.mockup-frame { position: relative; width: min(560px, 100%); aspect-ratio: 1 / 1; margin: 0 auto; overflow: hidden; border-radius: 16px; background: #efe7d8; box-shadow: 0 16px 46px rgba(0,0,0,.2); }
.mockup-canvas { display: block; width: 100%; height: 100%; }
.stage-tag { position: absolute; top: 13px; left: 13px; display: inline-flex; align-items: center; gap: 6px; padding: 6px 10px; border-radius: 7px; background: rgba(7,26,32,.66); color: #eef4ec; font-family: var(--font-mono); font-size: 8px; letter-spacing: .05em; pointer-events: none; }
.stage-tag span { width: 5px; height: 5px; border-radius: 50%; background: var(--artilus-aqua); }
.canvas-loading { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; background: rgba(239,231,216,.85); color: #173e46; font-size: 11px; }
.stage-caption { display: flex; justify-content: space-between; gap: 18px; max-width: 640px; margin: 12px auto 0; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.mono { font-family: var(--font-mono); white-space: nowrap; }
.merch-controls { display: flex; flex-direction: column; gap: 12px; }
.control-card { padding: 15px; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); }
.control-label { display: block; margin: 12px 0 7px; color: var(--text-faint); font-size: 10px; letter-spacing: .06em; }
.control-label:first-child { margin-top: 0; }
.product-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.product-grid button { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; padding: 8px 9px; border: 1px solid var(--line-soft); border-radius: 8px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.product-grid button:hover { background: var(--primary-soft); }
.product-grid button.active { border-color: var(--primary); background: var(--primary-soft); }
.product-grid strong { font-size: 10px; font-weight: 600; }
.product-grid small { color: var(--text-faint); font-size: 9px; }
.field { display: flex; flex-direction: column; gap: 5px; margin-top: 11px; color: var(--text-faint); font-size: 10px; }
.field input { width: 100%; padding: 8px 10px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--surface-lowest); color: var(--text); font-size: 11px; }
.spec-list { margin: 0; }
.spec-list div { display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; border-bottom: 1px dashed var(--line-soft); font-size: 10px; }
.spec-list div:last-child { border-bottom: 0; }
.spec-list dt { color: var(--text-faint); }
.spec-list dd { margin: 0; color: var(--text); text-align: right; }
.action-row { display: flex; flex-direction: column; gap: 8px; margin-top: 12px; }
.action-row button { width: 100%; min-height: 38px; padding: 8px 12px; border-radius: 9px; font-size: 11px; }
.control-note { margin: 9px 0 0; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.control-note.success { color: var(--primary); }
.control-note.error { color: var(--secondary); }
@media (max-width: 900px) { .merch-layout { grid-template-columns: 1fr; } .merch-controls { display: grid; grid-template-columns: 1fr 1fr; align-items: start; } }
@media (max-width: 560px) { .merch-controls { grid-template-columns: 1fr; } .mockup-frame { border-radius: 12px; } .stage-caption { display: block; } .mono { display: block; margin-top: 4px; } }
</style>
