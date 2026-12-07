# Portal — AIforEducation 数字艺术长廊

全仓介绍主页：以线上美术馆的形式展示 AIforEducation 的九个子项目与五篇论文。深色美术馆风、中英双语、单页长滚动；核心是**浏览器内实时交互演示**（Three.js / Canvas）——每个演示除嵌在主页展区内，还有**独立沉浸页** `#/demo/<项目id>`（展区右上角入口进入，hash 路由，单进程部署零配置）——辅以后端直供的本地真实媒体（管线视频、121 帧序列、各项目截图与生成图），本地媒体缺失时对应卡片自动隐藏、不报错。

## 架构

```
Portal/
├── backend/                  FastAPI (端口 8760)
│   ├── app/content.py        9 项目 + 5 论文的中英双语元数据 (唯一事实来源)
│   ├── app/media.py          媒体清单探测: 只返回磁盘上真实存在的文件
│   ├── app/routers.py        /api/projects /api/papers /api/media/manifest
│   │                         /media/* /pdf/* (目录白名单, 防穿越)
│   ├── app/main.py           create_app + dist 静态托管 (单进程交付)
│   └── tests/                pytest + TestClient (12 测, 离线)
├── docs/screenshots/         各演示独立页截图 (demo-<id>.png)
└── frontend/                 Vue 3 + Vite (dev 5175) + Three.js
    └── src/
        ├── composables/      useHashRoute (hash 路由) + useVisible (可见性三通道)
        ├── three/            ThreeDemo 引擎基座 + HeroScene 粒子流场
        │                     + LayeredPaintingDemo (程序化多层视差油画)
        │                     + TerrainDemo (程序化地形沙盘)
        ├── demos/            DotArtDemo (8 流派波点交互生成器)
        │                     + PatternDemo (傅里叶谐波纹样) + NodeGraphDemo (算法节点图)
        └── components/       DemoPage (演示独立页) + DemoView (演示分发)
                              + 各版块 + MediaCard + FrameSeqPlayer (121 帧序列播放器)
```

## 演示与项目的映射

| 项目 | 演示 | 说明 |
|------|------|------|
| DotArtKit | Canvas 交互波点生成器 | 5 流派 × 4 配色可切换, 指针扰动, 深度即半径 |
| OilPaintingStudio | Three.js 多层视差油画 + 真实视频/帧序列 | 视频与 121 帧来自 `bak/OilPaintingRevive` 真实管线产物 |
| ArtRealm3D | Three.js 博物馆墙面 + 画框变体 | 程序化画层, 零图片依赖 (与 ArtRealm3D 同理念) |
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

## 实现要点

- **演示独立页**: hash 路由 (`useHashRoute`), `#/demo/<id>` 渲染 DemoPage 沉浸大画布 (72vh), `#/demo/<id>` 之外的 hash 走主页锚点; 进出独立页自动保存/恢复滚动位置。选 hash 而非 history 路由: 后端 StaticFiles 托管无 history fallback, hash 单进程部署零配置。主页展区与独立页共用 `DemoView` 分发组件, 行为一致。
- **可见性三通道**: IntersectionObserver + scroll/resize 手动矩形计算 + 800ms 轮询兜底。部分嵌入式 WebView 隐藏时既不派发 IO 回调也不产帧 (rAF/scroll 事件全停), 轮询保证引擎仍能懒构建; 引擎 `start()` 先同步渲染一帧再进 rAF 循环。
- **GPU 资源纪律**: 每个引擎 ES class + `dispose()` (逐个释放 geometry/material/texture, `forceContextLoss`); 滚出视口即暂停渲染循环, 同一时刻最多一两个活跃 WebGL 上下文。
- **媒体降级**: `/api/media/manifest` 只返回 `is_file()` 的条目; 前端按 id 渲染, 缺失即隐藏。gitignore 的本地成果图 (DotArtKit outputs、纹样 demos、Revive 视频) 只在本机展示, 克隆仓库不会出现坏图。
- **安全**: `/media` `/pdf` 均为目录白名单 + 扩展名校验 + 越界拒绝 (防目录穿越与源码泄露)。
- **双语**: UI 文案走自研轻量 i18n (localStorage 记忆); 项目/论文正文走后端双语字段。
- **respect `prefers-reduced-motion`**: 检测到时 Three demo 只渲染单帧, CSS 动画关闭。

## 测试

```bash
cd Portal/backend && pytest    # 12 测: 内容结构/媒体探测(tmp 仓库根)/白名单/SPA 托管
```
