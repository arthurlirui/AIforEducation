"""plans — 计划: 规则/Agent 生成 → 校验 → 确认 → 运行."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from algohub.core.plan import PlanSpec, validate_plan
from algohub.core.store import new_id

router = APIRouter(prefix="/api", tags=["plans"])


class PlanIntent(BaseModel):
    intent: str = Field(min_length=1)
    context: dict = {}


class PlanCreate(BaseModel):
    """算法广场直建计划 (不经 Agent)."""

    session_id: str = "default"
    spec: PlanSpec


class PlanConfirm(BaseModel):
    approvals: dict[str, str] = {}       # {step_key: "approve"}


class RunResult(BaseModel):
    task_id: str


def _get_plan(request: Request, plan_id: str) -> dict:
    row = request.app.state.platform.store.get_plan(plan_id)
    if row is None:
        raise HTTPException(404, f"计划不存在: {plan_id}")
    return row


@router.post("/sessions/{session_id}/plan")
async def plan_from_intent(session_id: str, body: PlanIntent,
                           request: Request):
    plat = request.app.state.platform
    # H3 (2026-12-04): agent.plan 是同步调用 (LLM 启用时底层 run_sync
    # 一次可达 30s+), 直接跑在事件循环里会冻结整个服务 (含 SSE 心跳);
    # 移入工作线程.
    result = await asyncio.to_thread(
        plat.agent.plan, body.intent, session_id=session_id,
        context=body.context)
    if result.kind == "draft_plan" and result.plan is not None:
        errors = validate_plan(result.plan, plat.registry, plat.skills)
        if errors:
            return {"kind": "direct_answer",
                    "text": "生成的计划未通过校验: " + "; ".join(errors)}
        pid = new_id("plan")
        plat.store.save_plan(pid, session_id, result.plan.model_dump(),
                             "draft")
        return {"kind": "draft_plan", "plan": _plan_view(plat, pid)}
    return result.model_dump()


@router.post("/plans")
async def create_plan(body: PlanCreate, request: Request):
    plat = request.app.state.platform
    errors = validate_plan(body.spec, plat.registry, plat.skills)
    if errors:
        raise HTTPException(422, "; ".join(errors))
    pid = new_id("plan")
    plat.store.save_plan(pid, body.session_id, body.spec.model_dump(), "draft")
    return _plan_view(plat, pid)


@router.get("/plans/{plan_id}")
async def get_plan(plan_id: str, request: Request):
    return _plan_view(request.app.state.platform, plan_id)


@router.post("/plans/{plan_id}/confirm")
async def confirm_plan(plan_id: str, body: PlanConfirm, request: Request):
    plat = request.app.state.platform
    row = _get_plan(request, plan_id)
    if row["status"] not in ("draft", "confirmed"):
        raise HTTPException(409, f"计划状态 {row['status']} 不可确认")
    spec = PlanSpec.model_validate(json.loads(row["spec_json"]))
    # code/cli 步与 confirm 权限技能步必须显式 approve (H2: 旧实现
    # 沉淀技能可经 crystallize 绕过审批承诺)
    for step in spec.steps:
        if step.kind in ("code", "cli"):
            needs = True
        elif step.kind == "skill":
            sk = plat.skills.get(step.skill or "")
            needs = sk is None or sk.manifest.permission == "confirm"
        else:
            needs = False
        if needs and body.approvals.get(step.key) != "approve":
            raise HTTPException(422, f"步骤 {step.key} 需要显式 approve "
                                     f"({step.kind} 步)")
    plat.store.set_plan_status(plan_id, "confirmed",
                               approvals=body.approvals)
    return _plan_view(plat, plan_id)


@router.post("/plans/{plan_id}/run", response_model=RunResult)
async def run_plan(plan_id: str, request: Request):
    plat = request.app.state.platform
    row = _get_plan(request, plan_id)
    if row["status"] != "confirmed":
        raise HTTPException(409, f"计划状态为 {row['status']}, 须先 confirm")
    spec = PlanSpec.model_validate(json.loads(row["spec_json"]))
    approvals = json.loads(row["approvals_json"] or "{}")
    try:
        task_id = plat.executor.submit(plan_id, spec, approvals)
    except RuntimeError as e:
        # M6: 提交队列有界, 满载时 503 而非无限堆积
        raise HTTPException(503, str(e))
    return RunResult(task_id=task_id)


def _plan_view(plat, plan_id: str) -> dict:
    row = plat.store.get_plan(plan_id)
    return {
        "id": row["id"],
        "session_id": row["session_id"],
        "status": row["status"],
        "spec": json.loads(row["spec_json"]),
        "approvals": json.loads(row["approvals_json"] or "null"),
        "replan_of": row["replan_of"],
        "created_at": row["created_at"],
    }
