<script setup>
/** App 壳: 路由视图 + 导航/页脚 + 路由切换过渡 + 全局数据装载。 */
import { onMounted } from 'vue'
import { useContentStore } from './stores/content.js'
import NavBar from './components/NavBar.vue'
import SiteFooter from './components/SiteFooter.vue'

const content = useContentStore()
onMounted(() => content.load())
</script>

<template>
  <NavBar />
  <router-view v-slot="{ Component }">
    <Transition name="page" mode="out-in">
      <component :is="Component" />
    </Transition>
  </router-view>
  <SiteFooter />
</template>

<style>
.page-enter-active,
.page-leave-active { transition: opacity var(--duration-page) ease, transform var(--duration-page) ease; }
.page-enter-from,
.page-leave-to { opacity: 0; transform: translateY(4px); }
</style>
