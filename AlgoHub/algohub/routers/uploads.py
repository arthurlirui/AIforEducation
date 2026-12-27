"""uploads — 文件上传 → 内容寻址工件."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request, UploadFile
from pydantic import BaseModel

from algohub.core.media_types import (UPLOAD_ALLOWED_MEDIA, check_media_magic,
                                      media_for_ext)

router = APIRouter(prefix="/api", tags=["uploads"])

#: 上传大小上限 (M4, 2026-12-04): 旧实现 await file.read() 整文件进
#: 内存且无上限, 单请求即可 OOM
_MAX_UPLOAD_BYTES = 64 * 1024 * 1024   # 64 MB
_CHUNK = 1 << 20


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
    # 2026-12-26 XSS 修复: 客户端 Content-Type 不可信 — 旧实现照单全收
    # (可传 text/html 入库, 回发时同源执行脚本打穿审批门禁). 现在两层校验:
    # ① 服务端白名单 (与 media_types 类型宇宙对齐), 白名单外 415;
    # ② 声明类型与内容魔数一致性, 伪造 415.
    media = (file.content_type or "").split(";", 1)[0].strip().lower()
    if media in ("application/octet-stream", ""):
        ext = "." + (file.filename or "").rsplit(".", 1)[-1].lower() \
            if "." in (file.filename or "") else ""
        media = media_for_ext(ext)
    if media not in UPLOAD_ALLOWED_MEDIA:
        raise HTTPException(
            415, f"不支持的文件类型: {media!r} "
                 f"(允许: {', '.join(sorted(UPLOAD_ALLOWED_MEDIA))})")
    err = check_media_magic(media, data)
    if err:
        raise HTTPException(415, err)
    # H3: 工件落盘为阻塞 IO, 移入工作线程
    info = await asyncio.to_thread(
        plat.artifacts.save_bytes, data, media,
        title=file.filename or info_title(data))
    return UploadResult(artifact=info.model_dump())


def info_title(data: bytes) -> str:
    return f"upload-{len(data)}b"
