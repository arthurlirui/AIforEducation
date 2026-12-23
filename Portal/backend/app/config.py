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
