"""uploads — 文件上传 → 内容寻址工件."""

from __future__ import annotations

from fastapi import APIRouter, Request, UploadFile
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["uploads"])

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
    data = await file.read()
    if not data:
        from fastapi import HTTPException
        raise HTTPException(400, "空文件")
    media = file.content_type or ""
    if media in ("application/octet-stream", ""):
        ext = "." + (file.filename or "").rsplit(".", 1)[-1].lower() \
            if "." in (file.filename or "") else ""
        media = _EXT_MEDIA.get(ext, "application/octet-stream")
    info = plat.artifacts.save_bytes(data, media,
                                     title=file.filename or info_title(data))
    return UploadResult(artifact=info.model_dump())


def info_title(data: bytes) -> str:
    return f"upload-{len(data)}b"
