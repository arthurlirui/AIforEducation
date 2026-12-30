"""内容服务: 加载并校验 data/*.json, 提供查询接口 (进程内缓存)。"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from ..schemas import Paper, Project
from .artilus import catalog as artilus_catalog

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@lru_cache(maxsize=4)
def _load_json(name: str) -> list[dict]:
    with open(DATA_DIR / name, encoding="utf-8") as f:
        raw = json.load(f)
    # 加载即校验: 数据文件错误在启动/首次请求时立即暴露
    model = Project if name == "projects.json" else Paper
    for item in raw:
        model.model_validate(item)
    return raw


def projects() -> list[dict]:
    return _load_json("projects.json")


def papers() -> list[dict]:
    return _load_json("papers.json")


def project_by_id(pid: str) -> dict | None:
    for p in projects():
        if p["id"] == pid:
            return p
    return None


def papers_of_project(pid: str) -> list[dict]:
    return [p for p in papers() if p["project"] == pid]


def stats() -> dict:
    return {
        "projects": len(projects()),
        "papers": len(papers()),
        "paintings": len(artilus_catalog()["artworks"]),
    }
