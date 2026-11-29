"""router — 规则路由: 意图关键词 → 单步计划直通, 零 LLM 成本.

批次3 交付基线 RuleAgent; 批次6 在其上叠加技能匹配与 LLM 运行时.
"""

from __future__ import annotations

from ..plan import PlanResult, PlanSpec, PlanStep
from ..registry import Registry


def _required_fields(spec) -> list[str]:
    """工具必填参数名 (用于追问提示)."""
    schema = spec.input_model.model_json_schema()
    return sorted(schema.get("required", []))


class RuleAgent:
    """规则路由基线: registry examples 关键词命中 → 单工具单步计划.

    - 命中且空参数即可通过校验 → draft_plan (可直通执行)
    - 命中但缺少必填参数 → need_clarification (列出待补参数, 前端渲染表单)
    - 未命中 → need_clarification (由上层决定是否升级到 LLM 运行时)
    """

    name = "rule"

    def __init__(self, registry: Registry, skills=None):
        self.registry = registry
        self.skills = skills          # 批次6 注入 SkillIndex

    def plan(self, intent: str, session_id: str = "",
             context: dict | None = None) -> PlanResult:
        tool_id = self.registry.match_examples(intent)
        if tool_id is None:
            return PlanResult(
                kind="need_clarification",
                question="没有匹配到已注册的算法工具, 请在算法广场手动选择, "
                         "或描述得更具体一些.",
                options=self.registry.ids()[:10])
        spec = self.registry.require(tool_id)
        missing = _required_fields(spec)
        if missing:
            return PlanResult(
                kind="need_clarification",
                question=f"命中工具 {spec.name} ({tool_id}), "
                         f"请补充参数: {', '.join(missing)}",
                options=[tool_id])
        return PlanResult(
            kind="draft_plan",
            plan=PlanSpec(
                intent=intent,
                explanation=f"规则路由命中工具 {spec.name} ({tool_id})。",
                steps=[PlanStep(key="s1", kind="tool", tool=tool_id,
                                params={})],
            ),
        )
