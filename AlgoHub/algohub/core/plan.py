"""plan — PlanSpec 计划模型 + 校验 + 占位符解析 + 拓扑排序.

Agent 的唯一产物是数据不是代码; LLM 输出必经 validate_plan 强校验.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, field_validator

if TYPE_CHECKING:  # pragma: no cover
    from .registry import Registry
    from .skills.loader import SkillIndex

StepKind = Literal["tool", "skill", "code", "cli"]


class PlanStep(BaseModel):
    key: str = Field(min_length=1)
    kind: StepKind = "tool"
    tool: str | None = None
    skill: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    source: str | None = None          # kind=code: 生成的 Python 源码
    cli: list[str] | None = None       # kind=cli: 白名单可执行文件 + 参数
    depends_on: list[str] = Field(default_factory=list)
    retry: int = 0

    def target(self) -> str:
        """步骤目标 id (工具或技能)."""
        return self.tool or self.skill or ""


class PlanSpec(BaseModel):
    intent: str
    steps: list[PlanStep]
    explanation: str = ""
    confidence: float = 1.0

    @field_validator("steps")
    @classmethod
    def _steps_nonempty_unique(cls, v: list[PlanStep]) -> list[PlanStep]:
        if not v:
            raise ValueError("计划至少包含一个步骤")
        keys = [s.key for s in v]
        if len(set(keys)) != len(keys):
            raise ValueError(f"步骤 key 重复: {keys}")
        return v


class PlanResult(BaseModel):
    """/api/plan 统一响应: 计划草稿 / 追问 / 直接回答."""

    kind: Literal["draft_plan", "need_clarification", "direct_answer"]
    plan: PlanSpec | None = None
    question: str | None = None
    options: list[str] = Field(default_factory=list)
    text: str | None = None


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------

_PLACEHOLDER_DUMMY = "0" * 64


def sanitize_placeholders(obj: Any) -> Any:
    """把 "$step.xxx" 占位符替换为 dummy, 让 schema 校验可先通过."""
    if isinstance(obj, str) and obj.startswith("$"):
        return _PLACEHOLDER_DUMMY
    if isinstance(obj, dict):
        return {k: sanitize_placeholders(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_placeholders(v) for v in obj]
    return obj


def topo_order(steps: list[PlanStep]) -> list[PlanStep]:
    """Kahn 拓扑排序; 有环或依赖缺失抛 ValueError."""
    by_key = {s.key: s for s in steps}
    indeg = {s.key: 0 for s in steps}
    children: dict[str, list[str]] = {s.key: [] for s in steps}
    for s in steps:
        for dep in s.depends_on:
            if dep not in by_key:
                raise ValueError(f"步骤 {s.key} 依赖不存在的步骤 {dep}")
            indeg[s.key] += 1
            children[dep].append(s.key)
    queue = [k for k, d in indeg.items() if d == 0]
    ordered: list[PlanStep] = []
    while queue:
        k = queue.pop(0)
        ordered.append(by_key[k])
        for c in children[k]:
            indeg[c] -= 1
            if indeg[c] == 0:
                queue.append(c)
    if len(ordered) != len(steps):
        raise ValueError("计划存在循环依赖")
    return ordered


def collect_refs(obj: Any) -> list[str]:
    """递归收集 params 中的 "$step.xxx" 占位符引用."""
    if isinstance(obj, str) and obj.startswith("$"):
        return [obj]
    if isinstance(obj, dict):
        out: list[str] = []
        for v in obj.values():
            out.extend(collect_refs(v))
        return out
    if isinstance(obj, list):
        out = []
        for v in obj:
            out.extend(collect_refs(v))
        return out
    return []


def validate_plan(spec: PlanSpec, registry: "Registry",
                  skill_index: "SkillIndex | None" = None) -> list[str]:
    """返回错误列表 (空列表 = 合法); 不抛异常, 便于修复循环回报给 LLM."""
    errors: list[str] = []
    for step in spec.steps:
        if step.kind == "tool":
            algo = registry.get(step.tool or "")
            if algo is None:
                errors.append(f"步骤 {step.key}: 未知工具 {step.tool!r}")
                continue
            try:
                algo.input_model.model_validate(
                    sanitize_placeholders(step.params))
            except Exception as e:
                errors.append(f"步骤 {step.key}: 参数校验失败 — {e}")
        elif step.kind == "skill":
            if skill_index is None:
                errors.append(f"步骤 {step.key}: 技能系统未启用")
            elif skill_index.get(step.skill or "") is None:
                errors.append(f"步骤 {step.key}: 未知技能 {step.skill!r}")
            elif skill_index.validate_params(step.skill or "",
                                             step.params) is not None:
                errors.append(
                    f"步骤 {step.key}: 技能参数校验失败 — "
                    f"{skill_index.validate_params(step.skill or '', step.params)}")
        elif step.kind == "code":
            if not (step.source or "").strip():
                errors.append(f"步骤 {step.key}: code 步缺少源码")
        elif step.kind == "cli":
            if not step.cli:
                errors.append(f"步骤 {step.key}: cli 步缺少命令")
        # H4 (2026-12-04): $ref ↔ depends_on 一致性 — 引用上游产物却未
        # 声明依赖时, 拓扑序不保证被引用步骤先执行, 运行期才会以难以
        # 定位的 KeyError 爆炸; 校验期给出可修复的明确错误
        for ref in collect_refs(step.params):
            dep = ref.lstrip("$").split(".")[0]
            if dep == step.key:
                errors.append(f"步骤 {step.key}: 参数引用自身 {ref}")
            elif dep not in step.depends_on:
                errors.append(f"步骤 {step.key}: 参数引用 {ref} "
                              f"但未在 depends_on 声明 '{dep}'")
    try:
        topo_order(spec.steps)
    except ValueError as e:
        errors.append(str(e))
    return errors


# ---------------------------------------------------------------------------
# 占位符解析 (执行期)
# ---------------------------------------------------------------------------

def _lookup(ref: str, results: dict[str, dict]) -> Any:
    """解析 "$step.result" / "$step.outputs.1" 引用."""
    parts = ref.lstrip("$").split(".")
    key, attr = parts[0], parts[1] if len(parts) > 1 else "result"
    if key not in results:
        raise KeyError(f"占位符引用了未完成/不存在的步骤: {ref}")
    out = results[key]
    if attr == "result":
        return out.get("result")
    if attr == "outputs" and len(parts) == 3:
        try:
            idx = int(parts[2])
        except ValueError:
            # M12: 畸形占位符 ($s1.outputs.foo) 不再抛裸 ValueError
            raise KeyError(f"不支持的占位符: {ref}")
        outputs = out.get("outputs") or []
        if idx >= len(outputs):
            raise KeyError(f"占位符索引越界: {ref} (共 {len(outputs)} 个输出)")
        return outputs[idx]
    raise KeyError(f"不支持的占位符: {ref}")


def resolve_params(params: Any, results: dict[str, dict]) -> Any:
    """递归替换 params 中的 "$step.xxx" 为上游产物 (artifact id)."""
    if isinstance(params, str) and params.startswith("$"):
        return _lookup(params, results)
    if isinstance(params, dict):
        return {k: resolve_params(v, results) for k, v in params.items()}
    if isinstance(params, list):
        return [resolve_params(v, results) for v in params]
    return params
