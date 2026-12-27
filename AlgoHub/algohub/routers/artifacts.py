"""artifacts — 工件元数据 / 字节 / 缩略图 / 血缘."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

from algohub.core.media_types import INLINE_SAFE_MEDIA

router = APIRouter(prefix="/api", tags=["artifacts"])


def _file_response(sha: str, media_type: str, data: bytes) -> Response:
    """工件字节回发 (2026-12-26 XSS 修复).

    旧实现按入库时的 media_type 原样回发且无 nosniff — 配合上传侧
    伪造 text/html 即可在同源下执行脚本. 现在: 一律带
    X-Content-Type-Options: nosniff; 非回发白名单类型 (含历史入库的
    任意类型) 强制 application/octet-stream + attachment 下载.
    """
    headers = {"X-Content-Type-Options": "nosniff"}
    media = (media_type or "").split(";", 1)[0].strip().lower()
    if media not in INLINE_SAFE_MEDIA:
        headers["Content-Disposition"] = f'attachment; filename="{sha}"'
        return Response(content=data, media_type="application/octet-stream",
                        headers=headers)
    return Response(content=data, media_type=media_type, headers=headers)


@router.get("/artifacts")
async def list_artifacts(request: Request,
                         limit: int = Query(100, ge=1, le=1000),
                         offset: int = Query(0, ge=0)):
    # M12: limit/offset 有界 — 负数 limit 在 SQLite 中表示"无限制"会返回全表
    plat = request.app.state.platform
    return {"artifacts": [a.model_dump() for a in
                          plat.artifacts.list(limit, offset)]}


@router.get("/artifacts/{sha}")
async def get_artifact(sha: str, request: Request):
    plat = request.app.state.platform
    info = plat.artifacts.get(sha)
    if info is None:
        raise HTTPException(404, f"工件不存在: {sha}")
    return info.model_dump()


@router.get("/artifacts/{sha}/file")
async def get_artifact_file(sha: str, request: Request):
    plat = request.app.state.platform
    info = plat.artifacts.get(sha)
    if info is None:
        raise HTTPException(404, f"工件不存在: {sha}")
    try:
        data = plat.artifacts.read_bytes(sha)
    except FileNotFoundError:
        raise HTTPException(404, "工件字节缺失")
    return _file_response(sha, info.media_type, data)


@router.get("/artifacts/{sha}/thumbnail")
async def get_artifact_thumbnail(sha: str, request: Request,
                                 size: int = Query(256, ge=16, le=1024)):
    plat = request.app.state.platform
    if plat.artifacts.get(sha) is None:
        raise HTTPException(404, f"工件不存在: {sha}")
    try:
        thumb = plat.artifacts.thumbnail(sha, size=size)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return Response(content=thumb, media_type="image/jpeg")


@router.get("/artifacts/{sha}/lineage")
async def get_artifact_lineage(sha: str, request: Request):
    plat = request.app.state.platform
    try:
        return plat.artifacts.lineage(sha)
    except FileNotFoundError:
        raise HTTPException(404, f"工件不存在: {sha}")
