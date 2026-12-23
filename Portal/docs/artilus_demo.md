# Artilus — 创业比赛演示与开发说明

**品牌主张：Art inspires learning · 艺术启迪，螺旋生长。**

Artilus 将艺术观察、三维探索和再创作串成一条学习旅程：

> 漫游画廊 → 走进名画并探索延展空间 → 让油画世界动起来

本说明覆盖本地 demo、真实模型配置、素材重建、测试和公开传播前的注意事项。

## 1. 三个可直接体验的工作台

- [首页](http://127.0.0.1:8760/) — Artilus 品牌入口。
- [01 漫游展厅](http://127.0.0.1:8760/experience/gallery) — 原创 Blender 美术馆、7 幅作品、六章《星月夜》导览和观察题。
- [02 名画再创作](http://127.0.0.1:8760/experience/reimagine) — 原作对照、三维画境、画外延展、视角和曝光预设。
- [03 油画世界](http://127.0.0.1:8760/experience/animation) — 实际渲染动画与同源 Three.js 场景切换，支持镜头与时间轴操作。

### 比赛现场建议

1. 首页介绍“从观看一幅画，到走进一个世界”。
2. 在展厅点击《星月夜》，或按 `WASD / 方向键` 移动、拖动环视；开启“六章艺术导览”并推进、暂停。
3. 使用“回到展厅入口”恢复作品目录，再选择另一幅作品。可以直接点击画面中的作品聚焦。
4. 在“名画再创作”切换“原作 / 三维画境 / 画外世界”，选择丝柏、村落、星空等策展视角。
5. 在“油画世界”播放并暂停实际 8 秒动画，切换“实时交互场景”，展示同源操作，再下载真实文件。
6. 手机访问时使用画面左下角的触屏方向按钮；主要功能同时有页面按钮，不必依赖指针锁定。

**推荐先完成默认“策展演示”再切换到“真实生成”。** 两者在 UI 中分开显示，不用演示素材冒充现场模型生成。

## 2. 直接启动（不调用任何外部模型）

从仓库根目录执行（当前机器使用 Git Bash / 本机 Python launcher）：

```bash
cd /d/Code/AIforEducation

# 若尚未安装后端依赖
py -X utf8 -m pip install -r Portal/backend/requirements.txt

# 安装依赖并构建可直接由 FastAPI 托管的前端
npm --prefix Portal/frontend install
npm --prefix Portal/frontend run build

cd Portal/backend
py -X utf8 -m uvicorn app.main:app --host 127.0.0.1 --port 8760
```

打开 http://127.0.0.1:8760 。修改前端源码后，需再次运行 `npm --prefix Portal/frontend run build`。

开发模式可另开 `npm --prefix Portal/frontend run dev`，使用 http://127.0.0.1:5175 ；`/api` 会代理到 `8760`。本机产生 `.glb`、动画或 PPT 还需要 Blender 与 FFmpeg；只浏览默认 demo 不需要运行 Blender。

**当前交付是本地 demo，未部署公网，未自动发布任何图片或 API 密钥。** 对外发布需另行完成部署、权限与素材权利检查。

## 3. 默认可验证的真实文件

- GLB：`Portal/frontend/public/artilus/assets/gallery.glb`、`world.glb`。
- Blender 源文件：`Portal/assets/artilus/museum.blend`、`starry-world.blend`，**均内嵌 7 张图片，0 缺失**。
- 真实视频：`starry-world.mp4`（H.264）与 `starry-world.webm`（VP9），**8 秒 / 12 fps / 960×540**。WebM 用于浏览器播放，MP4 供下载。
- 正式海报与关键帧：`gallery-poster.png`、`world-poster.png`、`world-village.png`、`world-sky.png`、`world-expanded.png`。

下载入口已经嵌在工作台中。视频与交互场景来自同一份 Blender 源文件，而不是从其他项目借来的占位 MP4。

两个 Blender 影子子类规范：
- 展厅是**原创的美术馆风格场景**，不是卢浮宫精确测绘。
- 画境是**策展式三维再创作**，不是 TripoSplat 或照片级三维重建，延展空间不是数学上的无限场景。
- 目前只有《星月夜》具备完整六章导览；其他作品有作品信息和观察任务。

## 4. 真实生成：场景策划与 Blender 结果

OilPaintingStudio 已在 `8710`、`8712` 开放 `/api/artilus/*`。Portal 只向**本机**该服务转发经过校验的请求；不会把密钥交给浏览器。

### 服务配置

1. 在 `OilPaintingStudio/.env` 中配置，不要覆盖现有密钥：
   - `LLM_API_KEY` — 已有服务商对应密钥。
   - `LLM_BASE_URL` — OpenAI 兼容聊天完成接口地址。
   - `LLM_MODEL` — **必须支持多模态 `image_url` 输入**。
   - `ARTILUS_BLENDER_PATH` — 可选；不配置时从 PATH 搜寻 Blender。
   - `ARTILUS_OUTPUT_DIR=output/artilus` — 通用生成任务的隔离输出目录。
2. 在 Portal 目录对应的 shell 环境中设置：
   - `ARTILUS_GENERATION_URL=http://127.0.0.1:8712`
   - `ARTILUS_MULTIMODAL=1`（已确认多模态 API 与模型可用后，才设置此预检标记）。
3. 从 `OilPaintingStudio` 目录启动：
   ```bash
   PYSTUDIO_DEMO=web py -X utf8 -m oilpainting_studio.desktop
   ```
   使用 http://127.0.0.1:8712 的工作台。安装新环境时按子项目说明安装依赖；纯渲染还需要 mesh2video 相关依赖。

点击页面“真实生成”，选择 PNG/JPG（**最大 8 MiB**），可选填写教学意图，再提交。“同时生成可下载的 Blender 场景”启用 `generate_glb`。返回的实际结构化 SceneSpec 和 GLB 可同步下载。

**用户点提交后，才会把图片传给服务端已配置的模型平台。** 不上传已有页面图像、不自动调用付费模型、也不在测试中向真实模型发送数据。

通用 GLB 是模型策划 + Blender 构筑的**通用再创作，需艺术精修**，与原画策展级场景的效果、保真度不同。无效模型 JSON 返回错误，不保存原始无效输出；失败不会用策展素材补上。

### 视频生成另需独立配置

Portal 与 OilPaintingStudio 的配置需要实例匹配：

- OilPaintingStudio：`ARTILUS_ALLOW_VIDEO=1`，并提供实际存在的 `ARTILUS_CURATED_GLTF=...world.glb`。
- Portal：`ARTILUS_VIDEO_ENABLED=1`（仅在 ComfyUI 与所需节点、权重完成预检后设置）。
- ComfyUI 仅支持 `COMFY_HOST=127.0.0.1`（或 localhost / `::1`），默认端口 `8188`。

如果只想校验纯渲染工件，可请求：

```json
{
  "scene_id": "starry-night",
  "route": "render-only"
}
```

向 Portal `POST /api/artilus/animations` 提交。返回的真实 guide MP4 会在 `X-Artilus-Result` 标注 **没有 ComfyUI 或 AI 风格化**。

`wan` / `ltx` 路径运行真实 ComfyUI；**当前没有向真实 Wan/LTX 模型提交过生产视频**，不能把这些配置接口描述成已经验证的风格化成片。模型不可达、缺少节点或缺少权重时返回明确错误。

### 接口边界

- `GET /api/artilus/capabilities` — 场景策划与视频状态分开返回。“已声明就绪”不等于实际推理已经成功。
- `POST /api/artilus/scene-plans` — 策展 ID 或内联图片；真实响应为 `multimodal-live` 与校验后的 `spec`。
- `GET /api/artilus/artifacts/{uuid}/{filename}` — 只允许规范 UUID 与 `scene.glb`、`animation.mp4`、`guide.mp4`。
- `POST /api/artilus/animations` — `{scene_id, route}`；拒绝任意外部服务地址与任意文件系统路径。

## 5. 可复现的资产生产

从仓库**外部的工作目录**执行生产脚本（当前工具只读取来源图像，不读取来源目录作为 Python 包）：

```bash
cd /d/Code/AIforEducation
py -X utf8 Portal/scripts/artilus/generate_assets.py --repo D:/Code/AIforEducation
```

该命令生成策展数据、两个 Blender 场景、GLB、海报、动画、MP4/WebM，并检查 GLB 与视频容器。默认不调用模型服务。

已有源文件需要重新打包贴图时：

```bash
blender -b --python-exit-code 1 --python Portal/scripts/artilus/pack_sources.py -- Portal/assets/artilus/museum.blend
blender -b --python-exit-code 1 --python Portal/scripts/artilus/pack_sources.py -- Portal/assets/artilus/starry-world.blend
```

校验现有文件而不是重新渲染：

```bash
py -X utf8 Portal/scripts/artilus/generate_assets.py --repo D:/Code/AIforEducation --verify-only
```

## 6. 测试与视觉验收

当前相关验证：

| 范围 | 命令 | 当前结果 |
|---|---|---|
| Portal API、媒体、生成代理 | `cd Portal/backend && py -X utf8 -m pytest tests/ -q` | **31 passed** |
| 前端控制与状态机 | `npm --prefix Portal/frontend run test` | **7 passed** |
| 三项体验与手机布局 | `npm --prefix Portal/frontend run test:e2e` | **4 passed** |
| OilPaintingStudio Artilus 专项 | `cd OilPaintingStudio && py -X utf8 -m pytest tests/test_artilus_live.py -q` | **12 passed** |

浏览器测试覆盖导览推进/暂停/返回目录、作品选择、原作对照、星空视角、真实 GLB/Blender 下载头、视频实际播放与暂停，以及 390px 移动端无横向溢出。HTTP mock 不意味着线上模型已验证。

前端测试只匹配 `tests/unit/**/*.test.js`，与 `tests/e2e/` 的 Playwright 分开，避免两组 runner 互相收集。

## 7. 比赛 PPT

- [可编辑的 Artilus_Startup_Competition.pptx](../competition/Artilus_Startup_Competition.pptx)
- [同步导出的 Artilus_Startup_Competition.pdf](../competition/Artilus_Startup_Competition.pdf)
- 生成脚本：`Portal/competition/scripts/build_pitch.mjs`。
- 真实页面截图：`Portal/competition/assets/screenshots/`。

14 页、16:9、约 8–10 分钟。包含每页中文演讲备注；没有虚构用户量、学习提升比、收入、签约学校或外部合作。

修改后：

```bash
npm --prefix Portal/competition run build:deck
npm --prefix Portal/competition run test:deck
```

`test:deck` 核验页数、备注、实际图片、文本边界、占位符及最小字体。视觉验收使用 LibreOffice `26.8.1.1` 与 Poppler 渲染；交付 PDF 已逐页检查。

**Logo 由 `Artilus/brand/` 读取。若另一进程更新品牌，只复制所需静态文件，不覆盖其源设计文件。**

## 8. 对外提交前仍需确认

1. **素材权利：** 原作年代与作品内容可以公开讨论，但本地数字图片的摄影、复制与商业复用权并非自动等同于原作公共领域。当前文件记录为 `original_public_domain_digital_source_pending`。正式公开或商业比赛前应补充官方博物馆/开放许可来源、署名和下载证明；不要把未核验的数字复制件标为 CC0。
2. **模型效果：** 真实 Wan/LTX 没有生产成片验证，不能把配置入口当成线上实测。通用 GLB 的构图与原画保真度也应独立评审。
3. **部署安全：** 上传、生成、导出和下载接口是本机创作工作台设计，不应原样无认证暴露公网。部署需补鉴权、速率限制、容量、日志策略与文件权限。
4. **品牌与课程：** Artilus 的商标/域名清查、真实课堂观察问卷和教师共创尚未完成。比赛稿中的应用设想和商业计划明显标记为待验证，不写成既有客户成果。
