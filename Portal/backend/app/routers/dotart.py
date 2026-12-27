"""波点生成路由: 能力探测、同步生成 (to_thread)、历史与图片直供。"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..schemas import DotArtGenerateRequest, DotArtJob, DotArtStatus
from ..services import dotart

router = APIRouter(prefix="/api/dotart", tags=["dotart"])


@router.get("/status", response_model=DotArtStatus)
def dotart_status():
    return dotart.status()


@router.post("/generate", response_model=DotArtJob, status_code=201)
async def dotart_generate(req: DotArtGenerateRequest):
    try:
        # 生成是 CPU/GPU 密集的同步调用, 放线程池防阻塞事件循环
        return await asyncio.to_thread(dotart.create_job, req)
    except dotart.DotArtError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get("/jobs", response_model=list[DotArtJob])
def dotart_jobs(limit: int = 12):
    return dotart.list_jobs(limit)


@router.get("/jobs/{job_id}", response_model=DotArtJob)
def dotart_job(job_id: str):
    job = dotart.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="dotart job not found")
    return job


@router.get("/jobs/{job_id}/image")
def dotart_job_image(job_id: str):
    path = dotart.image_path(job_id, "image")
    if path is None:
        raise HTTPException(status_code=404, detail="image not found")
    return FileResponse(path, media_type="image/png")


@router.get("/jobs/{job_id}/input")
def dotart_job_input(job_id: str):
    path = dotart.image_path(job_id, "input")
    if path is None:
        raise HTTPException(status_code=404, detail="input image not found")
    return FileResponse(path, media_type="image/png")
