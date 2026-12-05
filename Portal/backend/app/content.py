"""全仓内容元数据: 9 个子项目 + 5 篇论文 (中英双语, 唯一事实来源)。

字段约定:
  demo ∈ {dotart, layers, terrain, pattern, nodegraph, slideshow, gallery}
  gallery 型项目的展示图片由 media.py 探测, 缺失时前端隐藏。
"""
from __future__ import annotations

PROJECTS: list[dict] = [
    {
        "id": "dotartkit",
        "name_zh": "DotArtKit · 波点艺术",
        "name_en": "DotArtKit",
        "tagline_zh": "八种流派算法统一的波点艺术生成与再编辑工具包",
        "tagline_en": "A unified toolkit for dot-art generation and re-editing across eight schools",
        "desc_zh": (
            "以“算子分层”架构统一点彩派互补抖动、Ben-Day 网点、欧普 Vega 鼓胀、"
            "Secord 点绘、Vogel 黄金叶序、草间弥生双峰波点等 8 种流派；"
            "支持 YOLO 深度/语义感知的“深度即半径”映射与可学习半径模型，"
            "并配有 10 映射 × 6 特征通道共 60 种组合的桌面再编辑器。"
        ),
        "desc_en": (
            "A layered-operator architecture unifying eight dot-art schools — Seurat-style "
            "complementary dithering, Ben-Day halftone, Vasarely bulge, Secord WCVT stippling, "
            "Vogel golden-angle phyllotaxis and Kusama bimodal polka — with depth-as-radius "
            "mapping (YOLO depth/semantics), learnable radius models, and a desktop editor "
            "exposing 10 remap functions x 6 feature channels."
        ),
        "accent": "#e8b04b",
        "demo": "dotart",
        "repo_path": "DotArtKit/",
        "keywords_zh": ["点彩派", "草间弥生", "WCVT 点绘", "可学习映射"],
        "keywords_en": ["Seurat", "Kusama", "WCVT stipple", "learnable mapping"],
    },
    {
        "id": "oilpaintingstudio",
        "name_zh": "OilPaintingStudio · 油画动态化",
        "name_en": "OilPaintingStudio",
        "tagline_zh": "让经典油画“动起来”的完整管线与三维工作站",
        "tagline_en": "Full pipelines and a 3D workstation that bring classical paintings to life",
        "desc_zh": (
            "两条核心管线：LLM 剧本 → ComfyUI 油画关键帧 → I2V 短片的视频生成管线；"
            "以及 Canvas3D——单幅画作经 YOLO 分割与 3DGS 三维化、线稿重排、扩散合成动态视频。"
            "配套 FastAPI+Vue3 三维编辑工作站与桌面论文 Demo。"
        ),
        "desc_en": (
            "Two core pipelines: an LLM-screenplay pipeline (ComfyUI oil-painting keyframes to "
            "I2V short films), and Canvas3D — lifting a single painting through YOLO segmentation "
            "and 3DGS, re-composing line art, and synthesizing dynamic video with diffusion. "
            "Ships with a FastAPI+Vue3 editing workstation and a desktop demo."
        ),
        "accent": "#d97b3f",
        "demo": "layers",
        "demo_preset": "oil",
        "repo_path": "OilPaintingStudio/",
        "keywords_zh": ["3DGS 三维化", "LLM 剧本", "ControlNet", "I2V 视频"],
        "keywords_en": ["3DGS lifting", "LLM screenplay", "ControlNet", "I2V video"],
    },
    {
        "id": "oilpaintingplatform",
        "name_zh": "OilPaintingPlatform · 油画教学平台",
        "name_en": "OilPaintingPlatform",
        "tagline_zh": "AI 文生图驱动的油画教学网站",
        "tagline_en": "An AI text-to-image powered platform for oil-painting education",
        "desc_zh": (
            "前后端分离的油画教学网站：12 种艺术风格、28 个提示词模板、6 个视觉大模型接入"
            "（含免费 Provider）、教学文章与画廊；内置 Mock Provider，零密钥即可完整演示。"
        ),
        "desc_en": (
            "A FastAPI+Vue3 teaching platform with 12 art styles, 28 prompt templates and 6 "
            "vision-model providers (including a free one), plus tutorials and a gallery. "
            "A built-in mock provider makes the full flow demoable without any API key."
        ),
        "accent": "#c2586b",
        "demo": "gallery",
        "repo_path": "OilPaintingPlatform/",
        "keywords_zh": ["多模型接入", "提示词工程", "画廊"],
        "keywords_en": ["multi-provider", "prompt engineering", "gallery"],
    },
    {
        "id": "artrealm3d",
        "name_zh": "艺境 · 名画三维沉浸",
        "name_en": "ArtRealm3D",
        "tagline_zh": "把名画解构成可漫游的多层三维空间",
        "tagline_en": "Deconstructing masterpieces into explorable layered 3D spaces",
        "desc_zh": (
            "《星月夜》《神奈川冲浪里》《戴珍珠耳环的少女》被解构为多层三维画层："
            "章节式镜头导览、程序化渲染（零图片依赖）、随堂测验构成完整教学闭环。"
        ),
        "desc_en": (
            "The Starry Night, The Great Wave and Girl with a Pearl Earring are deconstructed "
            "into layered 3D paintings, with chapter-based camera tours, fully procedural "
            "rendering (zero image dependency) and an in-app quiz loop."
        ),
        "accent": "#4ecdc4",
        "demo": "layers",
        "demo_preset": "artrealm",
        "repo_path": "ArtRealm3D/",
        "keywords_zh": ["多层视差", "镜头导览", "程序化渲染"],
        "keywords_en": ["layered parallax", "camera tour", "procedural rendering"],
    },
    {
        "id": "historysandbox",
        "name_zh": "读史 · 历史三维沙盘",
        "name_en": "HistorySandbox",
        "tagline_zh": "AI 历史教育三维沙盘推演平台",
        "tagline_en": "A 3D sandbox for AI-driven historical wargaming in education",
        "desc_zh": (
            "二战欧洲、地理大发现、丝绸之路、赤壁四个剧本 × 六幕沙盘推演；"
            "AI 讲解员配合世界模型，支持机动、进攻、结盟、假想等交互式推演操作，"
            "让学生在决策中理解历史。"
        ),
        "desc_en": (
            "Four scenarios (WWII Europe, Age of Discovery, Silk Road, Red Cliffs) x six acts "
            "of sandbox deliberation. An AI narrator works with a world model supporting moves, "
            "attacks, alliances and what-if counterfactuals — students learn history by making it."
        ),
        "accent": "#8fae6b",
        "demo": "terrain",
        "repo_path": "HistorySandbox/",
        "keywords_zh": ["世界模型", "沙盘推演", "AI 讲解员"],
        "keywords_en": ["world model", "wargaming", "AI narrator"],
    },
    {
        "id": "techlearnstudio",
        "name_zh": "TechLearnStudio · 交互讲义",
        "name_en": "TechLearnStudio",
        "tagline_zh": "可交互网页 PPT 学习平台",
        "tagline_en": "Interactive web-slides learning platform",
        "desc_zh": (
            "文档与讲义经 Composer（LLM+规则）编译为 frames.json，由自研 HyperframeEngine "
            "播放——用网页 PPT 的形式“15 分钟学会一门新技术”，覆盖 Python/Rust/Go/TS "
            "与信号、无线、大模型等专业课。"
        ),
        "desc_en": (
            "Documents and lecture notes are compiled by a Composer (LLM + rules) into "
            "frames.json and played by a homegrown HyperframeEngine — interactive web slides "
            "that teach a new technology in 15 minutes, covering Python/Rust/Go/TS and "
            "domain courses from signals to LLMs."
        ),
        "accent": "#5b8bd6",
        "demo": "slideshow",
        "repo_path": "TechLearnStudio/",
        "keywords_zh": ["LLM 编译", "HyperframeEngine", "沙箱"],
        "keywords_en": ["LLM compiler", "HyperframeEngine", "sandbox"],
    },
    {
        "id": "gesturecoach",
        "name_zh": "GestureCoach · 绘画手势教练",
        "name_en": "GestureCoach",
        "tagline_zh": "过程导向的绘画技法 AI 教练",
        "tagline_en": "Process-oriented AI coaching for painting techniques",
        "desc_zh": (
            "MediaPipe 手部跟踪 + 改进 DTW 偏差诊断，规则与 LLM 双通道反馈；"
            "手势指令管线支持 GLM/规则双层解析与几何 fallback，附 Krita 插件与课堂管理，"
            "集成于 PyQt5 工作台。"
        ),
        "desc_en": (
            "MediaPipe hand tracking with modified-DTW deviation diagnosis and dual-channel "
            "(rule + LLM) feedback; a gesture-command pipeline with GLM/rule layered parsing "
            "and geometric fallback, plus a Krita plugin and classroom management in a PyQt5 app."
        ),
        "accent": "#9a7bd1",
        "demo": "gallery",
        "repo_path": "GestureCoach/",
        "keywords_zh": ["手部跟踪", "DTW 偏差诊断", "Krita 插件"],
        "keywords_en": ["hand tracking", "DTW diagnosis", "Krita plugin"],
    },
    {
        "id": "algohub",
        "name_zh": "AlgoHub · 算法中台",
        "name_en": "AlgoHub",
        "tagline_zh": "Agent 驱动的通用算法中台",
        "tagline_en": "An agent-driven platform for algorithmic capabilities",
        "desc_zh": (
            "Agent 嵌入宿主软件后，通过 Probe SDK 观测 API 读取运行信息、动态接管界面"
            "未覆盖的算法需求；插件 / Skill / 动态代码三层能力，配合“动态接管 → 沉淀”"
            "飞轮持续把一次性执行沉淀为可复用算法资产。"
        ),
        "desc_en": (
            "An agent embedded in host software observes APIs through the Probe SDK and "
            "dynamically takes over algorithmic needs the UI never covered. Three capability "
            "layers — plugin, Skill and dynamic code — feed a flywheel that crystallizes "
            "one-off takeovers into reusable algorithm assets."
        ),
        "accent": "#4fc3d9",
        "demo": "nodegraph",
        "repo_path": "AlgoHub/",
        "keywords_zh": ["Probe SDK", "三层能力", "沉淀飞轮"],
        "keywords_en": ["Probe SDK", "three layers", "crystallization flywheel"],
    },
    {
        "id": "fcp",
        "name_zh": "AIforChinesePatterns · 传统纹样",
        "name_en": "AIforChinesePatterns",
        "tagline_zh": "傅里叶描述子驱动的传统纹样生成与再创作",
        "tagline_en": "Fourier-descriptor driven generation of Chinese traditional patterns",
        "desc_zh": (
            "以椭圆傅里叶描述子（EFD）表达纹样骨架，LLM 生成 PatternSpec、"
            "规则求解器与傅里叶渲染管线实时出图，并支持对称归并与镜像位姿规范化；"
            "规划中的 LoRA+ControlNet 扩散渲染将进一步放大表现力。"
        ),
        "desc_en": (
            "Pattern skeletons are expressed as elliptic Fourier descriptors; an LLM emits "
            "PatternSpec and a rule-based solver with Fourier rendering produces patterns in "
            "real time, with symmetry merging and mirrored-pose normalization. LoRA+ControlNet "
            "diffusion rendering is planned to push expressiveness further."
        ),
        "accent": "#d4553f",
        "demo": "pattern",
        "repo_path": "AIforChinesePatterns/",
        "keywords_zh": ["EFD 傅里叶描述子", "PatternSpec", "对称归并"],
        "keywords_en": ["elliptic Fourier descriptors", "PatternSpec", "symmetry merging"],
    },
]

PAPERS: list[dict] = [
    {
        "id": "spatially-aware-stippling",
        "title": "Spatially-Aware Stippling: Depth-as-Radius Kusama-Style Polka Dot Generation",
        "venue": "IJCAI'26 Arts (draft)",
        "status_zh": "草稿 ~85%",
        "status_en": "Draft ~85%",
        "project": "dotartkit",
        "pdf_path": "DotArtKit/paper/main.pdf",
    },
    {
        "id": "canvas3d",
        "title": "Canvas3D: Object-Level 3D Lifting and Line-Art Composition for Dynamic Painting Videos",
        "venue": "IJCAI'26 / IJCAI'27",
        "status_zh": "10 页定稿",
        "status_en": "10-page draft",
        "project": "oilpaintingstudio",
        "pdf_path": "OilPaintingStudio/paper/Canvas3D/main.pdf",
    },
    {
        "id": "gesturecoach",
        "title": "GestureCoach: Process-Oriented AI Coaching for Painting Techniques",
        "venue": "IJCAI 2027",
        "status_zh": "准备中（待用户研究）",
        "status_en": "In preparation (pending user study)",
        "project": "gesturecoach",
        "pdf_path": "GestureCoach/latex/IJCAI2027/main.pdf",
    },
    {
        "id": "dynamic-painting-survey",
        "title": "A Survey on Dynamic Video-Style Generation Techniques for World-Famous Paintings",
        "venue": "Survey",
        "status_zh": "综述稿",
        "status_en": "Survey draft",
        "project": "oilpaintingstudio",
        "pdf_path": "latex/FamousPaintingVideoStyle/main.pdf",
    },
    {
        "id": "inkflow",
        "title": "InkFlow: Dual-Conditioned Video Diffusion for Chinese Ink-Wash Animation",
        "venue": "Early draft",
        "status_zh": "早期框架稿 ~40%",
        "status_en": "Early framework ~40%",
        "project": "oilpaintingstudio",
        "pdf_path": None,
    },
]
