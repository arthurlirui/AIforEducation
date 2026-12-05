"""API 路由: /api/health /api/projects /api/papers /api/media/manifest /media/* /pdf/*"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from . import config, content, media

router = APIRouter()


@router.get("/api/health")
def health():
    return {"status": "ok", "app": "Portal"}


@router.get("/api/projects")
def projects():
    return {"projects": content.PROJECTS}


@router.get("/api/papers")
def papers():
    """论文清单 + PDF 可用性 (磁盘上存在才标 available, 前端据此显示/隐藏下载)。"""
    root = config.repo_root()
    out = []
    for p in content.PAPERS:
        item = dict(p)
        item["pdf_available"] = bool(p["pdf_path"] and (root / p["pdf_path"]).is_file())
        out.append(item)
    return {"papers": out}


@router.get("/api/media/manifest")
def media_manifest():
    return {"media": media.probe_media()}


@router.get("/media/{file_path:path}")
def serve_media(file_path: str):
    path = media.resolve_media_path(file_path)
    if path is None:
        raise HTTPException(status_code=404, detail="media not found or not allowed")
    return FileResponse(path)


@router.get("/pdf/{file_path:path}")
def serve_pdf(file_path: str):
    path = media.resolve_pdf_path(file_path)
    if path is None:
        raise HTTPException(status_code=404, detail="pdf not found or not allowed")
    return FileResponse(path, media_type="application/pdf")
