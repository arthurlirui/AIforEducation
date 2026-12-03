"""artifacts — 工件元数据 / 字节 / 缩略图 / 血缘."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

router = APIRouter(prefix="/api", tags=["artifacts"])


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
    return Response(content=data, media_type=info.media_type)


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
