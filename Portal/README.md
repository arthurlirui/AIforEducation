# Portal — AIforEducation 数字艺术长廊 (v2)

全仓介绍站点：以线上美术馆的形式展示 AIforEducation 的九个子项目与五篇论文。v2 用仓库标准前后端框架重建：**Vue Router (history 模式) + Pinia + vue-i18n + axios + FastAPI 分层 (routers/services/schemas)**，多页面站点结构，明暗双主题，移动端适配。核心仍是**浏览器内实时交互演示**（Three.js / Canvas），辅以后端直供的本地真实媒体（管线视频、121 帧序列、各项目截图与生成图），缺失时对应卡片自动隐藏、不报错。

## 页面结构

| 路由 | 内容 |
|------|------|
| `/` | 首页：夜空展厅 Hero (粒子流场) + 精选展品 + 展品目录 + 论文速览 |
| `/projects` | 项目目录：九卡网格 + 类别筛选 (艺术创作/教学/平台) |
| `/project/:id` | **每项目独立详情页**：长文介绍 + 亮点 + 技术栈 + 相关论文 + 演示 + 管线媒体 |
| `/demo/:id` | 演示独立页：72svh 沉浸大画布 + 语言切换 |
| `/showcase` | 灵感展廊：16 个精选外部 AI × Three.js 实验（生成/感知/可视化/AI 写码/生态五类筛选，双语卡片外链） |
| `/papers` `/about` | 论文列表 / 仓库统计 + 快速开始 |

## 架构

```
Portal/
├── backend/                     FastAPI (端口 8760)
│   ├── app/data/*.json          项目/论文双语元数据 (数据文件, 改内容不碰代码)
│   ├── app/schemas.py           pydantic 响应模型 = 数据完整性契约 (加载即校验)
│   ├── app/services/            content (JSON 加载/查询/统计) + media (探测/白名单)
│   ├── app/routers/             health / content (项目目录·详情·论文·stats) / media
│   ├── app/main.py              create_app + SPA history fallback
│   └── tests/                   pytest + TestClient (19 测)
├── docs/screenshots/            v1 演示页截图 + v2/ 全路由截图 (双主题)
└── frontend/                    Vue 3 + Vite (dev 5175)
    └── src/
        ├── router/              createWebHistory 七路由 + scrollBehavior
        ├── stores/              pinia: content (全站数据) + ui (主题)
        ├── i18n.js              vue-i18n (默认英语, localStorage 优先), v1 兼容导出
        ├── styles/              tokens.css Material 3 双主题令牌 + base.css 版式 + demos.css 演示工具条
        ├── three/ demos/        ★ 六个交互演示引擎 (v1 原样保留)
        ├── composables/         useVisible 可见性三通道
        ├── data/showcase.js     灵感展廊数据 (16 条精选外部 demo, 双语, 纯前端静态)
        └── views/               Home / Projects / ProjectDetail / Demo / Papers / Showcase / About
```

## 演示与项目的映射

| 项目 | 演示 | 说明 |
|------|------|------|
| DotArtKit | Canvas 交互波点生成器 | 5 流派 × 4 配色可切换, 指针扰动, 深度即半径 |
| OilPaintingStudio | Three.js 多层视差油画 + 真实视频/帧序列 | 视频与 121 帧来自 `bak/OilPaintingRevive` 真实管线产物 |
| ArtRealm3D | Three.js 博物馆墙面 + 画框变体 | 程序化画层, 零图片依赖 |
| HistorySandbox | Three.js 程序化地形沙盘 | 顶点着色高度场 + 雾 + 山巅旗帜, 拖拽环绕 |
| AIforChinesePatterns | Canvas 傅里叶谐波纹样 | 渐进描画动画, 点击换新纹样 |
| AlgoHub | Canvas 算法节点图 | 点击触发"动态接管 → 沉淀" |
| TechLearnStudio | Hyperframe 风格自动翻页帧 | 纯 CSS/JS |
| OilPaintingPlatform / GestureCoach | manifest 图库 | 图片缺失自动隐藏 |

## 快速开始

```bash
# 开发模式 (前后端分离)
cd Portal/backend && pip install -r requirements.txt
uvicorn app.main:app --port 8760
# 另开终端
cd Portal/frontend && npm install && npm run dev
# 打开 http://127.0.0.1:5175

# 生产模式 (构建后单进程)
cd Portal/frontend && npm run build
cd Portal/backend && uvicorn app.main:app --port 8760
# 打开 http://127.0.0.1:8760
```

URL 参数支持 `?theme=light|dark` 与 `?lang=zh|en`（分享指定外观的链接）。

## 实现要点

- **SPA history fallback**（仓库首例）：vue-router history 模式的深链接（`/project/x`）直刷由后端 catch-all 回 `index.html`；`/api|/media|/pdf|/assets` 前缀与静态文件请求保持自身 404 语义，专项测试覆盖。
- **内容数据化**：项目/论文元数据在 `app/data/*.json`，pydantic schema 加载即校验；新增 `detail/highlights/tech_stack/category/featured` 字段支撑详情页。
- **Material 3 双主题**：CSS 变量令牌 `[data-theme='dark'|'light']`，采用冷色五级曲面、钴蓝主色与青／梅紫辅助色、24–28px 圆角、低阴影；sans-serif 中英字体栈；Hero 保留独立深色粒子画布；localStorage 持久化。
- **可见性三通道**：IntersectionObserver + scroll/resize 手动矩形计算 + 800ms 轮询兜底。部分嵌入式 WebView 隐藏时既不派发 IO 回调也不产帧（rAF/scroll 全停），轮询保证引擎仍能懒构建；引擎 `start()` 先同步渲染一帧再进 rAF 循环。
- **滚动进场**：`v-reveal` 指令（IO + 3s 定时器兜底），隐藏环境不会让内容隐身。
- **移动端**：≤800px 汉堡导航、单列网格、演示画布 `svh` 自适应、触控目标 ≥44px。
- **GPU 资源纪律**：每个引擎 ES class + `dispose()`（geometry/material/texture 逐个释放 + `forceContextLoss`）；滚出视口即暂停。
- **媒体降级**：`/api/media/manifest` 只返回 `is_file()` 的条目；前端按 id 渲染，缺失即隐藏。油画视频优先使用原管线产物的 WebM 转码副本，缺失时回退原 MP4。gitignore 的本地成果图（DotArtKit outputs、纹样 demos、Revive 视频）只在本机展示，克隆仓库不会出现坏图。
- **安全**：`/media` `/pdf` 目录白名单 + 扩展名校验 + 越界拒绝。

## 测试

```bash
cd Portal/backend && py -m pytest  # Windows Python Launcher（其他环境也可直接 pytest）
# 19 测: 内容结构/项目详情/统计/媒体探测(tmp)/白名单/history fallback
```
