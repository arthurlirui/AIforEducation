"""skills — 技能管理端点: 导入 (静态安全检查 → 安装)."""

from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from algohub.core.skills.checker import check_skill_dir

router = APIRouter(prefix="/api/skills", tags=["skills"])


class ImportBody(BaseModel):
    path: str = Field(description="技能目录路径 (本地)")
    install: bool = False          # False: 只出检查报告; True: 检查通过后安装


def _install_skill(plat, src: Path, report: dict) -> dict:
    """同步安装 (阻塞 IO): copytree → 标记来源 → 重扫注册 → 失败回滚."""
    dest_root = Path(plat.cfg.data_dir) / "skills_imported"
    dest_root.mkdir(parents=True, exist_ok=True)
    dest = dest_root / src.name
    if dest.exists():
        raise HTTPException(409, f"同名技能目录已存在: {dest.name}")
    shutil.copytree(src, dest)
    # M8 修复 (2026-12-04): copytree 之后的任何失败都要回滚已复制目录,
    # 否则残留目录会让同名技能从此永远 409
    try:
        mf_path = dest / "skill.json"
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        mf["origin"] = "community"
        mf_path.write_text(json.dumps(mf, ensure_ascii=False, indent=2),
                           encoding="utf-8")
        plat.skills.load_dir(dest_root)
        if plat.skills.get(mf["id"]) is None:
            raise HTTPException(500, "安装后技能未注册 (检查 manifest)")
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return {"installed": True, "skill": plat.skills.get(mf["id"]).info(),
            **{k: v for k, v in report.items() if k != "manifest"}}


@router.post("/import")
async def import_skill(body: ImportBody, request: Request):
    """社区/手工技能导入: 静态安全检查 → (可选) 安装注册."""
    plat = request.app.state.platform
    # H3 (2026-12-04): 目录扫描与 copytree 均为阻塞 IO, 移入工作线程
    src = Path(body.path)
    if not src.is_dir():
        raise HTTPException(404, f"目录不存在: {body.path}")
    report = await asyncio.to_thread(check_skill_dir, src)
    if not report["ok"]:
        if body.install:
            raise HTTPException(422, "安全检查未通过: "
                                     + "; ".join(report["errors"]))
        return {"installed": False, **report}
    if not body.install:
        return {"installed": False, **report}
    return await asyncio.to_thread(_install_skill, plat, src, report)
