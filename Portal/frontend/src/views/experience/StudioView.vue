<script setup>
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { useI18n } from 'vue-i18n'
import { loadCurated } from '../../artilus/content.js'
import { artilusText } from '../../artilus/text.js'
import { local } from '../../artilus/studio.js'
import ExperienceShell from '../../components/artilus/ExperienceShell.vue'
import StudioModelTab from '../../components/artilus/StudioModelTab.vue'
import StudioVideoTab from '../../components/artilus/StudioVideoTab.vue'
import StudioMerchTab from '../../components/artilus/StudioMerchTab.vue'
import StudioPublishCenter from '../../components/artilus/StudioPublishCenter.vue'

const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const catalog = ref(null)
const loadError = ref('')
const selectedId = ref('starry-night')
const custom = ref(null)
const customTitle = ref('')
const customError = ref('')
const tab = ref('model3d')
const draft = shallowRef(null)

const tabs = computed(() => [
  { id: 'model3d', label: text.value.studioTab3d },
  { id: 'video', label: text.value.studioTabVideo },
  { id: 'merch', label: text.value.studioTabMerch },
  { id: 'publish', label: text.value.studioTabPublish },
])
const paletteFor = color => [color || '#4a7fb5', '#0b1b3f', '#163b46', '#f5d76e', '#d47b5e']

const source = computed(() => {
  if (selectedId.value === 'custom') {
    const title = customTitle.value.trim() || text.value.studioCustomTitle
    return {
      id: 'custom', artwork_id: 'custom', image: custom.value?.image || '',
      title_zh: title, title_en: title, artist_zh: '', artist_en: '',
      lesson_zh: '', lesson_en: '', color: '#4a7fb5', palette: paletteFor('#4a7fb5'),
    }
  }
  const art = catalog.value?.artworks.find(item => item.id === selectedId.value) || catalog.value?.artworks[0]
  if (!art) return null
  return {
    id: art.id, artwork_id: art.id, image: art.image,
    title_zh: art.title_zh, title_en: art.title_en,
    artist_zh: art.artist_zh, artist_en: art.artist_en,
    lesson_zh: art.lesson_zh, lesson_en: art.lesson_en,
    color: art.color, palette: paletteFor(art.color),
  }
})
const sourceLabel = computed(() => local(source.value, 'title', locale.value))

function clearDraft() {
  if (draft.value?.url) URL.revokeObjectURL(draft.value.url)
  draft.value = null
}
function selectSource(id) {
  if (selectedId.value === id) return
  selectedId.value = id
  clearDraft()
  customError.value = ''
}
function chooseCustom(event) {
  const file = event.target.files?.[0]
  customError.value = ''
  if (!file) return
  if (!['image/png', 'image/jpeg'].includes(file.type)) {
    customError.value = locale.value === 'zh' ? '请选择 PNG 或 JPG 图片。' : 'Choose a PNG or JPG image.'
    event.target.value = ''
    return
  }
  if (file.size > 8 * 1024 * 1024) {
    customError.value = locale.value === 'zh' ? '图片不能超过 8 MB。' : 'The image must be 8 MB or smaller.'
    event.target.value = ''
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    custom.value = { image: String(reader.result || '') }
    selectedId.value = 'custom'
    clearDraft()
  }
  reader.onerror = () => { customError.value = locale.value === 'zh' ? '无法读取所选图片。' : 'Could not read the selected image.' }
  reader.readAsDataURL(file)
}
function handlePublish(payload) {
  if (!payload?.blob) return
  clearDraft()
  draft.value = { ...payload, url: URL.createObjectURL(payload.blob) }
  tab.value = 'publish'
}
function goto(id) {
  tab.value = id
}

onMounted(async () => {
  document.title = `${text.value.studioTitle} — Artilus`
  try { catalog.value = await loadCurated() } catch (err) { loadError.value = err.message }
})
onBeforeUnmount(clearDraft)
</script>

<template>
  <ExperienceShell hide-mode-switch :step="text.studioStep" :title="text.studioTitle" :subtitle="text.studioSubtitle">
    <template #stage>
      <section class="source-bar">
        <div class="source-head">
          <span class="control-label">{{ text.studioSource }}</span>
          <span class="source-current">{{ sourceLabel }}<small>{{ text.studioAgencyLocal }} · {{ locale === 'zh' ? '算法生成，可自由传播与再编辑' : 'algorithmic output, free to remix and share' }}</small></span>
        </div>
        <div class="source-strip">
          <button
            v-for="art in catalog?.artworks || []" :key="art.id" type="button" class="source-chip"
            :class="{ active: selectedId === art.id }" :aria-pressed="selectedId === art.id" @click="selectSource(art.id)"
          >
            <img :src="art.image" :alt="local(art, 'title', locale)" />
            <span><strong>{{ local(art, 'title', locale) }}</strong><small>{{ local(art, 'artist', locale) }}</small></span>
          </button>
          <button type="button" class="source-chip upload-chip" :class="{ active: selectedId === 'custom' }" :aria-pressed="selectedId === 'custom'" @click="selectedId = 'custom'">
            <span class="upload-glyph">＋</span>
            <span><strong>{{ text.studioUpload }}</strong><small>{{ text.studioCustomHint }}</small></span>
          </button>
          <label class="upload-trigger" :title="text.studioUpload">
            <input type="file" accept="image/png,image/jpeg" @change="chooseCustom" />
            <span>{{ custom?.image ? (locale === 'zh' ? '更换图片' : 'Replace image') : (locale === 'zh' ? '选择本地图片' : 'Choose local file') }}</span>
          </label>
        </div>
        <label v-if="selectedId === 'custom'" class="custom-field">
          <span>{{ locale === 'zh' ? '作品标题（用于生成文案与样机）' : 'Artwork title (used in captions and mockups)' }}</span>
          <input v-model="customTitle" maxlength="40" :placeholder="text.studioCustomTitle" />
        </label>
        <p v-if="customError" class="error" role="alert">{{ customError }}</p>
        <p v-if="loadError" class="error" role="alert">{{ loadError }}</p>
      </section>

      <section v-if="selectedId === 'custom' && !custom?.image" class="need-source">
        <span>◇</span>
        <p>{{ locale === 'zh' ? '上传一张自己的作品图片，或回到上方选择一幅馆藏名作作为母题。' : 'Upload your own artwork image, or choose a collection work above as the source.' }}</p>
      </section>
      <template v-else-if="source?.image">
        <div class="studio-tabs" role="tablist">
          <button v-for="item in tabs" :key="item.id" type="button" role="tab" :aria-selected="tab === item.id" :class="{ active: tab === item.id, publish: item.id === 'publish' }" @click="tab = item.id">
            {{ item.label }}<i v-if="item.id === 'publish' && draft"> ●</i>
          </button>
        </div>
        <StudioModelTab v-if="tab === 'model3d'" :key="`model-${source.image.slice(-24)}`" :source="source" :text="text" :locale="locale" @publish="handlePublish" />
        <StudioVideoTab v-else-if="tab === 'video'" :key="`video-${source.image.slice(-24)}`" :source="source" :text="text" :locale="locale" @publish="handlePublish" />
        <StudioMerchTab v-else-if="tab === 'merch'" :key="`merch-${source.image.slice(-24)}`" :source="source" :text="text" :locale="locale" @publish="handlePublish" />
        <StudioPublishCenter v-else :source="source" :draft="draft" :text="text" :locale="locale" @goto="goto" />
      </template>
      <p v-else-if="loadError" class="need-source">{{ loadError }}</p>

      <section class="pipeline-band">
        <header><span class="section-label">FROM ARTWORK TO EVERYDAY LIFE</span><h2>{{ locale === 'zh' ? '一件作品，四种去向' : 'One artwork, four destinations' }}</h2></header>
        <div class="pipeline-grid">
          <article><span>01</span><h3>{{ text.studioTab3d }}</h3><p>{{ locale === 'zh' ? '明度驱动的真实浮雕网格，导出 GLB 进入 Blender 或三维展示。' : 'A luminance-driven relief mesh exported as GLB for Blender or 3D display.' }}</p></article>
          <article><span>02</span><h3>{{ text.studioTabVideo }}</h3><p>{{ locale === 'zh' ? '9:16 竖屏短片模板，实时预览并录制为 WebM，可直接带去剪辑。' : '9:16 vertical templates, live preview and WebM recording for editing.' }}</p></article>
          <article><span>03</span><h3>{{ text.studioTabMerch }}</h3><p>{{ locale === 'zh' ? '海报、帆布袋、T 恤、手机壳、马克杯与明信片六种样机。' : 'Six mockups: poster, tote, T-shirt, phone case, mug and postcard set.' }}</p></article>
          <article><span>04</span><h3>{{ text.studioTabPublish }}</h3><p>{{ locale === 'zh' ? '自动生成中英文文案与话题标签，整理平台入口并审计分享动作。' : 'Bilingual captions and hashtags with platform entry points and share audit.' }}</p></article>
        </div>
      </section>

      <footer class="next-station">
        <span>05 / 06 · ARTILUS REMIX STUDIO</span>
        <router-link to="/experience/market">{{ text.market }} <strong>↗</strong></router-link>
      </footer>
    </template>
  </ExperienceShell>
</template>

<style scoped>
.source-bar { margin-bottom: 20px; padding: 15px 16px; border: 1px solid var(--line-soft); border-radius: 15px; background: var(--surface-low); }
.source-head { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; margin-bottom: 11px; }
.control-label { color: var(--text-faint); font-size: 10px; letter-spacing: .08em; }
.source-current { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; font-size: 13px; font-weight: 600; }
.source-current small { color: var(--text-faint); font-size: 9px; font-weight: 400; }
.source-strip { display: flex; gap: 7px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: thin; }
.source-chip { display: flex; align-items: center; gap: 8px; flex: 0 0 auto; padding: 5px 11px 5px 5px; border: 1px solid var(--line-soft); border-radius: 10px; background: transparent; color: var(--text); text-align: left; cursor: pointer; }
.source-chip:hover { background: var(--primary-soft); }
.source-chip.active { border-color: var(--primary); background: var(--primary-soft); }
.source-chip img { width: 40px; height: 40px; object-fit: cover; border-radius: 6px; }
.source-chip > span:last-child { display: flex; flex-direction: column; gap: 1px; }
.source-chip strong { font-size: 10px; font-weight: 600; white-space: nowrap; }
.source-chip small { color: var(--text-faint); font-size: 8px; white-space: nowrap; }
.upload-chip { border-style: dashed; }
.upload-glyph { display: inline-flex; align-items: center; justify-content: center; width: 40px; height: 40px; border-radius: 6px; background: var(--surface-high); color: var(--primary); font-size: 19px; }
.upload-trigger { position: relative; flex: 0 0 auto; display: inline-flex; align-items: center; padding: 6px 11px; border: 1px solid var(--line-soft); border-radius: 9px; color: var(--text-faint); font-size: 10px; cursor: pointer; white-space: nowrap; }
.upload-trigger:hover { color: var(--primary); border-color: var(--primary); }
.upload-trigger input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.custom-field { display: flex; flex-direction: column; gap: 5px; margin-top: 11px; color: var(--text-faint); font-size: 10px; }
.custom-field input { max-width: 360px; padding: 8px 10px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--surface-lowest); color: var(--text); font-size: 12px; }
.error { margin: 9px 0 0; color: var(--secondary); font-size: 11px; }
.need-source { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; min-height: 320px; padding: 32px; border: 1px dashed var(--line); border-radius: 15px; background: var(--surface-low); text-align: center; color: var(--text-dim); font-size: 12px; }
.need-source > span { color: var(--primary); font-size: 26px; }
.studio-tabs { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 18px; padding: 4px; border-radius: 12px; background: var(--surface-low); }
.studio-tabs button { flex: 1 1 120px; min-height: 38px; padding: 7px 13px; border: 0; border-radius: 9px; background: transparent; color: var(--text-faint); font-size: 12px; cursor: pointer; }
.studio-tabs button.active { background: var(--primary-container); color: var(--on-primary-container); }
.studio-tabs button.publish.active { background: var(--secondary-container); color: var(--on-secondary-container); }
.studio-tabs i { font-style: normal; color: var(--secondary); font-size: 9px; }
.pipeline-band { margin-top: 44px; padding-top: 24px; border-top: 1px solid var(--line-soft); }
.pipeline-band header { margin-bottom: 17px; }
.section-label { color: var(--secondary); font-size: 9px; letter-spacing: .12em; }
.pipeline-band h2 { margin: 8px 0 0; font-family: var(--font-editorial); font-size: clamp(24px, 2.4vw, 32px); font-weight: 400; letter-spacing: -.02em; }
.pipeline-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.pipeline-grid article { padding: 16px; border-radius: 12px; background: var(--surface-low); }
.pipeline-grid article > span { color: var(--primary); font-family: var(--font-mono); font-size: 9px; }
.pipeline-grid h3 { margin: 8px 0 5px; font-size: 13px; font-weight: 600; }
.pipeline-grid p { margin: 0; color: var(--text-dim); font-size: 10px; line-height: 1.75; }
.next-station { display: flex; align-items: center; justify-content: space-between; margin: 34px 0 28px; padding-top: 22px; border-top: 1px solid var(--line-soft); color: var(--text-faint); font-family: var(--font-mono); font-size: 10px; }
.next-station a { font-family: var(--font-body); font-size: 14px; color: var(--text); }
.next-station a:hover { color: var(--primary); text-decoration: none; }
.next-station strong { color: var(--primary); font-weight: 400; font-size: 20px; }
@media (max-width: 900px) { .pipeline-grid { grid-template-columns: repeat(2, 1fr); } }
@media (max-width: 560px) { .source-head { flex-direction: column; gap: 4px; } .source-current { align-items: flex-start; } .pipeline-grid { grid-template-columns: 1fr; } .next-station a { font-size: 12px; } }
</style>
