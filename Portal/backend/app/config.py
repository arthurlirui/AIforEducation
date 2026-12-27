"""Portal 配置: 仓库根定位、端口、媒体探测路径。

所有路径均可通过环境变量 PORTAL_REPO_ROOT 覆盖 (测试时指向 tmp 目录)。
"""
from __future__ import annotations

import os
from pathlib import Path

# Portal/backend/app/config.py → 上三级 = 仓库根 AIforEducation/
_APP_DIR = Path(__file__).resolve().parent
_PORTAL_DIR = _APP_DIR.parent.parent  # Portal/

HOST = "127.0.0.1"
PORT = 8760
CORS_ORIGINS = [
    "http://localhost:5175",
    "http://127.0.0.1:5175",
]

# 静态托管: 前端构建产物 (npm run build 后单进程交付)
DIST_DIR = _PORTAL_DIR / "frontend" / "dist"

# /media 与 /pdf 仅放行这些目录下的文件 (防目录穿越与源码泄露)
MEDIA_DIRS = [
    "bak/OilPaintingRevive/output",
    "DotArtKit/outputs",
    "DotArtKit/results",
    "AIforChinesePatterns/demos/output",
    "ArtRealm3D/docs",
    "GestureCoach/docs/screenshots",
    "OilPaintingPlatform/backend/output",
    "images",
    "Portal/assets",
]
MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".webm", ".mp4", ".svg", ".blend", ".glb"}
PDF_DIRS = [
    "DotArtKit/paper",
    "OilPaintingStudio/paper",
    "GestureCoach/latex",
    "latex",
]

# ---------------- 图生视频实验台 (首页 Motion Lab) ----------------
VIDEO_OUT_DIR_DEFAULT = _PORTAL_DIR / "backend" / "generated" / "video"
_COMFYUI_DEFAULT_URL = "http://127.0.0.1:8188"
_COMFYUI_DEFAULT_MODEL = "ltx_i2v"
_SEEDANCE_DEFAULT_BASE = "https://ark.cn-beijing.volces.com/api/v3"
_SEEDANCE_DEFAULT_MODEL = "doubao-seedance-2-6-261215"
_SEEDANCE_MODEL_PRESETS = {
    "doubao-seedance-2-6-261215": "Seedance 2.6",
    "doubao-seedance-2-5-260628": "Seedance 2.5",
    "doubao-seedance-2-0-260128": "Seedance 2.0",
}


def video_out_dir() -> Path:
    """生成视频、输入图与任务元数据的落盘目录 (默认 gitignore)。"""
    return Path(os.environ.get("PORTAL_VIDEO_OUT_DIR", str(VIDEO_OUT_DIR_DEFAULT))).resolve()


def video_timeout() -> float:
    """单个视频任务最长等待秒数 (默认 30 分钟)。"""
    try:
        return float(os.environ.get("PORTAL_VIDEO_TIMEOUT", "1800"))
    except ValueError:
        return 1800.0


def comfyui_url() -> str:
    return os.environ.get("PORTAL_COMFYUI_URL", _COMFYUI_DEFAULT_URL).strip()


def comfyui_model() -> str:
    return os.environ.get("PORTAL_COMFYUI_MODEL", _COMFYUI_DEFAULT_MODEL).strip() or _COMFYUI_DEFAULT_MODEL


def comfyui_workflow_file() -> str:
    """自定义 ComfyUI API 格式工作流 JSON 路径 (可选, 支持 {{PLACEHOLDER}})。"""
    return os.environ.get("PORTAL_COMFYUI_WORKFLOW_FILE", "").strip()


def seedance_api_key() -> str:
    return (os.environ.get("PORTAL_SEEDANCE_API_KEY") or os.environ.get("ARK_API_KEY") or "").strip()


def seedance_base_url() -> str:
    return os.environ.get("PORTAL_SEEDANCE_BASE_URL", _SEEDANCE_DEFAULT_BASE).strip() or _SEEDANCE_DEFAULT_BASE


def seedance_model() -> str:
    return os.environ.get("PORTAL_SEEDANCE_MODEL", _SEEDANCE_DEFAULT_MODEL).strip() or _SEEDANCE_DEFAULT_MODEL


def seedance_models() -> list[tuple[str, str]]:
    """可选的 Seedance 模型列表 [(model_id, label)]; PORTAL_SEEDANCE_MODELS 逗号分隔覆盖预设。"""
    raw = os.environ.get("PORTAL_SEEDANCE_MODELS", "").strip()
    ids = [m.strip() for m in raw.split(",") if m.strip()] if raw else list(_SEEDANCE_MODEL_PRESETS)
    default = seedance_model()
    if default not in ids:
        ids.insert(0, default)
    return [(mid, seedance_model_label(mid)) for mid in ids]


def seedance_model_label(model_id: str) -> str:
    return _SEEDANCE_MODEL_PRESETS.get(model_id, model_id)


def repo_root() -> Path:
    """仓库根目录 (env PORTAL_REPO_ROOT 可覆盖, 测试用)。"""
    return Path(os.environ.get("PORTAL_REPO_ROOT", str(_PORTAL_DIR.parent))).resolve()


# ---------------- 波点生成实验台 (DotArtKit 通道) ----------------
DOTART_OUT_DIR_DEFAULT = _PORTAL_DIR / "backend" / "generated" / "dotart"


def dotart_out_dir() -> Path:
    """波点生成任务 (输入图 + 成品 + 元数据) 的落盘目录 (默认 gitignore)。"""
    return Path(os.environ.get("PORTAL_DOTART_OUT_DIR", str(DOTART_OUT_DIR_DEFAULT))).resolve()


def dotartkit_dir() -> Path:
    """DotArtKit 包目录 (默认仓库根下兄弟目录; env 可覆盖指向别处)。"""
    return Path(os.environ.get(
        "PORTAL_DOTARTKIT_PATH", str(repo_root() / "DotArtKit"),
    )).resolve()


def dotart_device() -> str:
    """kusama_depth 的推理设备 (ultralytics 设备串, 如 "0" / "cpu")。"""
    return os.environ.get("PORTAL_DOTART_DEVICE", "0").strip() or "0"


# ---------- 展位交易 / 创变工坊 持久化 (SQLite + 本地上传) ----------

def data_dir() -> Path:
    """运行时数据目录 (默认 backend/app/data；env PORTAL_DATA_DIR 可覆盖)。"""
    return Path(os.environ.get("PORTAL_DATA_DIR", str(_APP_DIR / "data"))).resolve()


def db_path() -> Path:
    """SQLite 数据库路径 (env PORTAL_DB_PATH 可覆盖, 测试隔离)。"""
    explicit = os.environ.get("PORTAL_DB_PATH")
    return Path(explicit).resolve() if explicit else data_dir() / "platform.db"


def upload_dir() -> Path:
    """用户上传作品 / 再创作资产目录 (env PORTAL_UPLOAD_DIR 可覆盖)。"""
    explicit = os.environ.get("PORTAL_UPLOAD_DIR")
    return Path(explicit).resolve() if explicit else data_dir() / "uploads"
