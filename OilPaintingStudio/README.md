# OilPaintingStudio — 经典油画动态艺术生成统一项目

整合两个互补的油画动态生成管线 + 三份论文初稿.

## 两条管线

### video — 剧本驱动多镜头短片 (原 OilPaintingVideo)

```
LLM 剧本 → ComfyUI 油画关键帧 → I2V 视频 (LTX/Wan2.2) → ffmpeg 自动剪辑
```

- OpenAI 兼容 LLM 写剧本, 结构化 JSON 输出, 解析失败自动回灌重试 (≤3 轮)
- 4 种风格预设 (印象派/巴洛克/现实主义/浪漫主义), 逐镜头可指定画家
- 双 I2V 模型: LTX-Video (快) / Wan2.2-I2V (高质量), 逐镜头切换
- 9:16 与 16:9 双画幅, ffmpeg 拼接 + BGM 情绪匹配 + 字幕烧录

### revive — 单画物体级 3D 重排 + 视角可控 + 空间关系视频 (Canvas3D-v2)

```
单幅油画 + 手绘线稿 → PaintParse → MonoSplat → SceneGraph3D → SketchComp → ViewCtrl → SpatialFlow → ArtiFlow
```

- **PaintParse** (stage1): YOLO 分割 + Depth Anything V2 单目深度
- **MonoSplat** (stage2): TripoSplat 单图→3DGS + 度量重缩放
- **SketchComp** (stage3): 线稿解析 + 轮廓配准 (IoU+Chamfer) + SD 修复
- **SceneGraph3D** (stage6, v2 新增): 三维场景图构建（节点 + 11 类空间关系边）
- **ViewCtrl** (stage7, v2 新增): 视角可控新视角渲染（manual/orbit/dolly/crane/auto_orbit）
- **SpatialFlow** (stage8, v2 新增): 空间关系可控视频（GNN 编码 + 三路控制 + 一致性校验闭环）
- **ArtiFlow** (stage5): 双 ControlNet (depth 0.85 + HED edge 0.6) + Wan2.2/LTX2.3 视频合成

## 论文初稿 (paper/)

| 目录 | 论文 | 投稿 | 状态 |
|------|------|------|------|
| `paper/Canvas3D/` | Canvas3D-v2: Scene-Graph-Grounded Viewpoint-Controllable Painting Animation | IJCAI'27 | 7 模块, 18pp, 0 overfull, 6 个评测问题 (Q1–Q6), 编译通过 |
| `paper/survey/` | A Survey on Dynamic Video-Style Generation for World-Famous Paintings | (备份) | 早期综述 |
| `paper/InkFlow/` | InkFlow: Dual-Conditioned Video Diffusion for Chinese Ink-Wash | IJCAI'27 | 初稿 |

## 安装

```bash
cd OilPaintingStudio
pip install -e .                  # 核心依赖
pip install -e ".[dev]"           # + pytest (测试)
pip install -e ".[mesh2video]"    # + trimesh/imageio (mesh2video)
pip install -e ".[torch,gs]"      # + torch/plyfile (revive 真实推理)
pip install -e ".[all]"           # 全部
```

## 配置

```bash
cp .env.example .env                  # Video: COMFY_HOST/PORT, LLM_API_KEY, FFMPEG_PATH
cp .env.revive.example .env.revive    # Revive: COMFY_HOST/PORT, YOLO_MODEL_PATH, ...
```

## 使用

### Python API

```python
# Video 管线
from oilpainting_studio.video.cli import cli as video_cli
from oilpainting_studio.video.screenplay.generator import generate_screenplay
from oilpainting_studio.video.pipeline.director import run_pipeline

# Revive 管线
from oilpainting_studio.revive.cli import cli as revive_cli
from oilpainting_studio.revive.pipeline import run_pipeline
from oilpainting_studio.revive.stage1 import run_segmentation, run_depth_estimation
from oilpainting_studio.revive.stage2 import assemble_scene
from oilpainting_studio.revive.stage3 import parse_lineart, reposition_objects
from oilpainting_studio.revive.stage6 import run_stage6          # v2: 场景图
from oilpainting_studio.revive.stage7 import run_stage7          # v2: 视角可控
from oilpainting_studio.revive.stage8 import run_stage8          # v2: 空间关系视频

# 共享
from oilpainting_studio.common.config import load_settings
from oilpainting_studio.common.llm_client import LLMClient
from oilpainting_studio.common.comfy.client import ComfyClient
```

### GUI 工作台 (PaintingStudio)

可视化交互工作站: 分割审校 → TripoSplat 3D 生成 → 场景组装 → 关键帧线稿 → 视频合成。
设计文档见 [docs/paintingstudio_gui_design.md](docs/paintingstudio_gui_design.md)。

```bash
cd gui && npm install && npm run build   # 前端构建 (dist/ 由后端自动托管)
py -m oilpainting_studio.gui.server      # 启动 http://127.0.0.1:8710
```

- 后端: `oilpainting_studio/gui/` (FastAPI + GPU 串行任务队列), 复用 revive stage1–5 算法层
- 前端: `gui/src/` (Vue3 + Three.js 3DGS 视口 + 变换 gizmo + 笔刷/线稿画布)
- 项目目录自包含 (`projects/<名>/`), project.json/scene.json 与 CLI 产物互通

### 桌面论文 Demo (第 6 步页签)

一键三步演示 (语义分割 → 深度 → 3D 点云), **GPU/CPU/MOCK 三档推理自动回退**:
`py -m oilpainting_studio.desktop` 开 pywebview 桌面窗口; `PYSTUDIO_DEMO=web` 为浏览器模式 (:8712)。
设计文档: [docs/paintingstudio_desktop_demo.md](docs/paintingstudio_desktop_demo.md)

## 测试

```bash
pytest tests/ -v                              # 全部测试
pytest tests/test_video_integration.py -v     # Video 集成
pytest tests/test_revive_pipeline.py -v       # Revive 旧管线兼容 (mock)
pytest tests/test_canvas3d_v2.py -v           # Canvas3D-v2 场景图 / 视角 / 关系视频
```

## 目录结构

```
OilPaintingStudio/
├── oilpainting_studio/          # 主包
│   ├── common/                  # 共享: config / llm_client / comfy / utils
│   ├── video/                   # 剧本→关键帧→I2V→剪辑
│   └── revive/                  # 单画→Canvas3D / Canvas3D-v2 7 模块
├── docs/
│   ├── 设计文档.md               # 整合项目设计文档 (核心)
│   ├── comfyui_http_api.md
│   ├── revive_design.md
│   └── mesh2video/
├── paper/                       # 三份论文初稿
│   ├── Canvas3D/  survey/  InkFlow/
├── tests/                       # video / revive / Canvas3D-v2 测试
├── config/  workflows/  assets/  images/  output/
├── scripts/                     # 迁移脚本 (migrate_imports / fix_nested_imports)
├── README.md  pyproject.toml  requirements.txt
```

## 来源

整合自两个前身项目:
- `OilPaintingVideo/` (2026-10-08) — LLM 剧本 + ComfyUI + I2V + ffmpeg, 32 测试
- `OilPaintingRevive/` (2026-10-11) — 4 模块 Canvas3D (PaintParse/MonoSplat/SketchComp/ArtiFlow), 20 测试

详细映射见 [设计文档 §6](docs/设计文档.md).

## 文档

- **项目文档** (基于代码与论文实际内容编写, 含已知问题): [`docs/项目文档.md`](docs/项目文档.md)
- **整合设计文档** (架构与迁移记录): [`docs/设计文档.md`](docs/设计文档.md)
- **ComfyUI HTTP API**: [`docs/comfyui_http_api.md`](docs/comfyui_http_api.md)
- **Revive 原始设计**: [`docs/revive_design.md`](docs/revive_design.md)
- **Canvas3D-v2 论文**: [`paper/Canvas3D/main_v2.pdf`](paper/Canvas3D/main_v2.pdf)（18pp, 0 overfull；若 `main.pdf` 被占用，关闭阅读器后 `cp main_v2.pdf main.pdf`）
- **Canvas3D-v2 设计文档**: [`docs/canvas3d_v2_design.md`](docs/canvas3d_v2_design.md)（SceneGraph3D + ViewCtrl + SpatialFlow 三新模块设计）
