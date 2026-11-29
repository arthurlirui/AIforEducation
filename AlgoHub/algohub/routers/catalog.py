"""catalog — 能力清单: REST 文档 / 前端表单 / LLM 工具描述同源."""

from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/algorithms")
async def list_algorithms(request: Request):
    plat = request.app.state.platform
    return {"algorithms": plat.registry.tool_infos()}


@router.get("/skills")
async def list_skills(request: Request):
    plat = request.app.state.platform
    skills = plat.skills.list() if plat.skills else []
    return {"skills": skills,
            "failures": plat.skills.failures if plat.skills else {}}


@router.get("/health")
async def health(request: Request):
    plat = request.app.state.platform
    return {
        "status": "ok",
        "version": __import__("algohub").__version__,
        "algorithms": len(plat.registry.ids()),
        "adapters_loaded": plat.discovery.loaded if plat.discovery else [],
        "adapters_failed": plat.discovery.failures if plat.discovery else {},
        "llm_enabled": plat.cfg.llm.enabled,
        "agent": getattr(plat.agent, "name", "unknown"),
    }
