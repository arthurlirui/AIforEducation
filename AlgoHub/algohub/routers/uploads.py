"""uploads — 文件上传 → 内容寻址工件."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["uploads"])

#: 上传大小上限 (M4, 2026-12-04): 旧实现 await file.read() 整文件进
#: 内存且无上限, 单请求即可 OOM
_MAX_UPLOAD_BYTES = 64 * 1024 * 1024   # 64 MB
_CHUNK = 1 << 20

_EXT_MEDIA = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif", ".bmp": "image/bmp",
    ".mp4": "video/mp4", ".json": "application/json", ".txt": "text/plain",
    ".yaml": "application/yaml", ".csv": "text/csv", ".pdf": "application/pdf",
}


class UploadResult(BaseModel):
    artifact: dict


@router.post("/uploads", response_model=UploadResult)
async def upload(request: Request, file: UploadFile):
    plat = request.app.state.platform
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > _MAX_UPLOAD_BYTES:
            raise HTTPException(413, "文件超过上传上限 "
                                     f"{_MAX_UPLOAD_BYTES >> 20} MB")
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(400, "空文件")
    media = file.content_type or ""
    if media in ("application/octet-stream", ""):
        ext = "." + (file.filename or "").rsplit(".", 1)[-1].lower() \
            if "." in (file.filename or "") else ""
        media = _EXT_MEDIA.get(ext, "application/octet-stream")
    # H3: 工件落盘为阻塞 IO, 移入工作线程
    info = await asyncio.to_thread(
        plat.artifacts.save_bytes, data, media,
        title=file.filename or info_title(data))
    return UploadResult(artifact=info.model_dump())


def info_title(data: bytes) -> str:
    return f"upload-{len(data)}b"
