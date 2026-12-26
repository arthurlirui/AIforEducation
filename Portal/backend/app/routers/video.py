"""图生视频路由: 引擎探测、任务创建/查询、成品视频与输入图直供。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..schemas import VideoGenerateRequest, VideoJob, VideoProviderInfo
from ..services import video_jobs

router = APIRouter(prefix="/api/video", tags=["video"])


@router.get("/providers", response_model=list[VideoProviderInfo])
async def video_providers():
    return await video_jobs.list_providers()


@router.post("/generate", response_model=VideoJob, status_code=201)
async def generate_video(req: VideoGenerateRequest):
    try:
        return await video_jobs.create_job(req)
    except video_jobs.VideoError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get("/jobs", response_model=list[VideoJob])
def list_video_jobs(limit: int = 12):
    return video_jobs.list_jobs(limit)


@router.get("/jobs/{job_id}", response_model=VideoJob)
async def get_video_job(job_id: str):
    job = await video_jobs.refresh_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="video job not found")
    return job


@router.get("/jobs/{job_id}/video")
def get_video_file(job_id: str):
    path = video_jobs.video_path(job_id)
    if path is None:
        raise HTTPException(status_code=404, detail="video not found")
    return FileResponse(path, media_type=video_jobs.media_type_for(path))


@router.get("/jobs/{job_id}/input")
def get_input_file(job_id: str):
    path = video_jobs.input_path(job_id)
    if path is None:
        raise HTTPException(status_code=404, detail="input image not found")
    return FileResponse(path, media_type=video_jobs.media_type_for(path))
