<script setup>
/** DemoCanvas2D — Canvas 2D demo 通用包装: kind ∈ 'pattern' | 'nodegraph'。 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useVisible } from '../../composables/useVisible.js'
import { PatternDemo } from '../../demos/PatternDemo.js'
import { NodeGraphDemo } from '../../demos/NodeGraphDemo.js'
import { t } from '../../i18n.js'

const props = defineProps({ kind: { type: String, required: true } })

const rootEl = ref(null)
const visible = useVisible(rootEl)
let demo = null

function create() {
  if (demo || !rootEl.value) return
  const canvas = rootEl.value.querySelector('canvas')
  demo = props.kind === 'pattern' ? new PatternDemo(canvas) : new NodeGraphDemo(canvas)
}

onMounted(() => { if (visible.value) { create(); demo?.start() } })
onBeforeUnmount(() => { demo?.dispose(); demo = null })
watch(visible, (v) => {
  if (v) { create(); demo?.resize?.(); demo?.start() }
  else demo?.stop()
})
</script>

<template>
  <div ref="rootEl" class="demo-stage">
    <canvas class="demo-canvas"></canvas>
    <div class="demo-badge">{{ t('demo.hint') }}</div>
  </div>
</template>

<style scoped>
.demo-stage {
  position: relative;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--bg-soft);
  overflow: hidden;
  aspect-ratio: 16 / 10;
}
.demo-canvas { position: absolute; inset: 0; width: 100%; height: 100%; cursor: pointer; }
.demo-badge {
  position: absolute; top: 10px; left: 12px;
  font-size: 11px; letter-spacing: 0.08em; color: var(--text-dim);
  background: rgba(10, 10, 15, 0.6); border: 1px solid var(--line-soft);
  border-radius: 999px; padding: 2px 10px; pointer-events: none;
}
</style>
