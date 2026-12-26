<script setup>
/**
 * VideoMotionLab — homepage image-to-video studio.
 * Supports the online Seedance (Volcengine Ark) API and a local ComfyUI workflow.
 * Jobs are created and polled through /api/video/*; generated clips are served by the backend.
 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import api from '../api/index.js'
import { useContentStore } from '../stores/content.js'

const { t } = useI18n()
const content = useContentStore()

const providers = ref([])
const providersLoading = ref(true)
const providersError = ref('')
const providerId = ref('seedance')
const model = ref('')
const duration = ref(5)
const ratio = ref('adaptive')
const resolution = ref('720p')

const prompt = ref('')
const imageData = ref('')
const imageMeta = ref({ name: '', width: 0, height: 0 })
const dragOver = ref(false)
const fileInput = ref(null)

const generating = ref(false)
const activeJob = ref(null)
const jobError = ref('')
const elapsed = ref(0)
const recentJobs = ref([])

let pollTimer = null
let elapsedTimer = null
let pollFails = 0

const currentProvider = computed(
  () => providers.value.find((p) => p.id === providerId.value) || null,
)

const samples = computed(() =>
  content.media
    .filter((m) => m.kind === 'image' && m.id.startsWith('shared-'))
    .slice(0, 3)
    .map((m) => ({ id: m.id, url: m.url, name: m.id.replace('shared-', '').replace(/-/g, ' ') })),
)

const imageHint = computed(() => {
  const { width, height } = imageMeta.value
  if (!width || !height) return ''
  if (width < 300 || height < 300) return t('video.warnSmall')
  const ar = width / height
  if (ar < 0.4 || ar > 2.5) return t('video.warnRatio')
  return ''
})

const canGenerate = computed(
  () => !!imageData.value && !!currentProvider.value?.available && !generating.value && !providersLoading.value,
)

const hasVideo = computed(
  () => activeJob.value?.status === 'succeeded' && !!activeJob.value?.video_url,
)
const isBusy = computed(
  () => generating.value || ['queued', 'running'].includes(activeJob.value?.status),
)
const busyImage = computed(() => activeJob.value?.input_url || imageData.value)
const busyText = computed(() => {
  if (!activeJob.value) return t('video.busy.submitting')
  return activeJob.value.status === 'queued' ? t('video.busy.queued') : t('video.busy.running')
})
const statusText = computed(() =>
  activeJob.value ? statusLabel(activeJob.value.status) : t('video.status.queued'),
)
const statusClass = computed(() => activeJob.value?.status || (generating.value ? 'queued' : ''))

function statusLabel(status) {
  return t(`video.status.${status}`)
}

function providerLabel(id) {
  return providers.value.find((p) => p.id === id)?.label || id
}

function ratioLabel(value) {
  return value === 'adaptive' ? t('video.ratio.adaptive') : value
}

function apiDetail(error, fallback) {
  if (error?.code === 'ECONNABORTED') return t('video.errTimeout')
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string' && detail) return detail
  if (Array.isArray(detail) && detail.length) {
    return detail.map((item) => item?.msg || String(item)).join('; ')
  }
  return fallback
}

function applyDefaults(reset = false) {
  const p = currentProvider.value
  if (!p) return
  const modelIds = (p.models || []).map((m) => m.id)
  if (reset || !modelIds.includes(model.value)) {
    model.value = p.default_model || modelIds[0] || ''
  }
  if (reset || !p.ratios.includes(ratio.value)) {
    ratio.value = p.default_ratio || p.ratios[0] || ''
  }
  if (reset || !p.resolutions.includes(resolution.value)) {
    resolution.value = p.default_resolution || p.resolutions[0] || ''
  }
  if (reset || !p.durations.includes(duration.value)) {
    duration.value = p.default_duration || p.durations[0] || 5
  }
}

async function loadProviders() {
  providersLoading.value = true
  if (!providers.value.length) providersError.value = ''
  try {
    const { data } = await api.get('/video/providers')
    providers.value = Array.isArray(data) ? data : []
    const exists = providers.value.some((p) => p.id === providerId.value)
    if (!exists) {
      const preferred =
        providers.value.find((p) => p.id === 'seedance' && p.available) ||
        providers.value.find((p) => p.available) ||
        providers.value[0]
      providerId.value = preferred?.id || 'seedance'
      applyDefaults(true)
    } else {
      applyDefaults(false)
    }
    providersError.value = ''
  } catch (e) {
    if (!providers.value.length) providersError.value = apiDetail(e, t('video.errLoad'))
  } finally {
    providersLoading.value = false
  }
}

async function loadRecent() {
  try {
    const { data } = await api.get('/video/jobs', { params: { limit: 6 } })
    if (!Array.isArray(data)) return
    recentJobs.value = data
    if (!activeJob.value && !generating.value) {
      const latest = data.find((j) => j.status === 'succeeded')
      if (latest) activeJob.value = latest
    }
  } catch {
    // Recent history is non-critical; keep the studio usable.
  }
}

function selectProvider(id) {
  if (providerId.value === id) return
  providerId.value = id
  jobError.value = ''
  applyDefaults(true)
}

// ---- image handling ----

const ALLOWED_TYPES = ['image/png', 'image/jpeg', 'image/webp']
const MAX_SIDE = 2048
const MAX_FILE_BYTES = 30 * 1024 * 1024
const MAX_DATA_CHARS = 24 * 1024 * 1024

function readFileAsDataURL(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(new Error('read failed'))
    reader.readAsDataURL(file)
  })
}

function loadImageElement(src) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = () => reject(new Error('decode failed'))
    img.src = src
  })
}

async function normalizeImage(file) {
  const dataUrl = await readFileAsDataURL(file)
  let img
  try {
    img = await loadImageElement(dataUrl)
  } catch {
    throw new Error('decode')
  }
  let width = img.naturalWidth || img.width
  let height = img.naturalHeight || img.height
  const keep =
    ALLOWED_TYPES.includes(file.type) &&
    Math.max(width, height) <= MAX_SIDE &&
    dataUrl.length <= MAX_DATA_CHARS
  if (keep) return { dataUrl, width, height }

  const scale = Math.min(1, MAX_SIDE / Math.max(width, height, 1))
  const w = Math.max(1, Math.round(width * scale))
  const h = Math.max(1, Math.round(height * scale))
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d')
  ctx.drawImage(img, 0, 0, w, h)
  let out = canvas.toDataURL('image/webp', 0.92)
  if (!out.startsWith('data:image/webp')) {
    // Fallback for browsers without WebP export: flatten onto white for JPEG.
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, w, h)
    ctx.drawImage(img, 0, 0, w, h)
    out = canvas.toDataURL('image/jpeg', 0.92)
  }
  return { dataUrl: out, width: w, height: h }
}

async function handleFile(file) {
  if (!file) return
  jobError.value = ''
  if (!file.type.startsWith('image/')) {
    jobError.value = t('video.errImageType')
    return
  }
  if (file.size > MAX_FILE_BYTES) {
    jobError.value = t('video.errImageSize')
    return
  }
  try {
    const normalized = await normalizeImage(file)
    imageData.value = normalized.dataUrl
    imageMeta.value = {
      name: file.name || 'sample',
      width: normalized.width,
      height: normalized.height,
    }
  } catch {
    jobError.value = t('video.errImageRead')
  }
}

function pickFile() {
  fileInput.value?.click()
}

function onFileChange(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  handleFile(file)
}

function onDrop(e) {
  dragOver.value = false
  handleFile(e.dataTransfer?.files?.[0])
}

async function useSample(sample) {
  jobError.value = ''
  try {
    const res = await fetch(sample.url)
    if (!res.ok) throw new Error('fetch')
    const blob = await res.blob()
    const type = blob.type || 'image/jpeg'
    const ext = type.split('/')[1] || 'jpg'
    const file = new File([blob], `${sample.name}.${ext}`, { type })
    await handleFile(file)
  } catch {
    jobError.value = t('video.errSample')
  }
}

// ---- job submission and polling ----

function stopPolling() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
  if (elapsedTimer) {
    clearInterval(elapsedTimer)
    elapsedTimer = null
  }
}

function beginElapsed(startIso) {
  const start = startIso ? new Date(startIso).getTime() : Date.now()
  const update = () => {
    elapsed.value = Math.max(0, Math.floor((Date.now() - start) / 1000))
  }
  update()
  if (elapsedTimer) clearInterval(elapsedTimer)
  elapsedTimer = setInterval(update, 1000)
}

function startPolling(id) {
  stopPolling()
  pollFails = 0
  generating.value = true
  beginElapsed(activeJob.value?.created_at)
  const tick = async () => {
    try {
      const { data } = await api.get(`/video/jobs/${id}`)
      activeJob.value = data
      pollFails = 0
      if (data.status === 'succeeded') {
        generating.value = false
        stopPolling()
        loadRecent()
        return
      }
      if (data.status === 'failed') {
        generating.value = false
        stopPolling()
        loadRecent()
        return
      }
      pollTimer = setTimeout(tick, 2600)
    } catch (e) {
      pollFails += 1
      if (pollFails >= 5) {
        generating.value = false
        jobError.value = apiDetail(e, t('video.errLost'))
        stopPolling()
        return
      }
      pollTimer = setTimeout(tick, 3200)
    }
  }
  tick()
}

async function generate() {
  jobError.value = ''
  if (!imageData.value) {
    jobError.value = t('video.errImage')
    return
  }
  const p = currentProvider.value
  if (!p || !p.available) {
    jobError.value = p?.reason || t('video.errProvider')
    return
  }
  stopPolling()
  generating.value = true
  activeJob.value = null
  elapsed.value = 0
  try {
    const { data } = await api.post(
      '/video/generate',
      {
        provider: p.id,
        image: imageData.value,
        prompt: prompt.value.trim(),
        model: model.value,
        duration: duration.value,
        ratio: ratio.value,
        resolution: resolution.value,
      },
      { timeout: 120000 },
    )
    activeJob.value = data
    if (data.status === 'failed') {
      generating.value = false
      loadRecent()
      return
    }
    startPolling(data.id)
  } catch (e) {
    generating.value = false
    jobError.value = apiDetail(e, t('video.errSubmit'))
  }
}

function openJob(job) {
  jobError.value = ''
  activeJob.value = job
  if (job.status === 'queued' || job.status === 'running') {
    startPolling(job.id)
  } else {
    stopPolling()
    generating.value = false
  }
}

function playPreview(e) {
  e.currentTarget.play?.().catch(() => {})
}

function pausePreview(e) {
  e.currentTarget.pause?.()
}

onMounted(() => {
  loadProviders()
  loadRecent()
})

onBeforeUnmount(() => stopPolling())
</script>

<template>
  <section id="motion-lab" class="motion-lab" v-reveal aria-labelledby="motion-lab-title">
    <div class="eyebrow"><span class="no">01</span><span class="label">{{ t('video.eyebrow') }}</span></div>
    <div class="lab-head">
      <div>
        <h2 id="motion-lab-title" class="lab-title">{{ t('video.title') }}</h2>
        <p class="lab-sub">{{ t('video.sub') }}</p>
      </div>
      <button type="button" class="refresh-btn" :disabled="providersLoading" @click="loadProviders">
        <svg class="refresh-icon" :class="{ spin: providersLoading }" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v4.5h-4.5" />
        </svg>
        {{ t('video.refresh') }}
      </button>
    </div>

    <div v-if="providersError && !providers.length" class="lab-error lab-load-error" role="alert">
      <span>{{ providersError }}</span>
      <button type="button" class="button-tonal" @click="loadProviders">{{ t('video.retry') }}</button>
    </div>

    <div v-else-if="providersLoading && !providers.length" class="lab-card lab-placeholder">
      <span class="ring" aria-hidden="true"></span>
      <span>{{ t('video.loading') }}</span>
    </div>

    <div v-else class="lab-card">
      <form class="controls" @submit.prevent="generate">
        <div class="field">
          <span class="field-label">{{ t('video.image') }}</span>
          <div
            class="dropzone"
            :class="{ filled: !!imageData, over: dragOver }"
            role="button"
            tabindex="0"
            :aria-label="t('video.imagePick')"
            @click="pickFile"
            @keydown.enter.prevent="pickFile"
            @keydown.space.prevent="pickFile"
            @dragover.prevent="dragOver = true"
            @dragleave.prevent="dragOver = false"
            @drop.prevent="onDrop"
          >
            <input
              ref="fileInput"
              class="sr-only"
              type="file"
              accept="image/png,image/jpeg,image/webp"
              tabindex="-1"
              aria-hidden="true"
              @change="onFileChange"
            />
            <img v-if="imageData" :src="imageData" class="drop-preview" alt="" />
            <div v-else class="drop-empty">
              <span class="drop-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <rect x="3" y="4" width="18" height="16" rx="4" />
                  <circle cx="8.5" cy="9.5" r="1.5" />
                  <path d="m4 16 5-5 4 4 3-2 4 4" />
                </svg>
              </span>
              <span class="drop-title">{{ t('video.dropTitle') }}</span>
              <span class="drop-sub">{{ t('video.dropSub') }}</span>
            </div>
            <span v-if="imageData" class="replace-pill">{{ t('video.replace') }}</span>
          </div>
          <div v-if="imageMeta.name" class="image-meta">
            <span class="image-name">{{ imageMeta.name }}</span>
            <span class="image-dims">{{ imageMeta.width }} × {{ imageMeta.height }}</span>
          </div>
          <p v-if="imageHint" class="image-hint">{{ imageHint }}</p>
          <div v-if="samples.length" class="samples">
            <span class="samples-label">{{ t('video.samples') }}</span>
            <button
              v-for="s in samples"
              :key="s.id"
              type="button"
              class="sample"
              :title="s.name"
              :aria-label="`${t('video.samples')}: ${s.name}`"
              @click="useSample(s)"
            >
              <img :src="s.url" alt="" loading="lazy" />
            </button>
          </div>
        </div>

        <div class="field">
          <label class="field-label" for="motion-prompt">{{ t('video.prompt') }}</label>
          <textarea
            id="motion-prompt"
            v-model="prompt"
            maxlength="1000"
            :placeholder="t('video.promptPh')"
          ></textarea>
          <div class="prompt-foot">
            <span>{{ t('video.promptHint') }}</span>
            <span class="prompt-count">{{ prompt.length }}/1000</span>
          </div>
        </div>

        <div class="field">
          <span class="field-label">{{ t('video.provider') }}</span>
          <div class="provider-row" role="group" :aria-label="t('video.provider')">
            <button
              v-for="p in providers"
              :key="p.id"
              type="button"
              class="provider"
              :class="{ on: providerId === p.id, offline: !p.available }"
              :aria-pressed="providerId === p.id"
              @click="selectProvider(p.id)"
            >
              <span class="provider-main">
                <span class="status-dot" :class="{ ok: p.available }" aria-hidden="true"></span>
                {{ p.label }}
              </span>
              <span class="provider-sub">
                {{ p.kind === 'online' ? t('video.online') : t('video.local') }} ·
                {{ p.available ? t('video.ready') : t('video.offline') }}
              </span>
            </button>
          </div>
          <p v-if="currentProvider && !currentProvider.available" class="provider-hint">
            {{ currentProvider.reason }}
          </p>
        </div>

        <div v-if="currentProvider" class="settings-grid">
          <label class="field compact">
            <span class="field-label">{{ t('video.model') }}</span>
            <select v-model="model">
              <option v-for="m in currentProvider.models" :key="m.id" :value="m.id">{{ m.label }}</option>
            </select>
          </label>
          <div class="triple">
            <label class="field compact">
              <span class="field-label">{{ t('video.duration') }}</span>
              <select v-model.number="duration">
                <option v-for="d in currentProvider.durations" :key="d" :value="d">{{ d }}s</option>
              </select>
            </label>
            <label class="field compact">
              <span class="field-label">{{ t('video.ratio') }}</span>
              <select v-model="ratio">
                <option v-for="r in currentProvider.ratios" :key="r" :value="r">{{ ratioLabel(r) }}</option>
              </select>
            </label>
            <label class="field compact">
              <span class="field-label">{{ t('video.resolution') }}</span>
              <select v-model="resolution">
                <option v-for="r in currentProvider.resolutions" :key="r" :value="r">{{ r }}</option>
              </select>
            </label>
          </div>
        </div>

        <div v-if="jobError" class="lab-error" role="alert">{{ jobError }}</div>

        <button type="submit" class="button-primary submit-btn" :disabled="!canGenerate">
          <span v-if="generating" class="btn-spinner" aria-hidden="true"></span>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true">
            <rect x="3.5" y="4" width="17" height="16" rx="4" />
            <path d="m10 8.5 5.5 3.5-5.5 3.5z" />
          </svg>
          {{ generating ? t('video.generating') : t('video.generate') }}
        </button>
        <p class="privacy-note">{{ t('video.note') }}</p>
      </form>

      <div class="stage">
        <div class="stage-head">
          <span class="stage-title">{{ t('video.result') }}</span>
          <span v-if="activeJob || generating" class="job-status" :class="statusClass">{{ statusText }}</span>
        </div>

        <div class="screen">
          <template v-if="hasVideo">
            <video
              :key="activeJob.id"
              :src="activeJob.video_url"
              :poster="activeJob.input_url || undefined"
              class="result-video"
              controls
              playsinline
              autoplay
              muted
              loop
            ></video>
          </template>
          <template v-else-if="isBusy">
            <img v-if="busyImage" :src="busyImage" alt="" class="busy-bg" />
            <div class="busy-state" aria-live="polite">
              <span class="ring" aria-hidden="true"></span>
              <span class="busy-title">{{ busyText }}</span>
              <span v-if="elapsed > 0" class="busy-elapsed">{{ t('video.busy.elapsed', { s: elapsed }) }}</span>
              <span class="progress-track" aria-hidden="true"><span class="progress-bar"></span></span>
              <span v-if="activeJob" class="busy-meta">
                {{ activeJob.model }} · {{ activeJob.duration }}s · {{ activeJob.resolution }}
              </span>
            </div>
          </template>
          <template v-else-if="activeJob && activeJob.status === 'failed'">
            <div class="fail-state" role="alert">
              <span class="fail-icon" aria-hidden="true">!</span>
              <span class="fail-title">{{ t('video.failedTitle') }}</span>
              <span class="fail-msg">{{ activeJob.error || t('video.errFailed') }}</span>
            </div>
          </template>
          <template v-else>
            <div class="empty-state">
              <span class="empty-icon" aria-hidden="true">
                <svg viewBox="0 0 24 24">
                  <rect x="3.5" y="5" width="17" height="14" rx="4" />
                  <path d="m10 9 5 3-5 3z" />
                </svg>
              </span>
              <span class="empty-title">{{ t('video.emptyTitle') }}</span>
              <span class="empty-sub">{{ t('video.emptySub') }}</span>
            </div>
          </template>
        </div>

        <div v-if="hasVideo" class="stage-foot">
          <div class="result-meta">
            <span class="meta-strong">{{ providerLabel(activeJob.provider) }} · {{ activeJob.model }}</span>
            <span>
              {{ activeJob.duration }}s · {{ activeJob.ratio }} · {{ activeJob.resolution
              }}<template v-if="activeJob.prompt"> · {{ activeJob.prompt }}</template>
            </span>
          </div>
          <a
            class="button-tonal download-btn"
            :href="activeJob.video_url"
            :download="`portal-video-${activeJob.id}.mp4`"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M12 4v11m0 0 4-4m-4 4-4-4M5 19h14" />
            </svg>
            {{ t('video.download') }}
          </a>
        </div>
      </div>
    </div>

    <div v-if="recentJobs.length" class="recent">
      <div class="recent-head">
        <span class="recent-title">{{ t('video.recent') }}</span>
        <span class="recent-count">{{ recentJobs.length }}</span>
      </div>
      <div class="recent-grid">
        <button
          v-for="j in recentJobs"
          :key="j.id"
          type="button"
          class="recent-card"
          :class="{ active: activeJob?.id === j.id }"
          @click="openJob(j)"
        >
          <span class="recent-thumb">
            <video
              v-if="j.status === 'succeeded' && j.video_url"
              :src="j.video_url"
              :poster="j.input_url || undefined"
              muted
              loop
              playsinline
              preload="metadata"
              @mouseenter="playPreview"
              @mouseleave="pausePreview"
            ></video>
            <img v-else-if="j.input_url" :src="j.input_url" alt="" loading="lazy" />
            <span v-if="j.status === 'succeeded'" class="thumb-play" aria-hidden="true">
              <svg viewBox="0 0 24 24"><path d="m8 5 11 7-11 7z" /></svg>
            </span>
            <span v-else class="thumb-status" :class="j.status">{{ statusLabel(j.status) }}</span>
          </span>
          <span class="recent-info">
            <span class="recent-prompt">{{ j.prompt || t('video.noPrompt') }}</span>
            <span class="recent-meta">{{ providerLabel(j.provider) }} · {{ j.duration }}s · {{ j.resolution }}</span>
          </span>
        </button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.motion-lab { margin-bottom: 72px; }
.lab-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 24px;
}
.lab-title {
  margin: 0 0 10px;
  font-family: var(--font-display);
  font-size: clamp(26px, 3.2vw, 38px);
  font-weight: 700;
  letter-spacing: -0.04em;
  line-height: 1.15;
}
.lab-sub { max-width: 68ch; margin: 0; color: var(--text-dim); font-size: 14px; line-height: 1.8; }
.refresh-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  min-height: 42px;
  padding: 8px 15px;
  border: 0;
  border-radius: 13px;
  background: var(--surface-low);
  color: var(--text-dim);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: color var(--duration-short), background-color var(--duration-short);
}
.refresh-btn:hover:not(:disabled) { color: var(--primary); background: var(--primary-soft); }
.refresh-btn svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.refresh-icon.spin { animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.lab-card {
  display: grid;
  grid-template-columns: minmax(0, 0.94fr) minmax(0, 1.06fr);
  border-radius: var(--radius-xl);
  background: var(--surface-low);
  overflow: hidden;
}
.lab-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  min-height: 360px;
  color: var(--text-dim);
  font-size: 14px;
}
.controls {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
  padding: 30px;
  background: var(--surface-low);
}
.stage {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  min-width: 0;
  padding: 30px 26px 26px;
  background: var(--surface);
}
.field { display: flex; flex-direction: column; min-width: 0; margin: 0; }
.field-label {
  display: block;
  margin-bottom: 8px;
  color: var(--text-dim);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.035em;
}
.field.compact .field-label { margin-bottom: 6px; }

textarea,
select {
  width: 100%;
  border: 1px solid var(--line-soft);
  border-radius: 14px;
  background-color: var(--surface-lowest);
  color: var(--text);
  font-size: 13px;
  transition: border-color var(--duration-short), background-color var(--duration-short);
}
textarea { min-height: 108px; padding: 13px 15px; line-height: 1.65; resize: vertical; }
textarea::placeholder { color: var(--text-faint); }
select {
  min-height: 44px;
  padding: 9px 34px 9px 12px;
  appearance: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%238a8d9c' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 11px center;
  background-size: 14px;
  cursor: pointer;
}
select option { background: var(--surface-low); color: var(--text); }
textarea:focus,
select:focus { border-color: var(--primary); }

.dropzone {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 168px;
  padding: 14px;
  border: 1.5px dashed var(--line);
  border-radius: 20px;
  background: var(--surface-lowest);
  cursor: pointer;
  overflow: hidden;
  transition: border-color var(--duration-short), background-color var(--duration-short);
}
.dropzone:hover,
.dropzone.over { border-color: var(--primary); background: var(--primary-soft); }
.dropzone.filled {
  padding: 0;
  border-style: solid;
  border-color: var(--line-soft);
  background: #0b0d12;
}
.drop-preview { display: block; width: 100%; height: 190px; object-fit: contain; }
.drop-empty { display: flex; flex-direction: column; align-items: center; gap: 7px; text-align: center; }
.drop-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: var(--primary-soft);
  color: var(--primary);
}
.drop-icon svg {
  width: 22px;
  height: 22px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.drop-title { color: var(--text); font-size: 14px; font-weight: 600; }
.drop-sub { max-width: 34ch; color: var(--text-faint); font-size: 11px; line-height: 1.6; }
.replace-pill {
  position: absolute;
  right: 10px;
  bottom: 10px;
  padding: 6px 11px;
  border-radius: 999px;
  background: rgba(17, 19, 24, 0.78);
  color: #e2e2e9;
  font-size: 11px;
  font-weight: 600;
  -webkit-backdrop-filter: blur(8px);
  backdrop-filter: blur(8px);
}
.image-meta {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 8px;
  color: var(--text-faint);
  font-size: 11px;
}
.image-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.image-dims { flex-shrink: 0; font-family: var(--font-mono); }
.image-hint { margin: 6px 0 0; color: var(--tertiary); font-size: 11px; line-height: 1.5; }
.samples { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
.samples-label { margin-right: 2px; color: var(--text-faint); font-size: 11px; }
.sample {
  width: 48px;
  height: 48px;
  padding: 0;
  border: 2px solid transparent;
  border-radius: 13px;
  overflow: hidden;
  background: var(--surface-high);
  cursor: pointer;
  transition: border-color var(--duration-short), transform var(--duration-short);
}
.sample:hover { border-color: var(--primary); transform: translateY(-1px); }
.sample img { display: block; width: 100%; height: 100%; object-fit: cover; }

.prompt-foot {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 7px;
  color: var(--text-faint);
  font-size: 11px;
  line-height: 1.5;
}
.prompt-count { flex-shrink: 0; font-family: var(--font-mono); }

.provider-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.provider {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  min-width: 0;
  padding: 11px 13px;
  border: 1.5px solid transparent;
  border-radius: 16px;
  background: var(--surface-lowest);
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition: border-color var(--duration-short), background-color var(--duration-short);
}
.provider:hover { background: var(--surface-high); }
.provider.on { border-color: var(--primary); background: var(--primary-soft); }
.provider.offline:not(.on) { color: var(--text-dim); }
.provider-main {
  display: inline-flex;
  align-items: flex-start;
  gap: 7px;
  max-width: 100%;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.status-dot {
  flex-shrink: 0;
  width: 7px;
  height: 7px;
  margin-top: 5px;
  border-radius: 50%;
  background: var(--text-faint);
}
.status-dot.ok { background: #34c98e; box-shadow: 0 0 0 3px rgba(52, 201, 142, 0.16); }
.provider-sub { color: var(--text-faint); font-size: 10.5px; }
.provider-hint {
  margin: 8px 0 0;
  padding: 9px 12px;
  border-radius: 12px;
  background: var(--surface-high);
  color: var(--text-dim);
  font-size: 11.5px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.settings-grid { display: flex; flex-direction: column; gap: 12px; }
.triple { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }

.lab-error {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 14px;
  background: var(--error-container);
  color: var(--on-error-container);
  font-size: 12.5px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}
.lab-load-error {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}
.lab-load-error .button-tonal { flex-shrink: 0; min-height: 38px; padding: 7px 14px; font-size: 12px; }

.submit-btn { width: 100%; min-height: 50px; margin-top: 2px; }
.submit-btn svg {
  width: 19px;
  height: 19px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.btn-spinner {
  width: 17px;
  height: 17px;
  border: 2px solid color-mix(in srgb, currentColor 28%, transparent);
  border-top-color: currentColor;
  border-radius: 50%;
  animation: spin 0.85s linear infinite;
}
.ring {
  width: 28px;
  height: 28px;
  border: 2.5px solid var(--line-soft);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 0.9s linear infinite;
}
.privacy-note { margin: 0; color: var(--text-faint); font-size: 11px; line-height: 1.65; }

.stage-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 13px;
}
.stage-title { color: var(--text-dim); font-size: 12px; font-weight: 600; letter-spacing: 0.035em; }
.job-status {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}
.job-status.queued,
.job-status.running { background: var(--primary-soft); color: var(--primary); }
.job-status.succeeded { background: var(--secondary-container); color: var(--on-secondary-container); }
.job-status.failed { background: var(--error-container); color: var(--on-error-container); }
.screen {
  position: relative;
  display: grid;
  place-items: center;
  width: 100%;
  aspect-ratio: 16 / 10;
  min-height: 280px;
  border-radius: 22px;
  background: #0b0d12;
  overflow: hidden;
  isolation: isolate;
}
.result-video { display: block; width: 100%; height: 100%; object-fit: contain; background: #08090c; }
.empty-state,
.fail-state,
.busy-state {
  position: absolute;
  inset: 0;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 28px;
  text-align: center;
}
.empty-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 54px;
  height: 54px;
  margin-bottom: 4px;
  border-radius: 18px;
  background: rgba(122, 148, 255, 0.14);
  color: #9db2ff;
}
.empty-icon svg {
  width: 26px;
  height: 26px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.empty-title {
  color: #e2e2e9;
  font-family: var(--font-display);
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.empty-sub { max-width: 40ch; color: #a8aab5; font-size: 12px; line-height: 1.7; }
.busy-bg {
  position: absolute;
  inset: 0;
  z-index: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  opacity: 0.34;
  filter: blur(8px) saturate(1.15);
  transform: scale(1.06);
}
.busy-state { background: linear-gradient(180deg, rgba(11, 13, 18, 0.32), rgba(11, 13, 18, 0.84)); }
.busy-state .ring {
  width: 34px;
  height: 34px;
  border-width: 3px;
  border-color: rgba(255, 255, 255, 0.18);
  border-top-color: #7a94ff;
}
.busy-title {
  color: #f0f0f6;
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.015em;
}
.busy-elapsed { color: #b9c6f5; font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.04em; }
.progress-track {
  width: min(220px, 70%);
  height: 4px;
  margin-top: 4px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  overflow: hidden;
}
.progress-bar {
  display: block;
  width: 42%;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #4fd8ec, #7a94ff);
  animation: sweep 1.5s ease-in-out infinite;
}
@keyframes sweep {
  0% { transform: translateX(-130%); }
  100% { transform: translateX(340%); }
}
.busy-meta {
  margin-top: 2px;
  color: #9aa0b4;
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.03em;
}
.fail-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: rgba(255, 180, 171, 0.14);
  color: #ffb4ab;
  font-size: 20px;
  font-weight: 700;
}
.fail-title { color: #ffd8e7; font-size: 15px; font-weight: 600; }
.fail-msg {
  max-width: 44ch;
  color: #d3b6c5;
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}
.stage-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 14px;
}
.result-meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  color: var(--text-faint);
  font-size: 11px;
  line-height: 1.5;
}
.result-meta .meta-strong {
  overflow: hidden;
  color: var(--text-dim);
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.result-meta > span:last-child {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}
.download-btn {
  flex-shrink: 0;
  min-height: 40px;
  padding: 8px 14px;
  border-radius: 12px;
  font-size: 12px;
}
.download-btn svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.recent { margin-top: 26px; }
.recent-head { display: flex; align-items: center; gap: 9px; margin-bottom: 12px; }
.recent-title { color: var(--text-dim); font-size: 12px; font-weight: 600; letter-spacing: 0.035em; }
.recent-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 22px;
  height: 22px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--surface-high);
  color: var(--text-faint);
  font-family: var(--font-mono);
  font-size: 10px;
}
.recent-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.recent-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 0;
  border: 0;
  border-radius: 20px;
  background: var(--surface-low);
  color: var(--text);
  text-align: left;
  overflow: hidden;
  cursor: pointer;
  transition: transform var(--duration-short), background-color var(--duration-short), box-shadow var(--duration-short);
}
.recent-card:hover { transform: translateY(-2px); background: var(--surface-high); box-shadow: var(--shadow-hover); }
.recent-card.active { box-shadow: 0 0 0 2px var(--primary); }
.recent-thumb {
  position: relative;
  display: block;
  aspect-ratio: 16 / 10;
  background: #0b0d12;
  overflow: hidden;
}
.recent-thumb img,
.recent-thumb video { display: block; width: 100%; height: 100%; object-fit: cover; }
.thumb-play {
  position: absolute;
  right: 10px;
  bottom: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: rgba(17, 19, 24, 0.72);
  color: #fff;
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
}
.thumb-play svg { width: 14px; height: 14px; margin-left: 1px; fill: currentColor; }
.thumb-status {
  position: absolute;
  left: 10px;
  top: 10px;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(17, 19, 24, 0.74);
  color: #e2e2e9;
  font-size: 10px;
  font-weight: 600;
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
}
.thumb-status.failed { color: #ffb4ab; }
.recent-info { display: flex; flex-direction: column; gap: 3px; min-width: 0; padding: 11px 13px 13px; }
.recent-prompt {
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.recent-meta {
  overflow: hidden;
  color: var(--text-faint);
  font-size: 10.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

@media (max-width: 980px) {
  .lab-card { grid-template-columns: 1fr; }
  .stage { border-top: 2px solid var(--bg); }
  .screen { aspect-ratio: 16 / 9; }
  .recent-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 768px) {
  .motion-lab { margin-bottom: 54px; }
  .lab-head { flex-direction: column; align-items: flex-start; gap: 14px; margin-bottom: 18px; }
  .refresh-btn { align-self: flex-start; }
  .controls { padding: 20px; gap: 16px; }
  .stage { padding: 20px 18px 18px; }
  .screen { min-height: 240px; border-radius: 18px; }
  .recent-grid { grid-template-columns: 1fr; }
  .recent-card { flex-direction: row; }
  .recent-thumb { flex-shrink: 0; width: 42%; aspect-ratio: 4 / 3; }
  .recent-info { justify-content: center; padding: 12px 14px; }
}
@media (max-width: 480px) {
  .controls { padding: 16px; }
  .stage { padding: 16px 14px 14px; }
  .triple { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .triple > .field:last-child { grid-column: 1 / -1; }
  .provider-row { gap: 8px; }
  .provider { padding: 10px 11px; }
  .drop-preview { height: 160px; }
  .stage-foot { flex-direction: column; align-items: stretch; }
  .download-btn { width: 100%; }
  .recent-card { flex-direction: column; }
  .recent-thumb { width: 100%; aspect-ratio: 16 / 10; }
}
</style>
