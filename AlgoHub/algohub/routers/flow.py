"""flow — Agent 流程端点: 失败重规划 / code 步沉淀为技能."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from algohub.core.agent.replan import build_replan
from algohub.core.plan import validate_plan
from algohub.core.store import new_id
from algohub.routers.plans import _plan_view

router = APIRouter(prefix="/api", tags=["flow"])


class ReplanResult(BaseModel):
    plan: dict
    note: str = ""


@router.post("/tasks/{task_id}/replan")
async def replan_task(task_id: str, request: Request):
    """失败任务 → 重规划草稿 (LLM 修订优先, 无 LLM 走确定性重试)."""
    plat = request.app.state.platform
    task = plat.store.get_task(task_id)
    if task is None:
        raise HTTPException(404, f"任务不存在: {task_id}")
    if task["status"] != "failed":
        raise HTTPException(409, f"仅失败任务可重规划 (当前 {task['status']})")
    llm = getattr(plat.agent, "llm", None)
    # H3 同款 (2026-12-26): build_replan 在 LLM 启用时经 run_sync 一次可
    # 阻塞 30s+, 直接跑在事件循环里会冻结整个服务 (含 SSE 心跳);
    # 与 plans.py 的 agent.plan 一致移入工作线程.
    spec = await asyncio.to_thread(
        build_replan, plat.store, plat.registry, plat.skills, task_id,
        llm_agent=plat.agent if llm is not None else None)
    if spec is None:
        raise HTTPException(409, "无可重试步骤或重试额度已耗尽")
    errors = validate_plan(spec, plat.registry, plat.skills)
    if errors:
        raise HTTPException(422, "; ".join(errors))
    pid = new_id("plan")
    # M12 修复 (2026-12-04): 继承原计划的 session_id — 旧实现硬编码
    # "replan", 重规划草稿从会话视角消失 (list_plans(session_id=...) 查不到)
    orig_plan = plat.store.get_plan(task["plan_id"])
    session = orig_plan["session_id"] if orig_plan else "replan"
    plat.store.save_plan(pid, session, spec.model_dump(), "draft",
                         replan_of=task["plan_id"])
    return ReplanResult(plan=_plan_view(plat, pid),
                        note="重规划草稿已生成, 确认后可运行")


class CrystallizeBody(BaseModel):
    name: str | None = None
    triggers: list[str] = Field(default_factory=list)
    skill_id: str | None = None
    # H2 (2026-12-04): 沉淀 = 把已审批的代码固化为可复用技能,
    # 必须显式确认 (沉淀产物为 confirm 权限, 后续每次运行仍需审批)
    confirm: bool = False


@router.post("/tasks/{task_id}/steps/{step_key}/crystallize")
async def crystallize_step(task_id: str, step_key: str,
                           body: CrystallizeBody, request: Request):
    """成功的 code 步 → 沉淀为技能 (能力飞轮); 需人工确认入库."""
    plat = request.app.state.platform
    if not body.confirm:
        raise HTTPException(
            422, "沉淀会把已审批代码固化为可复用技能 (confirm 权限), "
                 "请显式传 confirm=true")
    try:
        skill = plat.crystallizer.from_code_step(
            task_id, step_key, name=body.name, triggers=body.triggers,
            skill_id=body.skill_id)
    except (KeyError, ValueError) as e:
        raise HTTPException(422, str(e))
    plat.events.publish(task_id, {"type": "skill.suggested",
                                  "skill_id": skill.id})
    return skill.info()
