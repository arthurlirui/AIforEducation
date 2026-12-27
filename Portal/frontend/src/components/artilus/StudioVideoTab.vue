<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { SocialVideoMaker } from '../../demos/SocialVideoMaker.js'
import { VIDEO_TEMPLATES, buildCaption, buildStoryboard, downloadBlob, local } from '../../artilus/studio.js'

const props = defineProps({
  source: { type: Object, required: true },
  text: { type: Object, required: true },
  locale: { type: String, default: 'zh' },
})
const emit = defineEmits(['publish'])

const canvas = ref(null)
const maker = shallowRef(null)
const template = ref('kenburns')
const duration = ref(6)
const titleInput = ref('')
const subtitleInput = ref('')
const ready = ref(false)
const error = ref('')
const message = ref('')
const playing = ref(false)
const recording = ref(false)
const busy = ref(false)
const resultUrl = ref('')
const lastBlob = ref(null)
const liveScript = ref(null)
const liveMessage = ref('')
const liveBusy = ref(false)
let generation = 0

const supportsRecorder = computed(() => typeof window !== 'undefined' && typeof window.MediaRecorder !== 'undefined' && typeof HTMLCanvasElement !== 'undefined' && typeof HTMLCanvasElement.prototype.captureStream === 'function')
const templateLabel = id => {
  const item = VIDEO_TEMPLATES.find(t => t.id === id)
  return item ? (props.locale === 'zh' ? item.label_zh : item.label_en) : id
}
const storyboard = computed(() => {
  if (liveScript.value?.camera_moves?.length) {
    const moves = liveScript.value.camera_moves.slice(0, 3)
    const third = duration.value / 3
    return moves.map((move, index) => ({
      title: `${String(index + 1).padStart(2, '0')} · ${move}`,
      text: liveScript.value.narration || liveScript.value.title || '',
      start: index * third,
      end: (index + 1) * third,
      template: props.text.studioAgencyLive,
    }))
  }
  return buildStoryboard(props.source, template.value, duration.value, props.locale)
})
const sourceTitle = computed(() => local(props.source, 'title', props.locale))
const sourceArtist = computed(() => local(props.source, 'artist', props.locale))

function syncMaker() {
  maker.value?.update({
    template: template.value,
    duration: duration.value,
    title: titleInput.value || sourceTitle.value,
    subtitle: subtitleInput.value || sourceArtist.value,
    artist: sourceArtist.value,
    palette: props.source.palette,
    locale: props.locale,
  })
}
async function initMaker() {
  const token = ++generation
  ready.value = false
  error.value = ''
  playing.value = false
  maker.value?.pause()
  if (!canvas.value || !props.source?.image) return
  try {
    const instance = new SocialVideoMaker(canvas.value, {
      image: props.source.image,
      template: template.value,
      duration: duration.value,
      title: titleInput.value || sourceTitle.value,
      subtitle: subtitleInput.value || sourceArtist.value,
      artist: sourceArtist.value,
      palette: props.source.palette,
      locale: props.locale,
    })
    maker.value = instance
    await instance.prepare()
    if (token !== generation) return
    ready.value = true
    syncMaker()
  } catch (err) { error.value = err.message }
}
function togglePlay() {
  if (!ready.value || recording.value) return
  syncMaker()
  if (playing.value) { maker.value?.pause(); playing.value = false }
  else { maker.value?.play(); playing.value = true }
}
function restart() {
  if (!ready.value || recording.value) return
  syncMaker()
  maker.value?.stop()
  maker.value?.play()
  playing.value = true
}
async function recordVideo() {
  if (!ready.value || !maker.value) throw new Error(props.text.studioPreparing)
  if (!supportsRecorder.value) throw new Error(props.text.studioVideoFallback)
  syncMaker()
  maker.value.pause()
  playing.value = false
  recording.value = true
  message.value = ''
  error.value = ''
  try {
    const blob = await maker.value.record()
    lastBlob.value = blob
    if (resultUrl.value) URL.revokeObjectURL(resultUrl.value)
    resultUrl.value = URL.createObjectURL(blob)
    message.value = `${props.text.studioVideoRecorded} · ${(blob.size / 1024 / 1024).toFixed(1)} MB · ${duration.value}s`
    return blob
  } finally {
    recording.value = false
    playing.value = false
  }
}
async function record() {
  if (recording.value || busy.value) return
  busy.value = true
  try { await recordVideo() } catch (err) { error.value = err.message } finally { busy.value = false }
}
async function exportCover() {
  if (!ready.value || !maker.value) return
  error.value = ''
  try {
    const blob = await maker.value.exportCover()
    if (blob) downloadBlob(blob, `artilus-${props.source.id || 'custom'}-short-cover.png`)
  } catch (err) { error.value = err.message }
}
async function publish() {
  if (busy.value || recording.value) return
  busy.value = true
  error.value = ''
  try {
    syncMaker()
    const blob = lastBlob.value || await recordVideo()
    const caption = buildCaption(props.source, { kind: 'short_video', style: template.value, locale: props.locale })
    emit('publish', {
      kind: 'short_video',
      title: `${sourceTitle.value} · 9:16 ${props.text.studioTabVideo}`,
      style: template.value,
      caption: caption.caption,
      hashtags: caption.hashtags,
      platform: 'douyin',
      blob,
      mime: 'video/webm',
      filename: `artilus-${props.source.id || 'custom'}-short.webm`,
      agency: liveScript.value ? 'live-multimodal' : 'algorithmic-local',
      meta: { template: template.value, duration: duration.value, storyboard: storyboard.value.map(s => ({ title: s.title, start: s.start, end: s.end })) },
    })
  } catch (err) { error.value = err.message } finally { busy.value = false }
}
async function requestLiveScript() {
  if (liveBusy.value) return
  liveBusy.value = true
  liveMessage.value = ''
  try {
    const caps = await fetch('/api/artilus/capabilities').then(res => res.json())
    if (!caps.live_generation) {
      liveScript.value = null
      liveMessage.value = props.text.studioLiveUnavailable
      return
    }
    const custom = props.source.id === 'custom'
    const payload = {
      painting: custom ? 'custom' : props.source.id,
      image: custom && props.source.image.startsWith('data:') ? props.source.image : null,
      intent: props.locale === 'zh' ? '设计一个 9:16 竖屏艺术短片：镜头顺序、旁白与色彩提示。' : 'Design a 9:16 vertical art short: camera moves, narration and palette hints.',
      generate_glb: false,
    }
    const res = await fetch('/api/artilus/scene-plans', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || 'live planning failed')
    const spec = data.spec || {}
    liveScript.value = { narration: spec.narration || spec.summary || '', camera_moves: spec.camera_moves || [], title: spec.title || '' }
    if (liveScript.value.narration) subtitleInput.value = liveScript.value.narration.slice(0, 220)
    liveMessage.value = props.text.studioLiveApplied
    syncMaker()
  } catch (err) { liveMessage.value = err.message } finally { liveBusy.value = false }
}

watch([template, duration, titleInput, subtitleInput], () => { if (ready.value) syncMaker() })
watch(() => props.source.image, async () => {
  if (resultUrl.value) { URL.revokeObjectURL(resultUrl.value); resultUrl.value = '' }
  lastBlob.value = null
  liveScript.value = null
  liveMessage.value = ''
  titleInput.value = sourceTitle.value
  subtitleInput.value = sourceArtist.value
  await nextTick()
  await initMaker()
})
watch(() => props.locale, () => { if (ready.value) syncMaker() })

onMounted(async () => {
  titleInput.value = sourceTitle.value
  subtitleInput.value = sourceArtist.value
  await nextTick()
  await initMaker()
})
onBeforeUnmount(() => {
  generation++
  maker.value?.pause()
  if (resultUrl.value) URL.revokeObjectURL(resultUrl.value)
})
</script>

<template>
  <div class="video-layout">
    <div class="video-stage-wrap">
      <div class="phone-frame">
        <canvas ref="canvas" class="video-canvas" aria-label="9:16 short video preview" />
        <div class="phone-tag"><span :class="{ live: playing || recording }"></span>{{ recording ? text.studioRecording : (playing ? text.studioPlay : '9:16 · 1080×1920') }}</div>
        <div v-if="!ready" class="canvas-loading">{{ text.studioPreparing }}</div>
      </div>
      <div class="stage-caption">
        <span>{{ text.studioVideoHint }}</span>
        <span class="mono">{{ text.studioAgencyLocal }} · Canvas + MediaRecorder</span>
      </div>
      <div v-if="resultUrl" class="result-card">
        <div>
          <span class="result-label">{{ text.studioVideoRecorded }}</span>
          <h3>{{ sourceTitle }} · 9:16</h3>
          <p>{{ templateLabel(template) }} · {{ duration }}s · WebM</p>
        </div>
        <video :src="resultUrl" class="result-video" controls muted playsinline />
        <div class="result-actions">
          <button type="button" class="button-tonal" @click="downloadBlob(lastBlob, `artilus-${source.id || 'custom'}-short.webm`)">{{ text.studioDownloadAsset }} ↓</button>
          <button type="button" class="button-tonal" @click="publish">{{ text.studioSaveDraft }} ↗</button>
        </div>
      </div>
    </div>

    <aside class="video-controls">
      <section class="control-card">
        <span class="control-label">{{ text.studioTemplate }}</span>
        <div class="chip-row">
          <button v-for="item in VIDEO_TEMPLATES" :key="item.id" type="button" :class="{ active: template === item.id }" @click="template = item.id">{{ locale === 'zh' ? item.label_zh : item.label_en }}</button>
        </div>
        <span class="control-label">{{ text.studioDuration }}</span>
        <div class="chip-row">
          <button v-for="seconds in [6, 9, 12]" :key="seconds" type="button" :class="{ active: duration === seconds }" @click="duration = seconds">{{ seconds }} s</button>
        </div>
        <label class="field">{{ text.studioTitleText }}<input v-model="titleInput" maxlength="46" :placeholder="sourceTitle" /></label>
        <label class="field">{{ text.studioSubtitleText }}<textarea v-model="subtitleInput" rows="2" maxlength="180" :placeholder="sourceArtist" /></label>
      </section>

      <section class="control-card action-card">
        <div class="transport">
          <button type="button" class="transport-btn" :disabled="!ready || recording" :aria-label="playing ? text.studioPause : text.studioPlay" @click="togglePlay">{{ playing ? 'Ⅱ' : '▶' }}</button>
          <button type="button" class="transport-link" :disabled="!ready || recording" @click="restart">{{ text.studioRestart }}</button>
          <span class="transport-time">{{ duration }} s · {{ templateLabel(template) }}</span>
        </div>
        <button type="button" class="button-primary full" :disabled="busy || recording || !ready || !supportsRecorder" @click="record">{{ recording ? text.studioRecording : text.studioRecord }} ●</button>
        <div class="action-row">
          <button type="button" class="button-tonal" :disabled="!ready || recording" @click="exportCover">{{ text.studioCover }} ↓</button>
          <button type="button" class="button-tonal" :disabled="busy || recording || !ready" @click="publish">{{ text.studioSaveDraft }} ↗</button>
        </div>
        <p v-if="!supportsRecorder" class="control-note error" role="alert">{{ text.studioVideoFallback }}</p>
        <p v-if="message" class="control-note success" role="status">{{ message }}</p>
        <p v-if="error" class="control-note error" role="alert">{{ error }}</p>
      </section>

      <section class="control-card storyboard-card">
        <div class="storyboard-head">
          <span class="control-label">{{ locale === 'zh' ? '分镜脚本' : 'Storyboard' }}</span>
          <button type="button" class="ai-btn" :disabled="liveBusy" @click="requestLiveScript">{{ liveBusy ? text.checking : text.studioLiveScript }} ✦</button>
        </div>
        <p v-if="liveMessage" class="control-note" :class="{ success: liveScript }" role="status">{{ liveMessage }}</p>
        <ol class="storyboard-list">
          <li v-for="shot in storyboard" :key="shot.title">
            <span>{{ shot.start.toFixed(1) }}–{{ shot.end.toFixed(1) }}s</span>
            <div><strong>{{ shot.title }}</strong><p>{{ shot.text }}</p></div>
          </li>
        </ol>
      </section>
    </aside>
  </div>
</template>

<style scoped>
.video-layout { display: grid; grid-template-columns: minmax(0, 1fr) 330px; gap: 22px; align-items: start; }
.video-stage-wrap { min-width: 0; }
.phone-frame { position: relative; width: min(310px, 100%); aspect-ratio: 9 / 16; margin: 0 auto; overflow: hidden; border: 5px solid #132f36; border-radius: 26px; background: #0b2028; box-shadow: 0 20px 55px rgba(0,0,0,.3); }
.video-canvas { display: block; width: 100%; height: 100%; }
.phone-tag { position: absolute; left: 12px; top: 12px; display: inline-flex; align-items: center; gap: 6px; padding: 5px 9px; border-radius: 999px; background: rgba(6,21,28,.62); color: #eef4ec; font-family: var(--font-mono); font-size: 8px; pointer-events: none; }
.phone-tag span { width: 5px; height: 5px; border-radius: 50%; background: #ffcf7a; }
.phone-tag span.live { background: #40c0b3; }
.canvas-loading { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; background: rgba(11,32,40,.75); color: #c7d8d2; font-size: 11px; }
.stage-caption { display: flex; justify-content: space-between; gap: 18px; max-width: 620px; margin: 12px auto 0; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.mono { font-family: var(--font-mono); white-space: nowrap; }
.result-card { max-width: 560px; margin: 18px auto 0; padding: 14px; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); }
.result-label { color: var(--primary); font-size: 9px; letter-spacing: .07em; }
.result-card h3 { margin: 4px 0 2px; font-size: 14px; }
.result-card p { margin: 0; color: var(--text-faint); font-size: 10px; }
.result-video { display: block; width: 100%; max-height: 300px; margin: 10px 0; border-radius: 8px; background: #0b2028; }
.result-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.result-actions button { min-height: 34px; padding: 6px 11px; border-radius: 8px; font-size: 10px; }
.video-controls { display: flex; flex-direction: column; gap: 12px; }
.control-card { padding: 15px; border: 1px solid var(--line-soft); border-radius: 13px; background: var(--surface-low); }
.control-label { display: block; margin: 12px 0 7px; color: var(--text-faint); font-size: 10px; letter-spacing: .06em; }
.control-label:first-child { margin-top: 0; }
.chip-row { display: flex; flex-wrap: wrap; gap: 6px; }
.chip-row button { padding: 6px 10px; border: 1px solid var(--line-soft); border-radius: 7px; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.chip-row button.active { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.field { display: flex; flex-direction: column; gap: 5px; margin-top: 11px; color: var(--text-faint); font-size: 10px; }
.field input, .field textarea { width: 100%; padding: 8px 10px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--surface-lowest); color: var(--text); font-size: 11px; }
.transport { display: flex; align-items: center; gap: 10px; margin-bottom: 11px; }
.transport-btn { width: 38px; height: 38px; border: 0; border-radius: 50%; background: var(--primary); color: var(--on-primary); font-size: 13px; cursor: pointer; }
.transport-link { border: 0; background: transparent; color: var(--text-faint); font-size: 10px; cursor: pointer; }
.transport-time { margin-left: auto; color: var(--text-faint); font-family: var(--font-mono); font-size: 9px; }
.button-primary.full { width: 100%; min-height: 40px; padding: 8px 12px; border-radius: 9px; font-size: 11px; }
.action-row { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; margin-top: 8px; }
.action-row button { min-height: 34px; padding: 6px 8px; border-radius: 8px; font-size: 10px; }
.control-note { margin: 9px 0 0; color: var(--text-faint); font-size: 10px; line-height: 1.7; }
.control-note.success { color: var(--primary); }
.control-note.error { color: var(--secondary); }
.storyboard-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.storyboard-head .control-label { margin: 0; }
.ai-btn { padding: 4px 8px; border: 1px solid var(--line-soft); border-radius: 6px; background: transparent; color: var(--secondary); font-size: 9px; cursor: pointer; }
.storyboard-list { display: flex; flex-direction: column; gap: 9px; margin: 10px 0 0; padding: 0; list-style: none; }
.storyboard-list li { display: grid; grid-template-columns: 62px 1fr; gap: 8px; padding-top: 9px; border-top: 1px solid var(--line-soft); }
.storyboard-list li:first-child { border-top: 0; padding-top: 0; }
.storyboard-list > li > span { color: var(--primary); font-family: var(--font-mono); font-size: 8px; padding-top: 2px; }
.storyboard-list strong { display: block; font-size: 10px; font-weight: 650; }
.storyboard-list p { margin: 3px 0 0; color: var(--text-faint); font-size: 9px; line-height: 1.55; }
@media (max-width: 940px) { .video-layout { grid-template-columns: 1fr; } .video-controls { display: grid; grid-template-columns: 1fr 1fr; align-items: start; } .storyboard-card { grid-column: 1 / -1; } }
@media (max-width: 580px) { .video-controls { grid-template-columns: 1fr; } .phone-frame { width: min(270px, 100%); } .stage-caption { display: block; } .mono { display: block; margin-top: 4px; } }
</style>
