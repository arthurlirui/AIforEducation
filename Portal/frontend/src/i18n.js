/**
 * 轻量双语支持: 模块级单例 reactive, 全组件共享。
 * 项目/论文正文走后端双语字段, 这里只放 UI 静态文案。
 */
import { reactive } from 'vue'

const saved = typeof localStorage !== 'undefined' ? localStorage.getItem('portal-lang') : null

// 默认英语; 用户手动切换过的选择 (localStorage) 优先
export const i18n = reactive({
  lang: saved === 'zh' ? 'zh' : 'en',
})

// <html lang> 跟随界面语言
if (typeof document !== 'undefined') {
  document.documentElement.lang = i18n.lang
}

const DICT = {
  zh: {
    'nav.overview': '总览',
    'nav.projects': '项目',
    'nav.papers': '论文',
    'nav.about': '关于',
    'hero.eyebrow': 'AIforEducation · 数字艺术长廊',
    'hero.title1': '艺术 · 教育 · 算法',
    'hero.title2': '九个子项目，一场持续的实验',
    'hero.sub': '从波点艺术到历史沙盘，从油画动态化到绘画手势教练——用 AI 把美育与通识教育做成可以走进去、摸得着的作品。',
    'hero.scroll': '向下滑动开始参观',
    'overview.eyebrow': '展品目录',
    'overview.title': '九件展品',
    'overview.sub': '每一件都是一个可运行、有测试、写论文的完整研究项目。点击进入展厅。',
    'projects.eyebrow': '展厅',
    'papers.eyebrow': '文献',
    'papers.title': '论文与手稿',
    'papers.sub': '五篇论文与综述，均由仓库中的真实代码与实验支撑。',
    'papers.view': '查看 PDF',
    'papers.no-pdf': 'PDF 未编译',
    'about.eyebrow': '关于',
    'about.title': '这座仓库',
    'about.sub': '一个以「AI for Education」为主题的长期研究仓库：艺术、历史、编程教学与技术中台在这里交汇。',
    'about.stats.projects': '个子项目',
    'about.stats.papers': '篇论文',
    'about.stats.paintings': '张共享名画素材',
    'about.quickstart': '快速开始',
    'about.shared': '共享名画素材库',
    'demo.hint': '实时演示 · 可交互',
    'demo.openpage': '独立页面',
    'demo.back': '返回主页',
    'demo.notfound': '未找到该演示',
    'demo.reload': '重新生成',
    'demo.dotart.style': '流派',
    'demo.dotart.palette': '配色',
    'media.video': '真实管线视频',
    'media.frames': '管线帧序列',
    'media.frames.pause': '暂停',
    'media.frames.play': '播放',
    'footer.note': 'AIforEducation — 用算法与美术, 做认真的教育。',
    'load.error': '内容加载失败：请确认后端已启动 (uvicorn app.main:app --port 8760)。',
    'gallery.empty': '本地媒体未找到，该区自动隐藏。',
  },
  en: {
    'nav.overview': 'Overview',
    'nav.projects': 'Projects',
    'nav.papers': 'Papers',
    'nav.about': 'About',
    'hero.eyebrow': 'AIforEducation · Digital Art Gallery',
    'hero.title1': 'Art · Education · Algorithms',
    'hero.title2': 'Nine projects, one ongoing experiment',
    'hero.sub': 'From dot art to historical sandboxes, from animated oil paintings to gesture coaching for painters — AI turned into aesthetic and general education you can walk into and touch.',
    'hero.scroll': 'Scroll to enter the gallery',
    'overview.eyebrow': 'Catalogue',
    'overview.title': 'Nine Exhibits',
    'overview.sub': 'Each exhibit is a complete research project — runnable, tested, and written up. Click to enter its hall.',
    'projects.eyebrow': 'The Halls',
    'papers.eyebrow': 'Literature',
    'papers.title': 'Papers & Manuscripts',
    'papers.sub': 'Five papers and surveys, each backed by real code and experiments in this repository.',
    'papers.view': 'View PDF',
    'papers.no-pdf': 'PDF not built',
    'about.eyebrow': 'About',
    'about.title': 'This Repository',
    'about.sub': 'A long-running research monorepo on “AI for Education”, where art, history, programming pedagogy and platform engineering meet.',
    'about.stats.projects': 'sub-projects',
    'about.stats.papers': 'papers',
    'about.stats.paintings': 'shared masterpieces',
    'about.quickstart': 'Quick Start',
    'about.shared': 'Shared Masterpiece Library',
    'demo.hint': 'Live demo · interactive',
    'demo.openpage': 'Standalone page',
    'demo.back': 'Back to gallery',
    'demo.notfound': 'Demo not found',
    'demo.reload': 'Regenerate',
    'demo.dotart.style': 'Style',
    'demo.dotart.palette': 'Palette',
    'media.video': 'Real pipeline video',
    'media.frames': 'Pipeline frame sequence',
    'media.frames.pause': 'Pause',
    'media.frames.play': 'Play',
    'footer.note': 'AIforEducation — serious education, made with algorithms and fine arts.',
    'load.error': 'Failed to load content: is the backend running? (uvicorn app.main:app --port 8760)',
    'gallery.empty': 'Local media not found — section hidden.',
  },
}

export function t(key) {
  return DICT[i18n.lang][key] ?? key
}

export function toggleLang() {
  i18n.lang = i18n.lang === 'zh' ? 'en' : 'zh'
  localStorage.setItem('portal-lang', i18n.lang)
  if (typeof document !== 'undefined') {
    document.documentElement.lang = i18n.lang
  }
}
