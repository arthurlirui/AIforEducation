"""replan — 失败重规划: 确定性重试(默认) / LLM 修订(可选).

确定性策略: 丢弃已成功步骤, 失败步骤 retry+1 (超额度放弃),
未执行步骤保留; 指向已成功步骤的 $占位符替换为实际产物 id (不重复计算).
"""

from __future__ import annotations

import json
from typing import Any

from ..plan import PlanSpec, topo_order, validate_plan
from ..registry import Registry
from ..skills.loader import SkillIndex

MAX_RETRY = 1


def substitute_outputs(params: Any, outputs: dict[str, dict]) -> Any:
    """把 params 中指向已完成步骤的 $占位符替换为实际产物; 其余保留."""
    if isinstance(params, str) and params.startswith("$"):
        parts = params.lstrip("$").split(".")
        key = parts[0]
        if key in outputs:
            out = outputs[key]
            if len(parts) == 1 or parts[1] == "result":
                return out.get("result")
            if parts[1] == "outputs" and len(parts) == 3:
                # M12: 畸形占位符 ($s1.outputs.foo) 不抛裸 ValueError
                try:
                    idx = int(parts[2])
                except ValueError:
                    return params
                lst = out.get("outputs") or []
                if idx < len(lst):
                    return lst[idx]
        return params
    if isinstance(params, dict):
        return {k: substitute_outputs(v, outputs) for k, v in params.items()}
    if isinstance(params, list):
        return [substitute_outputs(v, outputs) for v in params]
    return params


def build_replan(store, registry: Registry, skills: SkillIndex | None,
                 task_id: str, llm_agent=None) -> PlanSpec | None:
    """构造失败任务的重规划草稿; 无可重试内容返回 None."""
    task = store.get_task(task_id)
    if task is None or task["status"] != "failed":
        return None
    plan_row = store.get_plan(task["plan_id"])
    if plan_row is None:
        return None
    spec = PlanSpec.model_validate(json.loads(plan_row["spec_json"]))
    steps_by_key = {s["key"]: s for s in store.get_steps(task_id)}
    outputs: dict[str, dict] = {}
    for key, row in steps_by_key.items():
        if row["status"] == "succeeded" and row["output_json"]:
            outputs[key] = json.loads(row["output_json"])
    failed_key = next((k for k, s in steps_by_key.items()
                       if s["status"] == "failed"), None)

    # LLM 修订路径
    if llm_agent is not None:
        failure = {"key": failed_key,
                   "error": task.get("error"),
                   "step": {failed_key: steps_by_key[failed_key]}
                   if failed_key else {}}
        try:
            result = llm_agent.replan(spec.intent, spec, failure, outputs)
        except Exception:
            result = None
        if result is not None and getattr(result, "kind", "") == "draft_plan" \
                and result.plan is not None \
                and not validate_plan(result.plan, registry, skills):
            new_spec = result.plan.model_copy(deep=True)
            new_spec.explanation = f"[LLM 重规划] {new_spec.explanation}"
            return new_spec

    # 确定性路径: 重试失败步骤 + 保留未执行步骤
    kept, kept_keys = [], set()
    for step in topo_order(spec.steps):
        status = steps_by_key.get(step.key, {}).get("status", "queued")
        if status == "succeeded":
            continue
        new_step = step.model_copy(deep=True)
        if status == "failed":
            if step.retry >= MAX_RETRY:
                return None
            new_step.retry = step.retry + 1
        new_step.params = substitute_outputs(new_step.params, outputs)
        new_step.depends_on = [d for d in new_step.depends_on
                               if d not in outputs]
        kept.append(new_step)
        kept_keys.add(new_step.key)
    if not kept:
        return None
    # 保留的依赖必须都在 kept 里, 否则视为计划损坏
    for step in kept:
        for dep in step.depends_on:
            if dep not in kept_keys:
                return None
    return PlanSpec(
        intent=spec.intent,
        explanation=f"重规划: 重试 {failed_key}, 复用已成功步骤产物 "
                    f"{sorted(outputs)}。",
        steps=kept)
