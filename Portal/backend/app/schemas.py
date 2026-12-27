"""API 响应模型 (pydantic) — 同时充当数据文件的完整性校验契约。"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

DemoKind = Literal["dotart", "layers", "terrain", "pattern", "nodegraph", "slideshow", "gallery"]
Category = Literal["art", "teaching", "platform"]


class Project(BaseModel):
    id: str
    name_zh: str
    name_en: str
    tagline_zh: str
    tagline_en: str
    desc_zh: str
    desc_en: str
    detail_zh: str
    detail_en: str
    keywords_zh: list[str]
    keywords_en: list[str]
    tech_stack: list[str]
    highlights_zh: list[str]
    highlights_en: list[str]
    accent: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    demo: DemoKind
    demo_preset: Optional[str] = None
    repo_path: str
    category: Category
    featured: bool = False


class Paper(BaseModel):
    id: str
    title: str
    venue: str
    status_zh: str
    status_en: str
    project: str
    pdf_path: Optional[str] = None
    pdf_available: bool = False


class MediaItem(BaseModel):
    id: str
    kind: Literal["video", "frames", "image"]
    project: str
    url: Optional[str] = None
    urls: Optional[list[str]] = None
    fps: Optional[int] = None


class Stats(BaseModel):
    projects: int
    papers: int
    paintings: int


# ---------- 图生视频实验台 ----------

VideoProviderId = Literal["seedance", "comfyui"]
VideoJobStatus = Literal["queued", "running", "succeeded", "failed"]


class VideoModelOption(BaseModel):
    id: str
    label: str


class VideoProviderInfo(BaseModel):
    id: VideoProviderId
    kind: Literal["online", "local"]
    label: str
    available: bool
    reason: str = ""
    models: list[VideoModelOption]
    default_model: str
    ratios: list[str]
    default_ratio: str
    resolutions: list[str]
    default_resolution: str
    durations: list[int]
    default_duration: int


class VideoGenerateRequest(BaseModel):
    provider: VideoProviderId
    image: str  # data:image/(png|jpeg|webp);base64,... (前端缩放/压缩后)
    prompt: str = Field(default="", max_length=1000)
    model: Optional[str] = None
    duration: Optional[int] = Field(default=None, ge=1, le=60)
    ratio: Optional[str] = None
    resolution: Optional[str] = None


class VideoJob(BaseModel):
    id: str
    provider: VideoProviderId
    model: str
    prompt: str
    duration: int
    ratio: str
    resolution: str
    status: VideoJobStatus
    video_url: Optional[str] = None
    input_url: Optional[str] = None
    error: Optional[str] = None
    provider_task_id: Optional[str] = None
    created_at: str
    updated_at: str
    completed_at: Optional[str] = None


# ---------- 波点生成实验台 ----------


class DotArtModeInfo(BaseModel):
    id: str
    name: str
    desc: str
    deps: list[str]
    available: bool
    reason: str = ""


class DotArtStatus(BaseModel):
    available: bool
    reason: str = ""
    modes: list[DotArtModeInfo]
    palettes: list[str]


class DotArtGenerateRequest(BaseModel):
    image: str  # data:image/(png|jpeg|webp);base64,... (前端缩放后)
    mode: str
    options: dict = Field(default_factory=dict)


class DotArtJob(BaseModel):
    id: str
    mode: str
    options: dict = Field(default_factory=dict)
    status: Literal["succeeded", "failed"]
    image_url: Optional[str] = None
    input_url: Optional[str] = None
    error: Optional[str] = None
    elapsed_ms: Optional[int] = None
    created_at: str
