# Portal 代码审阅报告（2026-12-24）

> 审阅范围：`Portal/backend/app/**`、`Portal/backend/tests/**`、`Portal/frontend/src/**`、`Portal/frontend/index.html`、`vite.config.js`，前后端共约 30 个源文件逐行通读（CSS 通读以可访问性/布局缺陷为主）。
> 审阅前提：Portal 刚刚完成 Material 3 全站视觉重构（commit `c6c6c1c`）。本次重点核对重构后的页面/组件行为与后端媒体/路由契约。
> 验证限制：当前环境未安装 pytest/fastapi，且 `Portal/frontend/node_modules` 不存在，**未能运行后端测试与 `vite build`**；以下结论均为静态读码确认，不含需实测才能确认的推测项。`docs/reviews/` 原有 7 份审阅未覆盖 Portal，本报告为首次审阅。

## 一、模块结构

| 模块 | 文件 | 职责 |
|---|---|---|
| 后端入口 | `backend/app/main.py` | FastAPI 工厂：CORS、路由、/assets 静态托管、SPA history fallback |
| 配置 | `backend/app/config.py` | 仓库根定位、媒体/PDF 白名单目录、端口 |
| 内容 API | `backend/app/routers/content.py`, `services/content.py` | projects/papers/stats，JSON 加载即 pydantic 校验 + lru_cache |
| 媒体 API | `backend/app/routers/media.py`, `services/media.py` | 磁盘探测 manifest（缺即隐藏）+ 白名单直供 /media /pdf |
| 模型 | `backend/app/schemas.py` | Project/Paper/MediaItem/Stats（同时是数据文件校验契约） |
| 前端壳 | `frontend/src/App.vue`, `main.js`, `router/index.js` | 路由过渡、全局数据装载、主题/语言初始化、v-reveal 指令 |
| 状态 | `stores/{content,ui}.js` | 内容一次拉取全站共享；主题 localStorage 持久化 |
| 页面 | `views/{Home,Projects,ProjectDetail,Demo,Papers,Showcase,About}View.vue` | 七类路由页 |
| 通用组件 | `components/{NavBar,ProjectCard,SiteFooter,MediaCard,FrameSeqPlayer,DemoHost}.vue` | 导航/卡片/媒体/演示分发 |
| 演示包装 | `components/demos/{DemoDotArt,DemoThree,DemoCanvas2D,DemoSlideshow,DemoGallery}.vue` | 按可见性起停，分发到引擎 |
| 引擎 | `demos/{DotArtDemo,NodeGraphDemo,PatternDemo}.js`, `three/{engine,HeroScene,LayeredPaintingDemo,TerrainDemo}.js` | Canvas 2D / Three.js 实时演示，含 dispose 与 reduced-motion |
| 数据/样式 | `data/showcase.js`, `styles/{tokens,base,demos}.css` | 灵感展廊 16 条外链数据、Material 3 令牌与组件样式 |

## 二、后端审阅

### 2.1 总体结论

后端整体质量良好：`resolve_media_path` / `resolve_pdf_path` 都做了 `resolve()` + `relative_to(root)` + 白名单目录 + 扩展名检查（按当前实现可阻断符号链接与 `..` 穿越，`tests/test_api.py` 已覆盖）；数据接入 `model_validate` 启动即暴露坏数据；MediaItem/Project schema 与前端字段一一对应；SPA fallback 对保留前缀与"看似文件名"路径有区分。

### 2.2 具体问题

- **[LOW] `_RESERVED` 前缀判断过宽**：`backend/app/main.py:27,67-71`
  ```python
  _RESERVED = ("api/", "media/", "pdf/", "assets/", "docs")
  if any(full_path == p.rstrip("/") or full_path.startswith(p) for p in _RESERVED)
  ```
  `"docs"` 无斜杠且用 `startswith`，任何 `/docs...` 路径（如 `/docsomething`、`/docsx`）都会 404 而非回 SPA。当前前端无此类路由，属可预期的窄化问题；建议 `"docs"` → `"docs/"`/`"docs"` 精确匹配（保留 `/docs` 精确 404 语义）。另外 `/assets` 已在 dist 存在时由 `StaticFiles` mount 处理，这里的用途仅为"无 dist 时"的保守拦截，可加注释避免误读。

- **[LOW] `/media` 白名单允许 `.svg` 且同源直出**：`backend/app/config.py:35`、`routers/media.py:18-23`
  `MEDIA_EXTS` 含 `.svg`，白名单目录含运行时产物目录 `OilPaintingPlatform/backend/output`（可能含生成/上传的 SVG）。`FileResponse` 未设置 `X-Content-Type-Options: nosniff` 或 `Content-Disposition`。虽然仓库内素材可信，但若运行时产物目录出现带脚本的 SVG，打开 `/media/<path>.svg` 会在 Portal 同源执行脚本。本地演示站风险低；建议对 `.svg` 响应加 `Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'` 或 `Content-Disposition: attachment` 之外的其他隔离策略，并全局加 `nosniff`。

- **[LOW] 探测清单与阶段数据存在重复事实**：`backend/app/services/media.py:12-49`、`Services/content.py:13`、`views/AboutView.vue:24-26`
  前端 About 页的 `18`（共享名画）与后端 `SHARED_PAINTINGS=18`、`projects.json` 里 9 个项目/5 篇论文是两处硬编码；后端还提供了已测试但前端从未调用的 `GET /api/stats`。当前数字一致，不会出错，但后续增删项目/论文时 About 会显示加载期 fallback（`content.projects.length || 9`）或陈旧数字。建议 `content.load()` 一并拉 `/stats` 存入 store（或 About 用 store 的长度 + stats.paintings）。

## 三、前端审阅

### 3.1 关键问题

#### [MED-1] FrameSeqPlayer：单帧加载失败 → 进度永久卡住、无播放控件，且帧索引错位

- 位置：`frontend/src/components/FrameSeqPlayer.vue:29-41,77-82,102-107`
```js
function loadNext() {
  if (loadIdx >= props.urls.length) return
  const img = new Image()
  img.onload = () => {
    loadedCount.value++
    if (current === loadIdx && canvasEl.value) drawFrame(loadIdx)
    loadIdx++
    loadNext()
  }
  img.onerror = () => { loadIdx++; loadNext() }   // 失败不计数，也不占 frames 槽位
  img.src = props.urls[loadIdx]
  frames.push(img)                                // 仅成功加载的图像进 frames
}
```
- 确认（读码）：
  1. 模板 `v-if="loadedCount < urls.length"` 显示 `{{ loadedCount }} / {{ urls.length }} frames`，`v-else` 才渲染播放/暂停按钮（`:102-107`）。任一帧 `onerror` 不增加 `loadedCount`，因此 `loadedCount` 永远达不到 `urls.length`，loading 胶囊永久停留、按钮永不出现。
  2. `frames` 是紧凑数组（失败帧跳过不 push），而 `current` 是 URL 索引并推进到 `Math.max(frames.length, urls.length)`（`:79`）。一旦中间某帧失败，后续 `drawFrame(current)` 会取到错位的图片（`frames[current]` 与 `urls[current]` 不再对应），表现为跳帧/错帧。
  3. `fitCanvas()` 取 `frames[0]`，若首帧失败则取到后续帧；`drawFrame` 的 `img.complete` 判断对 `current` 指向未加载槽位会静默跳过，画面长时间空白。
- 修复设计：用 `const frames = new Array(props.urls.length).fill(null)`，`onload` 时 `frames[idx] = img`；单独 `failed` 计数或让 `loadedCount` 在 `onload/onerror` 都 `+1`（显示 `done / total`）；`loop` 中推进 `current = (current + 1) % props.urls.length` 并跳过 `frames[current] == null`；首帧失败时 `fitCanvas` 扫描第一个已加载帧取宽高。补一个含坏 URL 的组件测试（如 vitest）或在手工验证中把其中一帧改坏。

#### [MED-2] DemoGallery：移动端单列网格被 `max-height:520px; overflow:hidden` 裁掉，超出图片不可达

- 位置：`frontend/src/components/demos/DemoGallery.vue:51,59`
```css
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; padding: 8px; max-height: 520px; overflow: hidden; }
@media (max-width: 480px) { .grid { grid-template-columns: 1fr; } ... }
```
- 确认：480px 以下单列布局，每个 cell 为 `aspect-ratio: 16/10`，6 张图（DotArtKit）在 ~360px 容器内单张高约 200px，5 张图（GestureCoach）约 1000px，远超 520px；`overflow: hidden` 直接裁切且不可滚动。`ProjectDetailView.vue:99-101` 与 `DemoHost` 中的 gallery 直接使用该组件，未像 `DemoView.vue:78` 那样覆盖 `.gallery .grid { max-height: none; }`。命中条件：项目详情页/独立演示页在 ≤480px 宽屏展示 oilpaintingplatform（6 图）或 gesturecoach（5 图）时，后 2–4 张图无法点开（按钮仍在 DOM 但被裁剪不可见/不可点）。
- 修复设计：移除 `.grid` 的 `max-height`/`overflow: hidden`（或改 `overflow-y: auto` 并加 `-webkit-overflow-scrolling: touch`）；若要限制桌面高度，只在 `@media (min-width: 700px)` 内应用，且 `DemoView` 的覆盖保持。补窄屏截图验证。

#### [LOW-1] ProjectDetailView 的 `document.title` 不随语言切换更新，离开路由也不恢复

- 位置：`frontend/src/views/ProjectDetailView.vue:29-37` 对比 `views/DemoView.vue:22-25`
```js
watch(
  () => project.value,
  (p) => { document.title = p ? `${locale.value === 'zh' ? p.name_zh : p.name_en} — ...` : ... },
  { immediate: true },
)
```
- 确认：`watch` 源只是 `project.value`，回调里读 `locale.value` 不会建立依赖；在详情页点击导航栏语言按钮后标题仍是旧语言（DemoView 因为 `watch(nameText)` 而正常）。另外 ProjectDetailView 没有 `onBeforeUnmount` 复位标题（DemoView 有），从详情页返回首页后浏览器标签仍残留 `<项目名> — AIforEducation`（HomeView 不设置 title）。低影响但可复现。
- 修复设计：`watch([() => project.value, locale], ...)`，并在 `onBeforeUnmount` 复位（或统一在 router 的 `afterEach` 按 `meta.title/route.name` 管理标题，减少逐页重复）。

#### [LOW-2] 演示包装器的 props 非响应式：同实例切换项目/预设时引擎不重建

- 位置：`frontend/src/components/demos/DemoThree.vue:9-27`、`DemoCanvas2D.vue:9-26`、`DemoDotArt.vue:13-31`；`frontend/src/App.vue:13-18`
- 确认：
  - `DemoThree` 只在 `ensureEngine()` 时读取 `props.preset`；`DemoCanvas2D` 只在 `create()` 时读取 `props.kind`；未 `watch` 这些 props。应用使用 `<router-view>` + `<Transition mode="out-in">` 但未给视图加 `:key="route.fullPath"`，`/project/a → /project/b`（同为 `layers` 或 `gallery` 等）时 `ProjectDetailView` 与 `DemoHost` 被复用，`DemoThree` 继续持有旧 `preset` 引擎（如 `oilpaintingstudio`(oil) → `artrealm3d`(artrealm)，或反向），渲染内容与项目不匹配。当前 UI 中两个详情页之间只有"回项目列表"的跳转（会卸载），但浏览器前进/后退、直接改地址或未来添加相关项目链接就会触发。
  - `DemoDotArt` 在 `visible` 变为 true 且 `demo` 为空时才 `new DotArtDemo(canvasEl)`，构造函数固定 `style='stipple' / palette='night'`；若用户在演示创建前（如尚未滚入视口时通过键盘聚焦工具条）改了 `style`/`palette`，`watch` 回调 `demo?.setStyle(s)` 落空，之后创建出的 demo 仍是默认值，与 `<select>` 显示不一致。
- 修复设计：`watch(() => props.preset / props.kind, () => { engine?.dispose(); engine = null; ensureEngine(); engine?.start() })`；`DemoDotArt` 在创建时把当前 `style.value`/`palette.value` 传入或创建后 `setStyle/setPalette`；更彻底的做法是在 `App.vue` 的 `<component :is="Component" :key="route.fullPath" />` 强制路由级重挂载（同时解决标题残留类问题，需评估重挂载 demo 的性能开销）。

#### [LOW-3] FrameSeqPlayer 未跟随容器尺寸变化重排画布

- 位置：`frontend/src/components/FrameSeqPlayer.vue:51-66,91-94`
- 确认：`fitCanvas` 仅在可见性唤醒与首帧加载时调用；不像 `three/engine.js` 那样挂 `ResizeObserver`。窗口缩放/移动端旋转/侧栏宽度变化后 canvas 内部分辨率不更新，CSS 拉伸变形或模糊。低优先级体验问题。
- 修复设计：给 `rootEl` 加 `ResizeObserver(() => fitCanvas())`（`onBeforeUnmount` 断开），或用与 ThreeDemo 相同的共享观察器。

#### [LOW-4] 英文界面下仍有中文硬编码文案（演示与配色名）

- 位置：`frontend/src/components/demos/DemoSlideshow.vue:12-17`（FRAMES 的 `note` 与 quiz 行均为中文）；`frontend/src/demos/DotArtDemo.js:9-14`（`PALETTES[].name` 仅中文：星夜金/朱砂/青瓷/水墨，中英模式都显示中文）；`views/AboutView.vue:9-13`（commands 的 note 仅英文）
- 确认：默认语言为英语（`i18n.js:10-12`），幻灯片演示帧与波点配色选项在英语模式下仍显示中文。与站点"完整双语"定位不一致，建议把可展示文案迁入 i18n（图标/配色名可保留中英双名对象）。

#### [LOW-5] NavBar 桌面触控目标小于 44px、移动菜单 Esc 作用域过窄

- 位置：`frontend/src/components/NavBar.vue:26,95-112,118-135`
- 确认：`.icon-btn, .lang { width: 40px; height: 40px }`，`.nav-link` 竖直 padding 8px + 13px×1.4 行高 ≈ 34px；仅 `@media (max-width:800px)` 才提升到 44px。重构说明声称"触控目标 ≥44px"，桌面（含平板横屏触摸）仍不足。另 `@keydown.esc` 挂在 `<nav>` 上，菜单打开后焦点若移到页面主体，Esc 不生效；菜单展开无焦点管理。
- 修复设计：桌面也保证 `min-height:44px`（图标按钮 44×44，或加透明 padding 扩大可点区）；Esc 监听放 `window`（`onMounted/onBeforeUnmount`，仅在 `menuOpen` 时绑定）；可选：菜单打开时把焦点移到首个链接、关闭时归还汉堡按钮。

## 四、已确认无问题的部分（避免误判）

- **SPA fallback 与静态资源**：`main.py` 对 `/api`、`/media`、`/pdf`、`/assets` 与含后缀路径均不接管，`tests/test_api.py:210-218` 覆盖；`/docs` 由 FastAPI 内置路由先匹配；`/assets` 挂载仅当产物目录存在。
- **媒体白名单与穿越防护**：`resolve_media_path` / `resolve_pdf_path` 先 `resolve()` 再分别对仓库根和白名单目录做 `relative_to`，扩展名校验在放行前；`tests/test_api.py:148-163` 覆盖 `../`、编码穿越、非白名单目录与错误扩展名。`probe_media` 只返回磁盘真实存在文件并跳过缺失项，前端按 manifest 渲染，缺失优雅降级。
- **i18n 响应性**：虽然 demo 组件通过兼容导出 `import { t } from '../../i18n.js'` 调用而非 `useI18n()`，但 `t()` 读取 `i18nInstance.global.locale` 的 ref，渲染时仍建立依赖，语言切换可触发更新（`DotArtDemo` 的 `STYLE_LABELS[i18n.lang][s]` 同理，getter 每次求值）。
- **Three.js 生命周期**：`three/engine.js` 的 `start/stop/dispose` 与 `useVisible` 双通道（IO + scroll/resize + 800ms 兜底轮询）能在离屏暂停、销毁时断开 ResizeObserver、dispose geometry/material/texture、`forceContextLoss` 并移除 canvas；`HeroScene`/`LayeredPaintingDemo`/`TerrainDemo` 均正确移除指针监听；`disposeObject` 会遍历材质上所有 `isTexture` 字段释放 `CanvasTexture`。`prefers-reduced-motion` 在引擎（只渲染一帧）与 CSS/reveal 指令三处一致处理。
- **路由激活态**：`NavBar` 中 `router-link to="/"` 依赖 Vue Router 4 的 `matched` 记录匹配，而非路径前缀，不会在所有路由上误激活（`exact-active-class` 写法冗余但无害）。
- **数据契约**：`Project`/`Paper` 的 pydantic 模型与 `projects.json`/`papers.json` 字段、前端各视图使用字段完全对齐；PDF 可用性由后端按磁盘实时标注，前端按 `pdf_available` 隐藏下载按钮。

## 五、建议修复顺序

1. **MED-1 / MED-2**（帧序列加载失败与移动端画廊裁剪，直接可见的功能缺陷，改动小）→ 顺手修 LOW-1（标题）与 LOW-2（props watch + router-view key）。
2. **LOW-4 / LOW-5**（双语与可访问性收尾）→ LOW-3（ResizeObserver）。
3. **后端 LOW 项**（保留前缀、nosniff/SVG、`/api/stats` 接入）可随下次后端改动一起清理；并为前端 DemoGallery/FrameSeqPlayer 补最小可测逻辑（若后续引入 vitest）。
