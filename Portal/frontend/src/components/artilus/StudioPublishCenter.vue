<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { PLATFORMS, assetExtension, blobToDataUrl, downloadBlob } from '../../artilus/studio.js'
import * as marketApi from '../../api/market.js'

const props = defineProps({
  source: { type: Object, required: true },
  draft: { type: Object, default: null },
  text: { type: Object, required: true },
  locale: { type: String, default: 'zh' },
})
const emit = defineEmits(['goto'])

const MAX_UPLOAD = 10 * 1024 * 1024
const platform = ref('xiaohongshu')
const caption = ref('')
const hashtagsInput = ref('')
const saving = ref(false)
const error = ref('')
const message = ref('')
const copied = ref(false)
const savedRecord = ref(null)
const community = ref([])
const loadingCommunity = ref(false)
let copyTimer = null

const currentPlatform = computed(() => PLATFORMS.find(item => item.id === platform.value) || PLATFORMS[0])
const kindLabel = computed(() => ({
  model3d: props.text.studioTab3d,
  short_video: props.text.studioTabVideo,
  merch: props.text.studioTabMerch,
})[props.draft?.kind] || '')

function parseTags(value) {
  const raw = String(value || '').split(/[\s,，、]+/).map(tag => tag.replace(/^#+/, '').trim()).filter(Boolean)
  return [...new Set(raw.map(tag => `#${tag}`))].slice(0, 12)
}
const tags = computed(() => parseTags(hashtagsInput.value))
const platformName = item => props.locale === 'zh' ? item.name_zh : item.name_en
const actionLabel = action => ({
  prepared: props.locale === 'zh' ? '已准备' : 'Prepared',
  copied: props.locale === 'zh' ? '已复制文案' : 'Caption copied',
  shared: props.locale === 'zh' ? '系统分享' : 'System share',
  opened: props.locale === 'zh' ? '打开创作中心' : 'Opened creator studio',
  exported: props.locale === 'zh' ? '已下载文件' : 'Asset downloaded',
})[action] || action

function resetForDraft() {
  const d = props.draft
  if (!d) { caption.value = ''; hashtagsInput.value = ''; savedRecord.value = null; return }
  caption.value = d.caption || ''
  hashtagsInput.value = (d.hashtags || []).join(' ')
  platform.value = d.platform || 'xiaohongshu'
  savedRecord.value = null
  message.value = ''
  error.value = ''
}
watch(() => props.draft, resetForDraft, { immediate: true })
watch([caption, hashtagsInput, platform], () => {
  if (savedRecord.value) savedRecord.value = null
})

async function refreshCommunity() {
  loadingCommunity.value = true
  try { community.value = await marketApi.listDerivatives() } catch { /* keep current list */ } finally { loadingCommunity.value = false }
}

async function saveRecord() {
  if (!props.draft) return
  if (!caption.value.trim()) {
    error.value = props.locale === 'zh' ? '请填写发布文案。' : 'Add a post caption first.'
    return
  }
  saving.value = true
  error.value = ''
  message.value = ''
  try {
    let asset
    let assetNote = ''
    const assetMime = String(props.draft.mime || '').split(';')[0]
    if (props.draft.blob) {
      if (props.draft.blob.size <= MAX_UPLOAD) {
        const raw = await blobToDataUrl(props.draft.blob)
        // Normalise e.g. "data:video/webm;codecs=vp9;base64,..." to the documented container MIME.
        const marker = raw.indexOf(';base64,')
        asset = marker > 0 ? `data:${assetMime};base64,${raw.slice(marker + 8)}` : raw
      } else {
        assetNote = props.text.studioAssetTooBig
      }
    }
    const payload = {
      artwork_id: props.source.artwork_id || props.source.id || 'custom',
      kind: props.draft.kind,
      title: props.draft.title,
      caption: caption.value.trim(),
      hashtags: tags.value,
      style: props.draft.style || '',
      platform: platform.value,
      agency: props.draft.agency || 'algorithmic-local',
      asset_mime: asset ? assetMime : undefined,
      asset,
    }
    const result = await marketApi.createDerivative(payload)
    savedRecord.value = result.derivative
    message.value = `${props.text.studioSaved} · ${result.derivative.id.slice(0, 8)}${assetNote ? ` · ${assetNote}` : ''}`
    await refreshCommunity()
  } catch (err) { error.value = err.message } finally { saving.value = false }
}

async function recordPublication(action) {
  if (!savedRecord.value) return
  try {
    const result = await marketApi.addPublication(savedRecord.value.id, { platform: platform.value, action, url: currentPlatform.value.home })
    savedRecord.value = result.derivative
    await refreshCommunity()
  } catch { /* audit call failure never blocks sharing */ }
}

async function copyCaption() {
  const value = `${caption.value.trim()}\n\n${tags.value.join(' ')}`.trim()
  error.value = ''
  let copiedOk = false
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(value)
      copiedOk = true
    }
  } catch { copiedOk = false }
  if (!copiedOk) {
    try {
      const area = document.createElement('textarea')
      area.value = value
      area.setAttribute('readonly', '')
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      copiedOk = document.execCommand('copy')
      area.remove()
    } catch { copiedOk = false }
  }
  if (!copiedOk) {
    error.value = props.locale === 'zh' ? '复制失败，请手动选择文本。' : 'Copy failed; select the text manually.'
    return
  }
  copied.value = true
  if (copyTimer) clearTimeout(copyTimer)
  copyTimer = setTimeout(() => { copied.value = false }, 2400)
  await recordPublication('copied')
}

async function systemShare() {
  error.value = ''
  if (!navigator.share) return
  const data = { title: props.draft?.title || props.source.title || 'Artilus', text: `${caption.value.trim()}\n\n${tags.value.join(' ')}` }
  try {
    if (props.draft?.blob && navigator.canShare) {
      const file = new File([props.draft.blob], props.draft.filename, { type: props.draft.mime })
      if (navigator.canShare({ files: [file] })) data.files = [file]
    }
    await navigator.share(data)
    await recordPublication('shared')
  } catch (err) {
    if (err?.name !== 'AbortError') error.value = err?.message || (props.locale === 'zh' ? '系统分享未能完成，请下载文件后手动上传。' : 'System sharing did not finish; download the file and upload manually.')
  }
}

function openPlatform() {
  recordPublication('opened')
}
function downloadDraft() {
  if (!props.draft?.blob) return
  downloadBlob(props.draft.blob, props.draft.filename)
  recordPublication('exported')
}
function recordAssetUrl(record) {
  return record.asset_url || ''
}

onMounted(refreshCommunity)
</script>

<template>
  <div class="publish-layout">
    <div class="publish-main">
      <section v-if="!draft" class="empty-draft">
        <span class="empty-icon">◈</span>
        <h2>{{ text.studioDraft }}</h2>
        <p>{{ text.studioNoDraft }}</p>
        <div class="goto-row">
          <button type="button" class="button-tonal" @click="emit('goto', 'model3d')">{{ text.studioTab3d }} ↗</button>
          <button type="button" class="button-tonal" @click="emit('goto', 'video')">{{ text.studioTabVideo }} ↗</button>
          <button type="button" class="button-tonal" @click="emit('goto', 'merch')">{{ text.studioTabMerch }} ↗</button>
        </div>
      </section>

      <template v-else>
        <section class="draft-card">
          <div class="draft-head">
            <div>
              <span class="draft-kind">{{ kindLabel }} · {{ text.studioAgencyLocal }}</span>
              <h2>{{ draft.title }}</h2>
              <p class="draft-meta">{{ locale === 'zh' ? (source.title_zh || source.title_en) : (source.title_en || source.title_zh) }} · {{ (draft.blob?.size / 1024 / 1024).toFixed(1) }} MB · {{ draft.mime }}</p>
            </div>
            <button type="button" class="button-tonal" @click="downloadDraft">{{ text.studioDownloadAsset }} ↓</button>
          </div>

          <div class="draft-preview" :class="draft.kind">
            <video v-if="draft.kind === 'short_video'" :src="draft.url" controls muted playsinline />
            <img v-else-if="draft.kind === 'merch'" :src="draft.url" :alt="draft.title" />
            <div v-else class="model-preview">
              <span class="model-glyph">⬡</span>
              <strong>GLB</strong>
              <small>{{ locale === 'zh' ? '三维浮雕模型已生成，可在 Blender 中打开或直接下载' : '3D relief GLB generated; open in Blender or download directly' }}</small>
              <a :href="draft.url" :download="draft.filename" class="model-link">{{ text.studioExportGLB }} ↓</a>
            </div>
          </div>

          <div class="draft-form">
            <label class="field">{{ text.studioCaption }}<textarea v-model="caption" rows="4" maxlength="2000" /></label>
            <label class="field">{{ text.studioHashtags }}<input v-model="hashtagsInput" maxlength="400" /></label>
            <div v-if="tags.length" class="tag-preview"><span v-for="tag in tags" :key="tag">{{ tag }}</span></div>
            <span class="field-label">{{ text.studioPlatform }}</span>
            <div class="platform-grid">
              <button v-for="item in PLATFORMS" :key="item.id" type="button" :class="{ active: platform === item.id }" @click="platform = item.id">{{ platformName(item) }}</button>
            </div>
          </div>

          <div class="share-actions">
            <button type="button" class="button-primary" :disabled="saving" @click="saveRecord">{{ saving ? text.checking : text.studioSaveRecord }} ↗</button>
            <button type="button" class="button-tonal" @click="copyCaption">{{ copied ? text.studioCopied : text.studioCopyCaption }}</button>
            <button type="button" class="button-tonal" :disabled="!draft.kind" @click="systemShare">{{ text.studioSystemShare }}</button>
            <a class="button-tonal platform-open" :href="currentPlatform.home" target="_blank" rel="noreferrer" @click="openPlatform">{{ text.studioOpenPlatform }} ↗</a>
          </div>
          <p v-if="message" class="note success" role="status">{{ message }}</p>
          <p v-if="error" class="note error" role="alert">{{ error }}</p>
          <p class="share-note">{{ text.studioShareNote }}</p>

          <div v-if="savedRecord" class="audit-card">
            <div class="audit-head">
              <span>{{ text.studioPublished }}</span>
              <small>{{ savedRecord.id.slice(0, 8) }} · {{ savedRecord.asset_stored ? (locale === 'zh' ? '作品文件已随记录保存' : 'asset stored with record') : (locale === 'zh' ? '仅保存文案与元数据' : 'copy and metadata only') }}</small>
            </div>
            <p v-if="!savedRecord.publications.length" class="audit-empty">{{ locale === 'zh' ? '尚未执行分享或下载动作；点击复制、系统分享、打开创作中心或下载后会在此留下审计记录。' : 'No share or download action yet; copy, system share, opening the creator studio or downloading will be audited here.' }}</p>
            <ul v-else class="audit-list">
              <li v-for="pub in savedRecord.publications" :key="pub.id"><strong>{{ actionLabel(pub.action) }}</strong><span>{{ pub.platform }} · {{ pub.created_at?.replace('T', ' ').slice(0, 16) }}</span></li>
            </ul>
          </div>
        </section>
      </template>
    </div>

    <aside class="publish-side">
      <div class="panel-eyebrow">{{ text.studioCommunity }} <span>{{ community.length }}</span></div>
      <p v-if="loadingCommunity && !community.length" class="empty-note">{{ text.checking }}</p>
      <p v-else-if="!community.length" class="empty-note">{{ locale === 'zh' ? '还没有社区再创作记录，上传第一件作品吧。' : 'No community remixes yet. Publish the first one.' }}</p>
      <div class="community-list">
        <article v-for="record in community" :key="record.id" class="community-card">
          <div class="community-head">
            <span class="kind-chip">{{ ({ model3d: text.studioTab3d, short_video: text.studioTabVideo, merch: text.studioTabMerch })[record.kind] }}</span>
            <span class="agency-chip">{{ record.agency === 'live-multimodal' ? text.studioAgencyLive : text.studioAgencyLocal }}</span>
            <time>{{ record.created_at?.slice(0, 10) }}</time>
          </div>
          <h3>{{ record.title }}</h3>
          <p class="author">{{ record.author_name }} · {{ record.artwork_id }}</p>
          <p class="caption">{{ record.caption }}</p>
          <div class="tags"><span v-for="tag in record.hashtags" :key="tag">{{ tag }}</span></div>
          <div class="community-foot">
            <span v-if="record.asset_url" class="asset-state">{{ locale === 'zh' ? '含可下载文件' : 'Downloadable asset' }}</span>
            <span v-else class="asset-state muted">{{ locale === 'zh' ? '仅文案记录' : 'Copy only' }}</span>
            <a v-if="record.asset_url" :href="recordAssetUrl(record)" target="_blank" rel="noreferrer" download>{{ text.studioDownloadAsset }} ↓</a>
          </div>
          <div v-if="record.publications.length" class="pub-dots">
            <span v-for="pub in record.publications.slice(0, 4)" :key="pub.id">{{ pub.platform }} · {{ actionLabel(pub.action) }}</span>
          </div>
        </article>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.publish-layout { display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 22px; align-items: start; }
.publish-main { min-width: 0; }
.empty-draft { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 380px; padding: 40px 28px; border: 1px dashed var(--line); border-radius: 16px; background: var(--surface-low); text-align: center; }
.empty-icon { color: var(--primary); font-size: 34px; }
.empty-draft h2 { margin: 14px 0 8px; font-size: 22px; }
.empty-draft p { max-width: 42ch; margin: 0; color: var(--text-dim); font-size: 12px; line-height: 1.8; }
.goto-row { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 20px; }
.goto-row button { min-height: 36px; padding: 7px 12px; border-radius: 9px; font-size: 11px; }
.draft-card { padding: 20px; border: 1px solid var(--line-soft); border-radius: 16px; background: var(--surface-low); }
.draft-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; }
.draft-kind { color: var(--primary); font-size: 9px; font-weight: 650; letter-spacing: .08em; }
.draft-head h2 { margin: 6px 0 3px; font-size: 22px; }
.draft-meta { margin: 0; color: var(--text-faint); font-size: 10px; }
.draft-head .button-tonal { flex: none; min-height: 34px; padding: 6px 11px; border-radius: 8px; font-size: 10px; }
.draft-preview { margin: 16px 0; overflow: hidden; border-radius: 12px; background: #0f2b34; }
.draft-preview video, .draft-preview img { display: block; width: 100%; max-height: 420px; object-fit: contain; background: #0b2028; }
.model-preview { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 7px; min-height: 200px; padding: 24px; color: #eef4ec; text-align: center; }
.model-glyph { color: var(--artilus-aqua); font-size: 44px; line-height: 1; }
.model-preview strong { font-family: var(--font-mono); font-size: 11px; letter-spacing: .12em; }
.model-preview small { max-width: 40ch; color: #b8ccc4; font-size: 10px; line-height: 1.7; }
.model-link { margin-top: 5px; color: var(--artilus-aqua); font-size: 11px; }
.draft-form { display: flex; flex-direction: column; gap: 10px; }
.field { display: flex; flex-direction: column; gap: 5px; color: var(--text-faint); font-size: 10px; }
.field textarea, .field input { width: 100%; padding: 9px 11px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--surface-lowest); color: var(--text); font-size: 12px; line-height: 1.7; }
.tag-preview { display: flex; flex-wrap: wrap; gap: 5px; }
.tag-preview span { padding: 3px 8px; border-radius: 999px; background: var(--primary-soft); color: var(--primary); font-size: 9px; }
.field-label { color: var(--text-faint); font-size: 10px; }
.platform-grid { display: flex; flex-wrap: wrap; gap: 6px; }
.platform-grid button { padding: 6px 10px; border: 1px solid var(--line-soft); border-radius: 7px; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.platform-grid button.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.share-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.share-actions button, .platform-open { min-height: 36px; padding: 7px 12px; border-radius: 9px; font-size: 11px; }
.share-actions .button-primary { min-height: 40px; padding: 8px 16px; }
.platform-open:hover { text-decoration: none; }
.note { margin: 10px 0 0; font-size: 11px; line-height: 1.7; }
.note.success { color: var(--primary); }
.note.error { color: var(--secondary); }
.share-note { margin: 12px 0 0; padding-top: 11px; border-top: 1px solid var(--line-soft); color: var(--text-faint); font-size: 9px; line-height: 1.75; }
.audit-card { margin-top: 15px; padding: 13px; border: 1px solid var(--line-soft); border-radius: 10px; background: var(--surface-lowest); }
.audit-head { display: flex; flex-direction: column; gap: 3px; }
.audit-head span { color: var(--primary); font-size: 10px; font-weight: 650; letter-spacing: .05em; }
.audit-head small { color: var(--text-faint); font-size: 9px; }
.audit-empty { margin: 8px 0 0; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.audit-list { margin: 8px 0 0; padding: 0; list-style: none; }
.audit-list li { display: flex; justify-content: space-between; gap: 10px; padding: 5px 0; border-top: 1px dashed var(--line-soft); font-size: 10px; }
.audit-list li:first-child { border-top: 0; }
.audit-list strong { font-weight: 600; }
.audit-list span { color: var(--text-faint); font-family: var(--font-mono); font-size: 8px; }

.publish-side { padding-left: 2px; }
.panel-eyebrow { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; color: var(--text-faint); font-size: 10px; letter-spacing: .09em; }
.panel-eyebrow > span { color: var(--primary); font-family: var(--font-mono); font-size: 9px; }
.empty-note { margin: 8px 0 14px; color: var(--text-faint); font-size: 11px; line-height: 1.8; }
.community-list { display: flex; flex-direction: column; gap: 10px; }
.community-card { padding: 13px; border: 1px solid var(--line-soft); border-radius: 12px; background: var(--surface-low); }
.community-head { display: flex; align-items: center; gap: 6px; }
.kind-chip, .agency-chip { padding: 3px 7px; border-radius: 999px; font-size: 8px; font-weight: 600; }
.kind-chip { background: var(--primary-container); color: var(--on-primary-container); }
.agency-chip { background: var(--surface-high); color: var(--text-dim); }
.community-head time { margin-left: auto; color: var(--text-faint); font-family: var(--font-mono); font-size: 8px; }
.community-card h3 { margin: 8px 0 2px; font-size: 12px; font-weight: 650; line-height: 1.45; }
.author { margin: 0 0 6px; color: var(--text-faint); font-size: 9px; }
.caption { margin: 0 0 7px; color: var(--text-dim); font-size: 10px; line-height: 1.7; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.tags { display: flex; flex-wrap: wrap; gap: 4px; }
.tags span { color: var(--primary); font-size: 8px; }
.community-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 9px; padding-top: 8px; border-top: 1px solid var(--line-soft); font-size: 9px; }
.asset-state { color: var(--text-dim); }
.asset-state.muted { color: var(--text-faint); }
.community-foot a { color: var(--primary); font-size: 9px; }
.pub-dots { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
.pub-dots span { padding: 2px 6px; border-radius: 5px; background: var(--surface-high); color: var(--text-faint); font-size: 8px; }
@media (min-width: 1000px) { .publish-side { position: sticky; top: 98px; max-height: calc(100svh - 116px); overflow-y: auto; scrollbar-width: thin; padding-right: 2px; } }
@media (max-width: 1000px) { .publish-layout { grid-template-columns: 1fr; } }
@media (max-width: 560px) { .draft-card { padding: 15px; } .draft-head { flex-direction: column; } .share-actions > * { flex: 1 1 100%; } }
</style>
