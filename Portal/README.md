# Artilus — AI for Art and Education Portal (v2)

全仓介绍站点：以线上美术馆的形式展示 AIforEducation 的九个子项目与五篇论文。v2 用仓库标准前后端框架重建：**Vue Router (history 模式) + Pinia + vue-i18n + axios + FastAPI 分层 (routers/services/schemas)**，多页面站点结构，明暗双主题，四语言适配（中/英/德/阿 RTL）。核心是**浏览器内实时交互演示**（Three.js / Canvas），加上后端直供的本地真实媒体（管线视频、121 帧序列、各项目截图与生成图）与可实际操作的艺术体验、交易和创变工具，缺失时对应卡片自动隐藏、不报错。

## 页面结构

| 路由 | 内容 |
|------|------|
| `/` | 首页：Artilus 油画字标 Hero + 三段艺术体验 + 策展作品 + 学习/商业化入口 + **图生视频实验台 (Motion Lab)** |
| `/experience/gallery` | 三维美术馆漫游：21 幅馆藏 + 6 章导览 + 观察问答 + **入驻展位作品挂载与购买入口** |
| `/experience/scan` | **高清扫描观察展**：7 幅作品深缩放浏览器、21 个热点、3× 细节增强裁切 + 艺术教育导览 |
| `/experience/reimagine` `/experience/animation` | 名画三维画境 / 镜头叙事（原有策展演示保留） |
| `/experience/studio` | **创变工坊**：3D 浮雕 GLB、9:16 短视频 WebM、六类艺术周边样机、发布中心与社交分享记录 |
| `/experience/market` | **展位租赁与作品交易**：3D 选位、上传作品、沙盒付租上架、下单、卖家发货、买家确认收货 |
| `/projects` | 项目目录：九卡网格 + 类别筛选 (艺术创作/教学/平台) |
| `/project/:id` | **每项目独立详情页**：长文介绍 + 亮点 + 技术栈 + 相关论文 + 演示 + 管线媒体 |
| `/demo/:id` | 演示独立页：72svh 沉浸大画布 + 语言切换（DotArtKit 含三标签在线实验台） |
| `/showcase` | 灵感展廊：16 个精选外部 AI × Three.js 实验（生成/感知/可视化/AI 写码/生态五类筛选，双语卡片外链） |
| `/papers` `/about` | 论文列表 / 仓库统计 + 快速开始 |

## 架构

```
Portal/
├── backend/                     FastAPI (端口 8760)
│   ├── app/data/*.json          项目/论文/展厅/展位/扫描数据 (改内容不碰代码)
│   ├── app/schemas.py           项目/论文响应模型; artilus_schema.py 生成契约; schemas_market.py 交易契约
│   ├── app/services/            content / media / artilus / artilus_proxy / market (SQLite 交易与发布)
│   │   ├── video_providers.py   图生视频引擎适配: Seedance (Ark) + ComfyUI
│   │   ├── video_jobs.py        任务校验/落盘/提交/轮询与超时
│   │   ├── dotart.py            波点生成通道: DotArtKit 懒加载/能力探测/同步生成落盘
│   │   └── video_templates/     内置 LTX / Wan 图生视频 API 工作流模板
│   ├── app/routers/             health / content / media / artilus (含 scan-exhibits) / market / video / dotart
│   ├── app/main.py              create_app + SPA history fallback
│   └── tests/                   pytest + TestClient (内容/媒体/artilus/交易状态机/图生视频/波点生成)
├── scripts/artilus/             Blender 场景、内容导出、**build_scan_assets.py** 细节裁切生成
├── docs/screenshots/            v1 演示页截图 + v2/ 全路由截图 (双主题)
└── frontend/                    Vue 3 + Vite (dev 5175)
    └── src/
        ├── router/              createWebHistory 路由 (含 /experience/scan|studio|market)
        ├── stores/              pinia: content (全站数据) + ui (主题) + market (账户/展位/作品)
        ├── api/                 API 客户端 (含 market.js 交易/扫描/发布, video/dotart)
        ├── i18n.js              vue-i18n 四语言 (zh/en/de/ar, localStorage 优先), v1 兼容导出
        ├── styles/              tokens.css Material 3 双主题令牌 + base.css 版式 + demos.css 演示工具条
        ├── three/               MuseumScene (含展位与入驻作品挂载) / ReliefScene (明度浮雕 GLB) + 原有引擎
        ├── demos/               ★ 原有演示 + DotArtDemo + DemoDotSculpt + SocialVideoMaker (9:16 WebM) + MerchMockup (六类样机)
        ├── components/          VideoMotionLab (首页图生视频实验台) + DotArtCloudPanel (波点高清) + 导航/卡片/媒体组件
        ├── composables/         useVisible 可见性三通道
        └── views/experience/    Gallery / Scan / Reimagine / Animation / Studio / Market
```

## 商业化应用点

原有「观察—探索—再创作」技术路线保持不变，新增三块可实际走通的应用：

### 1. 展位租赁与作品交易 (`/experience/market`)
- **真实三维展位**：`market.json` 定义 8 个不与馆藏冲突的展厅墙面展位（坐标/朝向/尺寸/日租金），`MuseumScene` 渲染空展位金框标记、已租作品画框与作品铭牌，支持 3D 点选与聚焦。
- **完整流程**：注册/登录 → 选位 → 上传作品图（服务端校验 MIME、魔数与 6 MB 上限）→ 生成租金订单 → 沙盒支付 → 上架三维展厅与画廊「本期入驻」→ 买家下单并填收货信息 → 支付 → 卖家填写物流公司与运单号 → 买家确认收货；支持撤回与取消（已付款取消后恢复在售）。
- **并发与超时**：SQLite 部分唯一索引防并发重复占位/重复下单；待支付展位与订单 30 分钟 TTL 自动取消并释放。
- **诚实边界**：支付为**模拟沙盒**（订单记录 `sandbox_*` 编号，不产生真实扣款），不连接支付机构；状态机与权限全部在服务端校验。

### 2. 高清扫描观察展 (`/experience/scan`)
- 7 幅馆藏图像的深缩放浏览器（拖拽、滚轮、按钮、键盘、双击），每幅 3 个热点可聚焦放大并查看 3× Lanczos + 轻度锐化细节裁切。
- 配套**艺术教育导览**：四步读画法、作品概览、观察要点、思考问题、术语表、观察任务与授权说明；`scan.json` 与 `public/artilus/scans/*.jpg` 由 `scripts/artilus/build_scan_assets.py` 生成。
- **诚实边界**：明确标注本地原始像素与增强方式，不把 3× 数字放大冒充馆藏显微扫描。

### 3. 创变工坊 (`/experience/studio`)
- **三维浮雕**：Canvas 采样画面明度驱动 `PlaneGeometry` 顶点位移，Three.js 实时预览；`GLTFExporter` 导出真实 **GLB**（含纹理与画框）。
- **9:16 短视频**：4 种模板（缓慢推近/笔触揭示/分屏律动/色光浮动），Canvas 实时预览 + `MediaRecorder` 录成 **WebM**，可导出封面 PNG；可选接入既有 `scene-plans` 多模态脚本（未配置时诚实回退本地分镜）。
- **艺术周边**：海报、帆布托特包、T 恤、手机壳、马克杯、明信片六类 1200×1200 PNG 样机，附规格与建议零售价。
- **发布中心**：自动生成双语发布文案与话题标签，提供小红书/抖音/视频号/B 站/Instagram/YouTube Shorts/X 创作中心入口；支持复制文案、Web Share 系统分享、下载文件，并把实际执行的动作记入发布审计。**不会宣称代替平台自动发帖**。

### 交易与发布 API 摘要 (`/api/market`, `/api/artilus/scan-exhibits`)
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/market/slots` `/gallery` | 展位可用状态 / 在展作品 |
| POST | `/api/market/auth/register` `/auth/login` | 账户注册 / 登录（PBKDF2 密码哈希 + Bearer token） |
| GET | `/api/market/me` `/me/installations` `/me/orders` | 当前账户、我的展位与订单 |
| POST | `/api/market/installations` | 创建展位作品 + 租金订单（校验图片魔数/类型/大小） |
| POST | `/api/market/rent-orders/{id}/pay` | 沙盒支付租金并上架 |
| POST | `/api/market/installations/{id}/withdraw` | 撤回作品（释放展位） |
| POST | `/api/market/orders` `/orders/{id}/pay\|ship\|deliver\|cancel` | 下单、支付、发货、收货、取消状态机 |
| POST/GET | `/api/market/derivatives` | 保存 / 浏览再创作作品与资产（GLB/PNG/WebM） |
| POST | `/api/market/derivatives/{id}/publications` | 记录复制/系统分享/打开平台/下载等发布动作 |
| GET | `/api/market/uploads/{filename}` | 严格文件名白名单的本地资产直供 |
| GET | `/api/artilus/scan-exhibits` | 高清扫描展品、热点与教育内容 |

持久化：本地 SQLite (`backend/app/data/platform.db`，可用 `PORTAL_DB_PATH` 覆盖) + 上传目录 (`PORTAL_UPLOAD_DIR`，默认 `backend/app/data/uploads/`，已 gitignore)。无新增第三方运行时依赖（仅标准库 `sqlite3` 与既有 FastAPI/pydantic）。

## 图生视频实验台（首页 Motion Lab）

首页提供图片 → 视频生成界面：上传/拖拽图片（或选用仓库共享名画）、填写运动提示词、切换引擎与参数（模型/时长/画幅/分辨率）、等待轮询、播放与下载成品，并展示最近生成记录（刷新后可恢复）。引擎未配置时界面照常显示，并明确标注离线原因，不伪造生成结果。

### 引擎配置（环境变量）

| 变量 | 说明 | 默认 |
|------|------|------|
| `PORTAL_SEEDANCE_API_KEY` / `ARK_API_KEY` | 火山方舟 API Key（两者任一即可） | — |
| `PORTAL_SEEDANCE_BASE_URL` | Ark API 基础地址 | `https://ark.cn-beijing.volces.com/api/v3` |
| `PORTAL_SEEDANCE_MODEL` | 默认 Seedance 模型 ID | `doubao-seedance-2-6-261215` |
| `PORTAL_SEEDANCE_MODELS` | 可选模型列表（逗号分隔，覆盖预设列表） | 2.6 / 2.5 / 2.0 预设 |
| `PORTAL_COMFYUI_URL` | 本地 ComfyUI 地址 | `http://127.0.0.1:8188` |
| `PORTAL_COMFYUI_MODEL` | 默认工作流模板 | `ltx_i2v`（另有 `wan_i2v` / `custom`） |
| `PORTAL_COMFYUI_WORKFLOW_FILE` | 自定义 API 格式工作流 JSON 路径 | — |
| `PORTAL_VIDEO_OUT_DIR` | 输入图、成品视频与任务 JSON 落盘目录（已 gitignore） | `Portal/backend/generated/video` |
| `PORTAL_VIDEO_TIMEOUT` | 单任务最长等待秒数 | `1800` |

- **Seedance**：调用 Ark 异步任务接口 `POST /contents/generations/tasks`（图片以 data URL 作为 `first_frame` 传入，2.6/2.5 首帧任务画幅自动使用 `adaptive`），轮询 `GET /contents/generations/tasks/{id}`，成功后下载 `content.video_url` 到本地。
- **ComfyUI**：复用 `OilPaintingStudio` 的 i2v 思路，内置 `ltx_i2v`（LTXVLoader/LTXVSampler）与 `wan_i2v`（WanVideoLoader/WanVideoSampler）两个 API 格式模板（需要对应节点包与模型权重、`VHS_VideoCombine`）。调用 `/upload/image` → `/prompt` → `/history/{id}` → `/view`；本地探测绕过系统代理（`trust_env=False`）。
- **自定义 ComfyUI 工作流**：在 API 格式 JSON 中可使用占位符 `{{IMAGE}}`、`{{PROMPT}}`、`{{NEGATIVE_PROMPT}}`、`{{SEED}}`、`{{WIDTH}}`、`{{HEIGHT}}`、`{{NUM_FRAMES}}`、`{{FPS}}`；`_comment` 等下划线键会被剥离；完成时自动从 outputs 里选取视频产物。
- **任务持久化**：每个任务一个 `<id>.json` + 输入图 + 成品视频；前端轮询 `GET /api/video/jobs/{id}` 时后端按需向引擎查询一次并更新状态，进程重启后可继续查询/下载已生成结果。

### API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/video/providers` | 引擎列表、可用性、离线原因与可选参数 |
| POST | `/api/video/generate` | JSON：`provider`、`image`(data URL)、`prompt`、`model`、`duration`、`ratio`、`resolution` → 创建任务 |
| GET | `/api/video/jobs?limit=12` | 最近任务列表 |
| GET | `/api/video/jobs/{id}` | 查询任务（触发一次引擎轮询；成功时下载成品） |
| GET | `/api/video/jobs/{id}/video` | 成品视频（支持 Range） |
| GET | `/api/video/jobs/{id}/input` | 输入图预览（也用作视频 poster） |

## 波点艺术实验台（DotArtKit Lab）

DotArtKit 演示页（`/demo/dotartkit`）为三标签实验台：**2D 画布**（浏览器内 5 流派 × 4 配色实时生成，四语言配色名）、**3D 雕塑**（Three.js 四模式：2.5D 浮雕 / 球面 Fibonacci 叶序 / 体波点云 / 无限镜屋，拖拽环绕 + 指针射线扰动）、**高清生成**（上传图片 → 后端真跑 DotArtKit → 展示/下载 PNG，含最近生成历史）。

后端把兄弟目录 `DotArtKit/` 懒加载为算法引擎（平台启动零依赖）：能力探测报告各流派可用性与缺依赖原因，参数走白名单校验（越界截断、未知键 400），生成经 `asyncio.to_thread` 防阻塞，任务 JSON + 输入图 + 成品落盘（重启不丢）。`kusama_depth` 需 ultralytics + YOLO26 权重（`conda activate polkadot-art` 启动后端即可点亮），缺依赖时前端自动隐藏该流派并显示原因。

### 引擎配置（环境变量）

| 变量 | 说明 | 默认 |
|------|------|------|
| `PORTAL_DOTARTKIT_PATH` | DotArtKit 包目录 | `<repo>/DotArtKit` |
| `PORTAL_DOTART_DEVICE` | `kusama_depth` 推理设备（ultralytics 设备串） | `0` |
| `PORTAL_DOTART_OUT_DIR` | 任务 JSON / 输入图 / 成品落盘目录（已 gitignore） | `Portal/backend/generated/dotart` |

### API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/dotart/status` | 引擎可用性、7 流派可用性与离线原因、双色板列表 |
| POST | `/api/dotart/generate` | JSON：`image`(data URL ≤30MB)、`mode`、`options`(白名单参数) → 同步生成并返回任务 |
| GET | `/api/dotart/jobs?limit=12` | 最近生成记录 |
| GET | `/api/dotart/jobs/{id}/image` | 成品 PNG |
| GET | `/api/dotart/jobs/{id}/input` | 输入图预览 |

## 演示与项目的映射

| 项目 | 演示 | 说明 |
|------|------|------|
| DotArtKit | **三标签在线实验台**: 2D Canvas 波点 / 3D 波点雕塑 / 云端高清生成 | 2D: 5 流派 × 4 配色; 3D: 浮雕/球面叶序/体波点云/无限镜屋, 拖拽环绕 + 指针扰动; 云端: 上传图片 → 后端真跑 DotArtKit 7 流派 → 下载 PNG |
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

URL 参数支持 `?theme=light|dark` 与 `?lang=zh|en|de|ar`（分享指定外观的链接）。

## 实现要点

- **SPA history fallback**（仓库首例）：vue-router history 模式的深链接（`/project/x`、`/experience/gallery`）直刷由后端 catch-all 回 `index.html`；`/api|/media|/pdf|/assets|/artilus` 前缀与静态文件请求保持自身 404 语义，专项测试覆盖。
- **内容数据化**：项目/论文元数据在 `app/data/*.json`，pydantic schema 加载即校验；新增 `detail/highlights/tech_stack/category/featured` 字段支撑详情页。
- **Material 3 双主题**：CSS 变量令牌 `[data-theme='dark'|'light']`，采用冷色五级曲面、钴蓝主色与青／梅紫辅助色、24–28px 圆角、低阴影；sans-serif 中英字体栈；Hero 保留独立深色粒子画布；localStorage 持久化。
- **四语言 + RTL**：`locale.js` 统一 zh/en/de/ar 与 `dir`；内容字段用 `localized()` 取 `field_locale`，界面文案在 `i18n.js` 四语言消息表中。
- **可见性三通道**：IntersectionObserver + scroll/resize 手动矩形计算 + 800ms 轮询兜底。部分嵌入式 WebView 隐藏时既不派发 IO 回调也不产帧（rAF/scroll 全停），轮询保证引擎仍能懒构建；引擎 `start()` 先同步渲染一帧再进 rAF 循环。
- **滚动进场**：`v-reveal` 指令（IO + 3s 定时器兜底），隐藏环境不会让内容隐身。
- **移动端**：≤800px 汉堡导航、单列网格、演示画布 `svh` 自适应、触控目标 ≥44px。
- **GPU 资源纪律**：每个引擎 ES class + `dispose()`（geometry/material/texture 逐个释放 + `forceContextLoss`）；滚出视口即暂停。
- **媒体降级**：`/api/media/manifest` 只返回 `is_file()` 的条目；前端按 id 渲染，缺失即隐藏。油画视频优先使用原管线产物的 WebM 转码副本，缺失时回退原 MP4。gitignore 的本地成果图（DotArtKit outputs、纹样 demos、Revive 视频）只在本机展示，克隆仓库不会出现坏图。
- **安全**：`/media` `/pdf` 目录白名单 + 扩展名校验 + 越界拒绝；图生视频仅接受 png/jpeg/webp data URL（≤30 MB），任务 ID 严格校验，产物仅从视频输出目录直供；市场上传校验 MIME/魔数/大小，沙盒支付不接真实支付机构。

## 测试

```bash
cd Portal/backend && py -m pytest          # 内容/媒体/artilus/交易状态机/上传边界/扫描资产/图生视频/波点生成
cd Portal/frontend && npm test             # helpers + 市场 store/展位适配 + 创变工坊
cd Portal/frontend && npm run build
# 端到端 (需先构建并启动后端; 可用 ARTILUS_URL 指向测试端口):
#   cd Portal/backend && uvicorn app.main:app --port 8760
#   cd Portal/frontend && npx playwright test tests/e2e/commerce.spec.js
# 4 项: 首页/扫描缩放热点; 展位租赁→购买→发货→收货; GLB/PNG/WebM 生成与发布记录; 移动端无横向溢出
```

端到端测试建议使用独立数据目录，避免污染本地数据：
`PORTAL_DB_PATH=... PORTAL_UPLOAD_DIR=... uvicorn app.main:app --port 8760`。
