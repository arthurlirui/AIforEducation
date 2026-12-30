"""Artilus read-only catalog and opt-in live-generation API."""
from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException, Response

from ..artilus_schema import AnimationRequest, Capabilities, ScenePlanRequest, ScenePlanResponse
from ..services import artilus, artilus_proxy, artwork_info

router = APIRouter(prefix="/api/artilus", tags=["Artilus"])


@router.get("/artworks/{artwork_id}/detail")
def get_artwork_detail(artwork_id: str):
    info = artwork_info.get_artwork_info(artwork_id)
    if info is None:
        raise HTTPException(status_code=404, detail="Artwork dossier not found")
    return info


@router.get("/catalog")
def curated_catalog():
    return artilus.catalog()


@router.get("/capabilities", response_model=Capabilities)
def live_capabilities():
    return artilus.capabilities()


@router.get("/scan-exhibits")
def scan_exhibition():
    return artilus.scan_exhibits()


@router.post("/scene-plans", response_model=ScenePlanResponse)
async def create_scene_plan(req: ScenePlanRequest):
    try:
        async with httpx.AsyncClient() as client:
            return await artilus.generate_scene_plan(client, req.model_dump())
    except (RuntimeError, httpx.HTTPError, ValueError) as exc:
        # No fabricated task/progress/result if the live route is not operational.
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/artifacts/{job_id}/{filename}")
async def download_generated_artifact(job_id: str, filename: str):
    try:
        async with httpx.AsyncClient() as client:
            data, mime, name = await artilus_proxy.download_artifact(client, job_id, filename)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/animations")
async def create_animation(req: AnimationRequest):
    try:
        async with httpx.AsyncClient() as client:
            data, mime, headers = await artilus_proxy.generate_animation(client, req.model_dump())
    except (RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=data, media_type=mime, headers=headers)
