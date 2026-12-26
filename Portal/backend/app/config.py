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


def repo_root() -> Path:
    """仓库根目录 (env PORTAL_REPO_ROOT 可覆盖, 测试用)。"""
    return Path(os.environ.get("PORTAL_REPO_ROOT", str(_PORTAL_DIR.parent))).resolve()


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
