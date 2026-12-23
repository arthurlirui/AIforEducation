<script setup>
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useArtilusStore } from '../../stores/artilus.js'
import { artilusText } from '../../artilus/text.js'

const store = useArtilusStore()
const { locale } = useI18n()
const text = computed(() => artilusText[locale.value] || artilusText.en)
const fileInput = ref(null)
const file = ref(null)
const intent = ref('')
const fileError = ref('')
const generateGLB = ref(false)
const result = ref(null)
const error = ref('')

function chooseImage(event) {
  const selected = event.target.files?.[0]
  fileError.value = ''
  if (selected && (!['image/png', 'image/jpeg'].includes(selected.type) || selected.size > 8 * 1024 * 1024)) {
    fileError.value = text.chooseImage
    file.value = null
    event.target.value = ''
    return
  }
  file.value = selected || null
}
async function generate() {
  error.value = ''
  result.value = null
  if (!file.value || !file.value.type.startsWith('image/')) { error.value = fileError.value || text.chooseImage; return }
  if (!store.liveReady) { error.value = store.capabilities?.reason || text.liveMissing; return }
  try {
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result)
      reader.onerror = () => reject(new Error('Cannot read the selected image'))
      reader.readAsDataURL(file.value)
    })
    result.value = await store.generateScene({ painting: 'custom', image: dataUrl, intent: intent.value, generate_glb: generateGLB.value })
  } catch (err) { error.value = err.message }
}
</script>
<template>
  <section class="live-panel">
    <div class="upload">
      <h2>{{ text.generate }}</h2>
      <div class="form-row">
        <label class="file-label"><span>{{ file ? file.name : text.chooseImage }}</span><input ref="fileInput" type="file" accept="image/png,image/jpeg" @change="chooseImage" /></label>
        <label class="glb-toggle"><input v-model="generateGLB" type="checkbox" />{{ locale === 'zh' ? '同时生成可下载的 Blender 场景' : 'Also generate a downloadable Blender scene' }}</label>
        <button class="button-primary" :disabled="store.busy" @click="generate">{{ store.busy ? text.pendingGeneration : text.generateScene }}</button>
      </div>
      <label class="intent"><span>{{ text.storyIdea }}</span><input v-model="intent" maxlength="1200" :placeholder="text.ideaPlaceholder" /></label>
      <p v-if="!store.liveReady" class="error">{{ text.liveMissing }}</p>
      <p v-if="error || fileError" class="error" role="alert">{{ error || fileError }}</p>
    </div>
    <div v-if="result" class="result" data-testid="scene-plan-result">
      <span class="result-label">{{ text.actualAnalysis }}</span>
      <h3>{{ result.spec.title }}</h3>
      <p>{{ result.spec.summary }}</p>
      <div class="palette"><i v-for="color in result.spec.palette" :key="color" :style="{ background: color }" :title="color"></i></div>
      <div class="layer-list"><article v-for="layer in result.spec.layers" :key="layer.id"><strong>{{ layer.name }}</strong><span>{{ layer.role }} · {{ layer.kind }}</span></article></div>
      <p v-if="result.artifacts?.glb" class="source">{{ locale === 'zh' ? '来源：实际多模态模型策划 + 本地 Blender 构筑。通用再创作，需要艺术精修，并非原画精准重建。' : 'Live multimodal planning + local Blender generation. A generic reconstruction requiring artistic refinement, not a measured reconstruction.' }}</p>
      <p v-else class="source">Source: live multimodal model · scene planning only, not a claimed generated 3D preview.</p>
      <a v-if="result.artifacts?.glb" :href="result.artifacts.glb" download class="result-download">{{ text.downloadModel }} ↗</a>
    </div>
  </section>
</template>
<style scoped>
.live-panel { margin: 0 0 26px; }
.upload { padding: 20px; border: 1px solid var(--line-soft); border-radius: 14px; background: var(--surface-low); }
h2 { margin: 0 0 16px; font-size: 17px; }
.form-row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
.file-label { flex: 1 1 230px; padding: 12px; border: 1px dashed var(--line); border-radius: 9px; color: var(--text-dim); font-size: 12px; cursor: pointer; }
.file-label input { position: absolute; width: 1px; height: 1px; opacity: 0; }
.intent { display: flex; flex-direction: column; gap: 7px; margin-top: 15px; color: var(--text-faint); font-size: 12px; }
.glb-toggle { display: inline-flex; align-items: center; gap: 8px; flex: 1 1 100%; color: var(--text-dim); font-size: 12px; cursor: pointer; }
.glb-toggle input { width: 16px; height: 16px; accent-color: var(--primary); cursor: pointer; }
.intent input { width: 100%; padding: 10px 12px; border: 1px solid var(--line-soft); border-radius: 8px; background: var(--surface-lowest); color: var(--text); }
.error { color: var(--secondary); font-size: 12px; line-height: 1.7; }
.result { margin-top: 15px; padding: 20px; border-left: 3px solid var(--primary); background: var(--primary-soft); }
.result-label { color: var(--primary); font-size: 10px; letter-spacing: .1em; }
.result h3 { margin: 7px 0; }
.result p { color: var(--text-dim); font-size: 13px; }
.palette { display: flex; gap: 9px; }
.palette i { width: 29px; height: 29px; border: 2px solid var(--surface-lowest); border-radius: 50%; }
.layer-list { display: flex; flex-wrap: wrap; gap: 15px; margin-top: 17px; }
.layer-list article { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
.layer-list span, .source { color: var(--text-faint); font-size: 10px; }
.result-download { display: inline-flex; margin-top: 5px; padding: 8px 13px; border: 1px solid var(--line); border-radius: 8px; color: var(--primary); font-size: 12px; }
.result-download:hover { text-decoration: none; background: var(--primary-soft); }
</style>
