<script setup>
/**
 * DotArtCloudPanel — 云端高清生成: 上传图片 → 后端真跑 DotArtKit (8 流派) → 展示/下载。
 * 后端 /api/dotart/status 不可用时整个面板降级为离线说明 (不报错, 对齐站点哲学)。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import api from '../../api'
import { i18n, t } from '../../i18n.js'

const MAX_EDGE = 1600

const state = reactive({
  checking: true,
  available: false,
  reason: '',
  modes: [],
})
const image = ref(null)          // { dataUrl, name }
const dragging = ref(false)
const mode = ref('kusama_basic')
const palette = ref('black_red')
const density = ref(0.6)
const seed = ref(42)
const busy = ref(false)
const error = ref('')
const result = ref(null)         // 最近一次成功任务
const jobs = ref([])

const MODE_LABELS = {
  zh: {
    seurat: '点彩派 (Seurat)', benday: 'Ben-Day 网点', warp: '欧普鼓胀 (Vasarely)',
    stipple: 'Secord 点绘', vogel: '黄金叶序 (Vogel)',
    kusama_basic: '草间弥生 (基础)', kusama_depth: '草间弥生 (深度感知)',
  },
  en: {
    seurat: 'Seurat divisionism', benday: 'Ben-Day halftone', warp: 'Vasarely op bulge',
    stipple: 'Secord stipple', vogel: 'Vogel phyllotaxis',
    kusama_basic: 'Kusama (basic)', kusama_depth: 'Kusama (depth-aware)',
  },
}
const PALETTE_LABELS = {
  zh: {
    black_red: '黑底红点', yellow_black: '铬黄黑点', white_red: '白底猩红',
    red_white: '红底白点', magenta_black: '黑底品红', yellow_red: '黄底红点',
    magenta_cyan: '青底品红', red_yellow: '黄底红点 (别名)',
  },
  en: {
    black_red: 'Black / red', yellow_black: 'Chrome yellow / black',
    white_red: 'White / scarlet', red_white: 'Red / white',
    magenta_black: 'Black / magenta', yellow_red: 'Yellow / red',
    magenta_cyan: 'Cyan / magenta', red_yellow: 'Yellow / red (alias)',
  },
}
const needsPalette = computed(() => mode.value.startsWith('kusama'))
const PALETTE_IDS = ['black_red', 'yellow_black', 'white_red', 'red_white',
  'magenta_black', 'yellow_red', 'magenta_cyan', 'red_yellow']

const availableModes = computed(() => state.modes.filter((m) => m.available))
const unavailableDepth = computed(() => state.modes.find((m) => !m.available))

function modeLabel(id) { return MODE_LABELS[i18n.lang][id] || id }
function paletteLabel(id) { return PALETTE_LABELS[i18n.lang][id] || id }

/** 密度滑杆 (0..1) → 各流派的白名单参数。 */
function densityParams() {
  const d = density.value
  switch (mode.value) {
    case 'seurat': return { dot_spacing: Math.round(18 - 14 * d) }
    case 'benday': return { spacing: Math.round(28 - 22 * d) }
    case 'warp': return { spacing: Math.round(28 - 20 * d) }
    case 'stipple': return { n_dots: Math.round(500 + 15000 * d) }
    case 'vogel': return { n_dots: Math.round(200 + 6300 * d) }
    case 'kusama_basic': return { n_points: Math.round(1000 + 34000 * d) }
    case 'kusama_depth': return { n_points: Math.round(2000 + 22000 * d) }
    default: return {}
  }
}

async function refreshStatus() {
  state.checking = true
  try {
    const res = await api.get('/dotart/status')
    state.available = res.data.available
    state.reason = res.data.reason
    state.modes = res.data.modes
    if (availableModes.value.length && !availableModes.value.some((m) => m.id === mode.value)) {
      mode.value = availableModes.value[0].id
    }
  } catch {
    state.available = false
    state.reason = t('demo.dotart.errStatus')
  } finally {
    state.checking = false
  }
}

async function refreshJobs() {
  try {
    const res = await api.get('/dotart/jobs', { params: { limit: 8 } })
    jobs.value = res.data.filter((j) => j.status === 'succeeded')
  } catch { /* 历史加载失败不打断主流程 */ }
}

function pickFile(file) {
  if (!file || !file.type.startsWith('image/')) {
    error.value = t('demo.dotart.errImageType')
    return
  }
  const reader = new FileReader()
  reader.onload = () => {
    const img = new Image()
    img.onload = () => {
      // 缩放到 MAX_EDGE 内 → JPEG data URL (控制请求体大小)
      const scale = Math.min(1, MAX_EDGE / Math.max(img.width, img.height))
      const c = document.createElement('canvas')
      c.width = Math.max(1, Math.round(img.width * scale))
      c.height = Math.max(1, Math.round(img.height * scale))
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height)
      image.value = { dataUrl: c.toDataURL('image/jpeg', 0.92), name: file.name }
      error.value = ''
    }
    img.onerror = () => { error.value = t('demo.dotart.errImageRead') }
    img.src = reader.result
  }
  reader.readAsDataURL(file)
}

function onDrop(e) {
  dragging.value = false
  pickFile(e.dataTransfer?.files?.[0])
}

function randomizeSeed() {
  seed.value = Math.floor(Math.random() * 2 ** 31)
}

async function generate() {
  if (!image.value) { error.value = t('demo.dotart.errImage'); return }
  busy.value = true
  error.value = ''
  const options = { ...densityParams(), seed: seed.value }
  if (needsPalette.value) options.palette = palette.value
  try {
    // 纯 numpy 流派秒级, kusama_depth 分钟级 → 超时放宽到 10 分钟
    const res = await api.post('/dotart/generate', {
      image: image.value.dataUrl, mode: mode.value, options,
    }, { timeout: 600000 })
    result.value = res.data
    refreshJobs()
  } catch (e) {
    error.value = e.response?.data?.detail || t('demo.dotart.errGenerate')
  } finally {
    busy.value = false
  }
}

onMounted(() => { refreshStatus(); refreshJobs() })
</script>

<template>
  <div class="cloud-panel">
    <!-- 能力探测 -->
    <div v-if="state.checking" class="cloud-note">{{ t('demo.dotart.cloudChecking') }}</div>
    <div v-else-if="!state.available" class="cloud-note offline">
      <strong>{{ t('demo.dotart.cloudOffline') }}</strong>
      <p>{{ state.reason }}</p>
    </div>

    <template v-else>
      <div class="cloud-grid">
        <!-- 左列: 输入与参数 -->
        <div class="cloud-col">
          <div
            class="drop" :class="{ over: dragging, has: !!image }"
            @click="$refs.file.click()" @dragover.prevent="dragging = true"
            @dragleave="dragging = false" @drop.prevent="onDrop"
          >
            <template v-if="image">
              <img :src="image.dataUrl" alt="" />
              <span class="drop-hint">{{ t('demo.dotart.replace') }}</span>
            </template>
            <template v-else>
              <strong>{{ t('demo.dotart.dropTitle') }}</strong>
              <span class="drop-hint">{{ t('demo.dotart.dropSub') }}</span>
            </template>
          </div>
          <input ref="file" type="file" accept="image/*" hidden @change="pickFile($event.target.files[0])" />

          <label class="field">
            <span>{{ t('demo.dotart.mode') }}</span>
            <select v-model="mode">
              <option v-for="m in availableModes" :key="m.id" :value="m.id">{{ modeLabel(m.id) }}</option>
            </select>
          </label>
          <p v-if="unavailableDepth" class="depth-note">
            {{ t('demo.dotart.depthOffline') }} — {{ unavailableDepth.reason }}
          </p>

          <label v-if="needsPalette" class="field">
            <span>{{ t('demo.dotart.palette') }}</span>
            <select v-model="palette">
              <option v-for="p in PALETTE_IDS" :key="p" :value="p">{{ paletteLabel(p) }}</option>
            </select>
          </label>

          <label class="field">
            <span>{{ t('demo.dotart.density') }}</span>
            <input v-model.number="density" type="range" min="0" max="1" step="0.05" />
          </label>

          <label class="field">
            <span>{{ t('demo.dotart.seed') }}</span>
            <span class="seed-row">
              <input v-model.number="seed" type="number" min="0" />
              <button type="button" class="mini" @click="randomizeSeed">🎲</button>
            </span>
          </label>

          <button type="button" class="go" :disabled="busy" @click="generate">
            {{ busy ? t('demo.dotart.generating') : t('demo.dotart.generate') }}
          </button>
          <p v-if="error" class="err">{{ error }}</p>
        </div>

        <!-- 右列: 结果 + 历史 -->
        <div class="cloud-col">
          <div class="result">
            <img v-if="result" :src="result.image_url" :alt="result.mode" />
            <div v-else class="result-empty">
              <strong>{{ t('demo.dotart.emptyTitle') }}</strong>
              <span>{{ t('demo.dotart.emptySub') }}</span>
            </div>
          </div>
          <div v-if="result" class="result-meta">
            <span>{{ modeLabel(result.mode) }}</span>
            <span v-if="result.elapsed_ms != null">{{ (result.elapsed_ms / 1000).toFixed(1) }}s</span>
            <a :href="result.image_url" :download="`dotart-${result.mode}-${result.id.slice(0, 8)}.png`">{{ t('demo.dotart.download') }}</a>
          </div>

          <div v-if="jobs.length" class="recent">
            <span class="recent-title">{{ t('demo.dotart.recent') }}</span>
            <div class="recent-row">
              <button v-for="j in jobs" :key="j.id" type="button" class="thumb" @click="result = j">
                <img :src="j.image_url" :alt="j.mode" loading="lazy" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cloud-panel { position: absolute; inset: 0; overflow: auto; padding: 60px 16px 16px; background: var(--surface-low); }
.cloud-note { padding: 28px; border-radius: var(--radius-md); background: var(--surface); color: var(--text-dim); font-size: 13px; line-height: 1.8; }
.cloud-note.offline strong { color: var(--text); }
.cloud-grid { display: grid; grid-template-columns: minmax(240px, 340px) 1fr; gap: 18px; }
.cloud-col { display: flex; flex-direction: column; gap: 12px; min-width: 0; }

.drop { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; min-height: 130px; padding: 16px; border: 1.5px dashed var(--outline); border-radius: var(--radius-md); color: var(--text-dim); font-size: 13px; cursor: pointer; text-align: center; transition: border-color 0.15s; }
.drop:hover, .drop.over { border-color: var(--primary); }
.drop.has { padding: 0; }
.drop img { width: 100%; max-height: 180px; object-fit: contain; border-radius: calc(var(--radius-md) - 2px); }
.drop-hint { font-size: 11px; opacity: 0.75; }
.drop.has .drop-hint { position: absolute; }

.field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: var(--text-dim); }
.field select, .field input[type='number'] { min-height: 40px; padding: 8px 10px; border: 1px solid var(--outline); border-radius: 10px; background: var(--surface); color: var(--text); font-size: 13px; }
.field input[type='range'] { accent-color: var(--primary); }
.seed-row { display: flex; gap: 8px; }
.seed-row input { flex: 1; }
.mini { flex: 0 0 auto; min-width: 40px; border: 1px solid var(--outline); border-radius: 10px; background: var(--surface); cursor: pointer; }

.go { min-height: 46px; border: 0; border-radius: 12px; background: var(--primary); color: var(--on-primary); font-size: 14px; font-weight: 600; cursor: pointer; }
.go:disabled { opacity: 0.6; cursor: wait; }
.err { margin: 0; color: #e5484d; font-size: 12px; line-height: 1.6; }
.depth-note { margin: 0; color: var(--text-faint); font-size: 11px; line-height: 1.6; }

.result { display: flex; align-items: center; justify-content: center; min-height: 220px; border: 1px solid var(--outline); border-radius: var(--radius-md); background: var(--surface); overflow: hidden; }
.result img { max-width: 100%; max-height: min(46svh, 420px); object-fit: contain; }
.result-empty { display: flex; flex-direction: column; gap: 8px; padding: 24px; color: var(--text-faint); font-size: 13px; text-align: center; }
.result-meta { display: flex; align-items: center; gap: 14px; font-size: 12px; color: var(--text-dim); }
.result-meta a { color: var(--primary); font-weight: 600; text-decoration: none; }

.recent { display: flex; flex-direction: column; gap: 8px; }
.recent-title { font-size: 12px; color: var(--text-faint); }
.recent-row { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; }
.thumb { flex: 0 0 auto; padding: 0; border: 1px solid var(--outline); border-radius: 10px; background: var(--surface); cursor: pointer; overflow: hidden; }
.thumb img { display: block; width: 72px; height: 54px; object-fit: cover; }
.thumb:hover { border-color: var(--primary); }

@media (max-width: 768px) {
  .cloud-grid { grid-template-columns: 1fr; }
}
</style>
