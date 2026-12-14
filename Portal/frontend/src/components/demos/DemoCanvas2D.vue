<script setup>
/** DemoCanvas2D — shared Canvas 2D wrapper: kind ∈ 'pattern' | 'nodegraph'. */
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
.demo-canvas { position: absolute; inset: 0; width: 100%; height: 100%; cursor: pointer; }
</style>
