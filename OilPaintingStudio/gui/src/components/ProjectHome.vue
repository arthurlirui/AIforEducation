<script setup>
// 项目主页: 画作库 + 导入 (§4.1)
import { ref, onMounted } from 'vue'
import { api } from '../api.js'
import { t } from '../i18n.js'
import BrandMark from './BrandMark.vue'
import ThemeTemplates from './ThemeTemplates.vue'

const emit = defineEmits(['open', 'notify', 'notify-error'])
const projects = ref([])
const name = ref('')
const file = ref(null)
const creating = ref(false)

async function load() {
  try { projects.value = await api.listProjects() }
  catch (e) { emit('notify-error', e) }
}

async function create() {
  if (!name.value || !file.value) { emit('notify', t('projectName') + ' / ' + t('paintingFile')); return }
  creating.value = true
  try {
    const p = await api.createProject(name.value, file.value)
    emit('notify', `${t('createProject')}: ${p.name}`, 'ok')
    name.value = ''; file.value = null
    await load()
    emit('open', p)
  } catch (e) { emit('notify-error', e) }
  finally { creating.value = false }
}

async function remove(p) {
  if (!confirm(t('deleteConfirm', p.name))) return
  try {
    await api.deleteProject(p.project_id)
    emit('notify', t('trashedToast'), 'ok')
    await load()
  } catch (e) { emit('notify-error', e) }
}

function statusDot(st) {
  return { done: 'var(--grn)', partial: 'var(--yel)', part: 'var(--yel)',
           running: 'var(--acc)', failed: 'var(--red)', todo: 'var(--inactive)' }[st?.status] || 'var(--inactive)'
}

onMounted(load)
</script>

<template>
  <div style="flex:1;display:flex;min-width:0">
    <!-- 画作库 -->
    <div style="flex:1;overflow:auto;padding:16px">
      <section class="home-brand" aria-labelledby="artilus-title">
        <div class="brand-lockup">
          <img class="artilus-lockup" src="/brand/artilus/artilus-lockup.jpg" width="1486" height="1062" alt="" />
          <div class="brand-copy">
            <h2 id="artilus-title" class="sr-only">Artilus</h2>
            <span class="brand-product">PaintingStudio</span>
            <p class="brand-engine"><BrandMark :size="18" />{{ t('brandEngine') }}</p>
            <p class="brand-demo">{{ t('demoSub') }}</p>
          </div>
        </div>
        <ThemeTemplates />
      </section>
      <h3 style="font-weight:600;margin-bottom:12px">{{ t('library') }}</h3>
      <div v-if="!projects.length" class="empty" style="padding:20px">
        {{ t('libraryEmpty') }}
      </div>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px">
        <div v-for="p in projects" :key="p.project_id"
             style="background:var(--panel);border:1px solid var(--bd);border-radius:10px;overflow:hidden;cursor:pointer"
             @click="emit('open', p)">
          <img :src="api.paintingUrl(p.project_id, true)" style="width:100%;height:110px;object-fit:cover" alt="thumbnail" />
          <div style="padding:8px 10px">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px">
              <b style="font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ p.name }}</b>
              <button class="mini" style="color:var(--red);flex:none" @click.stop="remove(p)">{{ t('deleteBtn') }}</button>
            </div>
            <div style="display:flex;gap:5px;margin-top:6px">
              <span v-for="(st, k) in p.pipeline_state" :key="k"
                    :style="{width:'14px',height:'6px',borderRadius:'3px',background:statusDot(st)}"
                    :title="`${k}: ${st.status}`"></span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 导入面板 -->
    <aside style="width:280px;background:var(--panel);border-left:1px solid var(--bd);padding:16px;display:flex;flex-direction:column;gap:10px;flex:none;overflow:auto">
      <h3 style="font-weight:600">{{ t('importTitle') }}</h3>
      <label class="mini">{{ t('projectName') }}</label>
      <input v-model="name" :placeholder="t('projectNamePh')" />
      <label class="mini">{{ t('paintingFile') }}</label>
      <input type="file" accept="image/png,image/jpeg" @change="file = $event.target.files[0]" />
      <img v-if="file" :src="URL.createObjectURL(file)" style="width:100%;border-radius:8px" alt="preview" />
      <button class="btn pri" :disabled="creating" @click="create">
        {{ creating ? t('creating') : t('createProject') }}
      </button>
      <div class="mini">{{ t('importHint') }}</div>
    </aside>
  </div>
</template>

<style scoped>
.home-brand {
  display: grid; grid-template-columns: minmax(360px, 1fr) minmax(0, 1.3fr);
  align-items: center; gap: 22px; padding: 18px 20px; margin-bottom: 18px;
  overflow: hidden; background: linear-gradient(120deg, var(--artilus-paper), var(--artilus-paper-soft));
  border: 1px solid var(--artilus-gold); border-radius: 10px;
}
.brand-lockup {
  display: grid; grid-template-columns: minmax(180px, 230px) minmax(0, 1fr);
  align-items: center; gap: 4px 16px; width: 100%; max-width: 460px; min-width: 0; justify-self: center;
}
.artilus-lockup { display: block; width: 100%; height: auto; aspect-ratio: 1486 / 1062; object-fit: contain; mix-blend-mode: multiply; }
.brand-copy { min-width: 0; }
.brand-product { display: block; color: var(--artilus-muted); font-size: 10px; letter-spacing: .16em; text-transform: uppercase; }
.brand-engine { display: flex; align-items: center; gap: 6px; margin-top: 9px; color: var(--artilus-ink); font-size: 11px; font-weight: 600; }
.brand-demo { margin-top: 5px; color: var(--artilus-muted); font-size: 11px; line-height: 1.5; }
@media (max-width: 1250px) {
  .home-brand { grid-template-columns: minmax(0, 1fr); gap: 12px; }
}
@media (max-width: 720px) {
  .home-brand { gap: 10px; padding: 14px; }
  .brand-lockup { grid-template-columns: 144px minmax(0, 1fr); max-width: 320px; }
}
</style>
