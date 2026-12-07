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
