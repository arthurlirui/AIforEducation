"""媒体路由: manifest 探测 + 白名单直供 (/media/* /pdf/*)。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..schemas import MediaItem
from ..services import media

router = APIRouter()


@router.get("/api/media/manifest", response_model=list[MediaItem])
def media_manifest():
    return media.probe_media()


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
