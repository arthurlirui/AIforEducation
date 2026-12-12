/**
 * vue-i18n 双语 (默认英语; localStorage 显式选择优先)。
 * 同时导出 v1 兼容 API (t / i18n.lang / toggleLang), demo 包装组件零改动迁移。
 */
import { createI18n } from 'vue-i18n'

const saved = typeof localStorage !== 'undefined' ? localStorage.getItem('portal-lang') : null

export const i18nInstance = createI18n({
  legacy: false,
  locale: saved === 'zh' ? 'zh' : 'en',
  fallbackLocale: 'en',
  messages: {
    en: {
      'nav.home': 'Home',
      'nav.projects': 'Projects',
      'nav.papers': 'Papers',
      'nav.showcase': 'Showcase',
      'nav.about': 'About',
      'theme.toLight': 'Daylight mode',
      'theme.toDark': 'Night mode',
      'hero.eyebrow': 'AIforEducation · Digital Art Gallery',
      'hero.title1': 'Art, code & education.',
      'hero.title2': 'Nine projects, one ongoing experiment',
      'hero.sub': 'Nine research projects exploring how AI can generate, render, and explain art — and help people learn to make it.',
      'hero.cta': 'Explore the collection',
      'hero.ctaPapers': 'Read the papers',
      'home.featured': 'Featured exhibits',
      'home.index': 'The collection',
      'home.indexSub': 'Nine research projects, each runnable, tested and written up. Click any exhibit for the full story.',
      'home.viewAll': 'Browse all projects →',
      'home.papersTeaser': 'From the studio',
      'projects.title': 'The Collection',
      'projects.sub': 'Nine projects across art creation, teaching platforms and infrastructure. Filter by kind.',
      'projects.all': 'All',
      'projects.art': 'Art creation',
      'projects.teaching': 'Teaching',
      'projects.platform': 'Platform',
      'detail.back': '‹ All projects',
      'detail.openDemo': 'Standalone demo',
      'detail.overview': 'Overview',
      'detail.highlights': 'Highlights',
      'detail.techStack': 'Tech stack',
      'detail.papers': 'Related papers',
      'detail.media': 'From the pipeline',
      'demo.back': 'Back',
      'demo.notfound': 'Demo not found',
      'papers.title': 'Papers & Manuscripts',
      'papers.sub': 'Five papers and surveys, each backed by real code and experiments in this repository.',
      'papers.view': 'View PDF',
      'papers.noPdf': 'PDF not built',
      'showcase.title': 'Inspiration Gallery',
      'showcase.sub': 'A curated shelf of external AI × Three.js experiments — grouped by the role AI plays: generating content, sensing people, being visualized, writing code, or powering the ecosystem. Every link verified; each one is worth an hour of play.',
      'showcase.all': 'All',
      'showcase.generate': 'AI generates',
      'showcase.sense': 'AI senses',
      'showcase.visualize': 'AI visualized',
      'showcase.codegen': 'AI writes code',
      'showcase.ecosystem': 'Ecosystem',
      'showcase.visit': 'Open ↗',
      'about.title': 'This Repository',
      'about.sub': 'A long-running research monorepo on “AI for Education”, where art, history, programming pedagogy and platform engineering meet.',
      'about.stats.projects': 'sub-projects',
      'about.stats.papers': 'papers',
      'about.stats.paintings': 'shared masterpieces',
      'about.shared': 'Shared masterpiece library',
      'about.quickstart': 'Quick start',
      'about.stack': 'This portal',
      'footer.note': 'AIforEducation — serious education, made with algorithms and fine arts.',
      'load.error': 'Failed to load content: is the backend running? (uvicorn app.main:app --port 8760)',
      'media.video': 'Real pipeline video',
      'media.frames': 'Pipeline frame sequence',
      'media.frames.pause': 'Pause',
      'media.frames.play': 'Play',
      'demo.hint': 'Live demo · interactive',
      'demo.reload': 'Regenerate',
      'demo.dotart.style': 'Style',
      'demo.dotart.palette': 'Palette',
      'gallery.empty': 'Local media not found — section hidden.',
    },
    zh: {
      'nav.home': '主页',
      'nav.projects': '项目',
      'nav.papers': '论文',
      'nav.showcase': '灵感展廊',
      'nav.about': '关于',
      'theme.toLight': '白昼模式',
      'theme.toDark': '夜晚模式',
      'hero.eyebrow': 'AIforEducation · 数字艺术长廊',
      'hero.title1': '艺术 × 教育 × 算法',
      'hero.title2': '九个子项目，一场持续的实验',
      'hero.sub': '九个项目，从算法生成艺术，到三维沉浸名画与绘画教学——把 AI 变成可看、可玩的教育现场。',
      'hero.cta': '浏览作品',
      'hero.ctaPapers': '阅读论文',
      'home.featured': '精选展品',
      'home.index': '展品目录',
      'home.indexSub': '九个研究项目，每个都可运行、有测试、写论文。点击任意展品阅读完整故事。',
      'home.viewAll': '浏览全部项目 →',
      'home.papersTeaser': '来自工作室',
      'projects.title': '展品目录',
      'projects.sub': '九个项目，覆盖艺术创作、教学平台与基础设施。按类别筛选。',
      'projects.all': '全部',
      'projects.art': '艺术创作',
      'projects.teaching': '教学',
      'projects.platform': '平台',
      'detail.back': '‹ 全部项目',
      'detail.openDemo': '独立演示',
      'detail.overview': '概览',
      'detail.highlights': '亮点',
      'detail.techStack': '技术栈',
      'detail.papers': '相关论文',
      'detail.media': '管线产物',
      'demo.back': '返回',
      'demo.notfound': '未找到该演示',
      'papers.title': '论文与手稿',
      'papers.sub': '五篇论文与综述，均由仓库中的真实代码与实验支撑。',
      'papers.view': '查看 PDF',
      'papers.noPdf': 'PDF 未编译',
      'showcase.title': '灵感展廊',
      'showcase.sub': '一组精选的外部 AI × Three.js 实验，按 AI 扮演的角色分组：生成内容、感知交互、被可视化、书写代码与生态工具。每条链接均已核验，值得点进去玩一小时。',
      'showcase.all': '全部',
      'showcase.generate': 'AI 生成',
      'showcase.sense': 'AI 感知',
      'showcase.visualize': 'AI 可视化',
      'showcase.codegen': 'AI 写码',
      'showcase.ecosystem': '生态工具',
      'showcase.visit': '打开 ↗',
      'about.title': '这座仓库',
      'about.sub': '一个以「AI for Education」为主题的长期研究仓库：艺术、历史、编程教学与技术中台在这里交汇。',
      'about.stats.projects': '个子项目',
      'about.stats.papers': '篇论文',
      'about.stats.paintings': '张共享名画素材',
      'about.shared': '共享名画素材库',
      'about.quickstart': '快速开始',
      'about.stack': '本站',
      'footer.note': 'AIforEducation — 用算法与美术, 做认真的教育。',
      'load.error': '内容加载失败：请确认后端已启动 (uvicorn app.main:app --port 8760)。',
      'media.video': '真实管线视频',
      'media.frames': '管线帧序列',
      'media.frames.pause': '暂停',
      'media.frames.play': '播放',
      'demo.hint': '实时演示 · 可交互',
      'demo.reload': '重新生成',
      'demo.dotart.style': '流派',
      'demo.dotart.palette': '配色',
      'gallery.empty': '本地媒体未找到，该区自动隐藏。',
    },
  },
})

// ---- v1 兼容导出 (demo 包装组件 import { t, i18n } from '../i18n.js') ----
export const i18n = {
  get lang() {
    return i18nInstance.global.locale.value
  },
}

export function t(key) {
  return i18nInstance.global.t(key)
}

export function toggleLang() {
  i18nInstance.global.locale.value = i18nInstance.global.locale.value === 'zh' ? 'en' : 'zh'
  localStorage.setItem('portal-lang', i18nInstance.global.locale.value)
  if (typeof document !== 'undefined') {
    document.documentElement.lang = i18nInstance.global.locale.value
  }
}

if (typeof document !== 'undefined') {
  document.documentElement.lang = i18nInstance.global.locale.value
}
