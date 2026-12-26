/** 路由: history 模式 (深链接直刷由后端 SPA fallback 回 index.html)。 */
import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import ProjectsView from '../views/ProjectsView.vue'
import ProjectDetailView from '../views/ProjectDetailView.vue'
import DemoView from '../views/DemoView.vue'
import PapersView from '../views/PapersView.vue'
import ShowcaseView from '../views/ShowcaseView.vue'
import AboutView from '../views/AboutView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: HomeView },
    { path: '/experience/gallery', name: 'artilus-gallery', component: () => import('../views/experience/GalleryView.vue') },
    { path: '/experience/scan', name: 'artilus-scan', component: () => import('../views/experience/ScanView.vue') },
    { path: '/experience/reimagine', name: 'artilus-reimagine', component: () => import('../views/experience/ReimagineView.vue') },
    { path: '/experience/animation', name: 'artilus-animation', component: () => import('../views/experience/AnimationView.vue') },
    { path: '/experience/studio', name: 'artilus-studio', component: () => import('../views/experience/StudioView.vue') },
    { path: '/experience/market', name: 'artilus-market', component: () => import('../views/experience/MarketView.vue') },
    { path: '/projects', name: 'projects', component: ProjectsView },
    { path: '/project/:id', name: 'project', component: ProjectDetailView },
    { path: '/demo/:id', name: 'demo', component: DemoView },
    { path: '/papers', name: 'papers', component: PapersView },
    { path: '/showcase', name: 'showcase', component: ShowcaseView },
    { path: '/about', name: 'about', component: AboutView },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.hash) return { el: to.hash, behavior: 'smooth' }
    return { top: 0 }
  },
})
