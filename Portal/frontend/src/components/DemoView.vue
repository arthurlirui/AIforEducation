<script setup>
/**
 * DemoView — 按项目 demo 类型渲染对应演示组件。
 * 主页展区与演示独立页 (DemoPage) 共用, 保证两处行为一致。
 */
import DemoDotArt from './demos/DemoDotArt.vue'
import DemoThree from './demos/DemoThree.vue'
import DemoCanvas2D from './demos/DemoCanvas2D.vue'
import DemoSlideshow from './demos/DemoSlideshow.vue'
import DemoGallery from './demos/DemoGallery.vue'

const props = defineProps({
  project: { type: Object, required: true },
  images: { type: Array, default: () => [] }, // gallery 型项目的 manifest 图片
})
</script>

<template>
  <DemoDotArt v-if="project.demo === 'dotart'" />
  <DemoThree v-else-if="project.demo === 'layers'" :preset="project.demo_preset || 'oil'" />
  <DemoThree v-else-if="project.demo === 'terrain'" preset="terrain" />
  <DemoCanvas2D v-else-if="project.demo === 'pattern'" kind="pattern" />
  <DemoCanvas2D v-else-if="project.demo === 'nodegraph'" kind="nodegraph" />
  <DemoSlideshow v-else-if="project.demo === 'slideshow'" />
  <DemoGallery v-else-if="project.demo === 'gallery'" :images="images" />
</template>
