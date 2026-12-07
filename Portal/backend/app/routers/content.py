"""内容路由: 项目目录/详情、论文、统计。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import config
from ..schemas import Paper, Project, Stats
from ..services import content

router = APIRouter()


@router.get("/api/projects", response_model=list[Project])
def list_projects():
    return content.projects()


@router.get("/api/projects/{pid}", response_model=Project)
def get_project(pid: str):
    project = content.project_by_id(pid)
    if project is None:
        raise HTTPException(status_code=404, detail="project not found")
    return project


@router.get("/api/projects/{pid}/papers", response_model=list[Paper])
def get_project_papers(pid: str):
    if content.project_by_id(pid) is None:
        raise HTTPException(status_code=404, detail="project not found")
    return _with_pdf_availability(content.papers_of_project(pid))


@router.get("/api/papers", response_model=list[Paper])
def list_papers():
    return _with_pdf_availability(content.papers())


@router.get("/api/stats", response_model=Stats)
def get_stats():
    return content.stats()


def _with_pdf_availability(papers: list[dict]) -> list[dict]:
    """PDF 可用性按磁盘实际存在标注 (前端据此显示/隐藏下载)。"""
    root = config.repo_root()
    out = []
    for p in papers:
        item = dict(p)
        item["pdf_available"] = bool(p["pdf_path"] and (root / p["pdf_path"]).is_file())
        out.append(item)
    return out
