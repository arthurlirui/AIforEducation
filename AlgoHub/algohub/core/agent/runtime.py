"""runtime — Agent 运行时: 可替换协议 + 分层实现 (规则→技能→LLM).

开源框架 (Pydantic AI) 只作为 LLM 层的可选实现被封装在
PydanticAIRuntime 里; 领域件 (注册表/技能/工件/沙箱) 全部自研.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..plan import PlanResult, PlanSpec, PlanStep, validate_plan
from ..registry import Registry
from ..skills.loader import Skill, SkillIndex

#: 参数名启发式: 这些名字的必填参数视为"输入工件", 可从上下文自动填充
ARTIFACT_PARAM_NAMES = {"image", "img", "photo", "file", "input", "picture"}


@runtime_checkable
class AgentRuntime(Protocol):
    """Agent 运行时协议; platform.agent 与 /sessions/{sid}/plan 依赖此接口."""

    name: str

    def plan(self, intent: str, session_id: str = "",
             context: dict | None = None) -> PlanResult: ...


# ---------------------------------------------------------------------------
# 上下文自动填充
# ---------------------------------------------------------------------------

def _context_artifacts(context: dict | None) -> list[str]:
    ctx = context or {}
    arts = ctx.get("artifacts") or []
    return [a for a in arts if isinstance(a, str)]


def _autofill_tool(spec, context: dict | None) -> tuple[dict, list[str]]:
    """T1 工具参数填充: 工件型必填参数取上下文首个工件; 返回 (params, 缺失)."""
    required = spec.input_model.model_json_schema().get("required", [])
    arts = _context_artifacts(context)
    params: dict = {}
    missing: list[str] = []
    for name in required:
        if name.lower() in ARTIFACT_PARAM_NAMES and arts:
            params[name] = arts[0]
        else:
            missing.append(name)
    return params, missing


def _autofill_skill(skill: Skill, context: dict | None) -> tuple[dict, list[str]]:
    """T2 技能参数填充: inputs 型必填参数取上下文工件, 其余填 schema 默认值."""
    schema = skill.manifest.params_schema or {}
    required = schema.get("required", [])
    arts = _context_artifacts(context)
    params: dict = {}
    missing: list[str] = []
    for name in required:
        if (name in skill.manifest.inputs
                or name.lower() in ARTIFACT_PARAM_NAMES):
            if arts:
                params[name] = arts[0]
            else:
                missing.append(name)
        else:
            missing.append(name)
    for key, prop in (schema.get("properties") or {}).items():
        if key not in params and isinstance(prop, dict) \
                and "default" in prop:
            params[key] = prop["default"]
    return params, missing


def _clarify(question: str, options: list[str]) -> PlanResult:
    return PlanResult(kind="need_clarification", question=question,
                      options=options)


# ---------------------------------------------------------------------------
# 分层 Agent: 规则(T1) → 技能触发词(T2) → LLM(T3, 可选) → 追问兜底
# ---------------------------------------------------------------------------

class LayeredAgent:
    """平台默认 Agent; llm 为 None 时退化为纯规则路由 (零成本)."""

    name = "layered"

    def __init__(self, registry: Registry, skills: SkillIndex | None = None,
                 llm=None):
        self.registry = registry
        self.skills = skills
        self.llm = llm              # 须实现 plan/repair (如 PydanticAIRuntime)

    # ------------------------------------------------------------- 主路径
    def plan(self, intent: str, session_id: str = "",
             context: dict | None = None) -> PlanResult:
        # T1: 注册表 examples 关键词
        tool_id = self.registry.match_examples(intent)
        if tool_id:
            spec = self.registry.require(tool_id)
            params, missing = _autofill_tool(spec, context)
            if not missing:
                return PlanResult(kind="draft_plan", plan=PlanSpec(
                    intent=intent,
                    explanation=f"命中工具 {spec.name} ({tool_id})。",
                    steps=[PlanStep(key="s1", kind="tool", tool=tool_id,
                                    params=params)]))
            return _clarify(
                f"命中工具 {spec.name} ({tool_id}), 请补充参数: "
                f"{', '.join(missing)}", [tool_id])

        # T2: 技能触发词
        if self.skills is not None:
            skill_id = self.skills.match_triggers(intent)
            if skill_id:
                skill = self.skills.require(skill_id)
                params, missing = _autofill_skill(skill, context)
                if not missing:
                    err = self.skills.validate_params(skill_id, params)
                    if err is None:
                        return PlanResult(kind="draft_plan", plan=PlanSpec(
                            intent=intent,
                            explanation=f"命中技能 {skill.manifest.name} "
                                        f"({skill_id})。",
                            steps=[PlanStep(key="s1", kind="skill",
                                            skill=skill_id,
                                            params=params)]))
                    missing = [err]
                return _clarify(
                    f"命中技能 {skill.manifest.name} ({skill_id}), "
                    f"请补充: {'; '.join(missing)}", [skill_id])

        # T3: LLM 编排 (含校验修复循环)
        if self.llm is not None:
            result = self.llm.plan(intent, session_id, context)
            for _ in range(3):          # 1 次生成 + 最多 2 次修复
                if result.kind != "draft_plan" or result.plan is None:
                    # direct_answer 始终透传; 带选项的追问透传;
                    # 无选项的追问(如脚本用尽)落到兜底
                    if result.kind == "direct_answer" or (
                            result.kind == "need_clarification"
                            and result.options):
                        return result
                    break
                errors = validate_plan(result.plan, self.registry,
                                       self.skills)
                if not errors:
                    return result
                repaired = self.llm.repair(intent, errors, result.plan,
                                            context)
                if repaired is None:
                    break
                result = repaired
            if result.kind == "draft_plan" and result.plan is not None \
                    and not validate_plan(result.plan, self.registry,
                                          self.skills):
                return result

        # 兜底: 列出全部能力引导用户
        options = self.registry.ids() + \
            (self.skills.ids() if self.skills else [])
        return _clarify(
            "没有匹配到已注册的工具或技能; 可在算法广场手动选择, "
            "或换一种说法描述任务。", options[:20])

    # ------------------------------------------------------------- 重规划
    def replan(self, intent: str, spec: PlanSpec, failure: dict,
               outputs: dict, context: dict | None = None
               ) -> PlanResult | None:
        """LLM 参与的失败重规划; 纯规则模式下由 replan.build_replan 兜底."""
        if self.llm is None:
            return None
        if not hasattr(self.llm, "replan"):
            return None
        return self.llm.replan(intent, spec, failure, outputs, context)


# ---------------------------------------------------------------------------
# 脚本化 LLM (测试用 mock): 按序弹出预设响应, 覆盖 正常/修复/replan 分支
# ---------------------------------------------------------------------------

class ScriptedLLMRuntime:
    name = "scripted-llm"

    def __init__(self, responses: list):
        self._responses = [
            r if isinstance(r, PlanResult) else PlanResult.model_validate(r)
            for r in responses]

    def _pop(self) -> PlanResult:
        if not self._responses:
            return PlanResult(kind="need_clarification",
                              question="脚本化响应已用尽")
        return self._responses.pop(0)

    def plan(self, intent: str, session_id: str = "",
             context: dict | None = None) -> PlanResult:
        return self._pop()

    def repair(self, intent: str, errors: list[str], prev: PlanSpec,
               context: dict | None = None) -> PlanResult | None:
        return self._pop()

    def replan(self, intent: str, spec: PlanSpec, failure: dict,
               outputs: dict, context: dict | None = None) -> PlanResult:
        return self._pop()


# ---------------------------------------------------------------------------
# Pydantic AI 运行时 (可选依赖; OpenAI-compatible 端点直连 GLM 等)
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """你是 AlgoHub 算法中台的编排 Agent。你只能输出 PlanSpec JSON:
- steps[].kind 取值 tool / skill / code / cli;
- tool/skill 必须使用下方能力清单里存在的 id, 参数遵守其 schema;
- 工件引用使用字符串 "$<step>.result" 或 "$<step>.outputs.<n>" 表示上游产物,
  或直接使用上下文中给出的工件 id;
- 单步能完成的不要拆多步; 界面没有的能力可用 code 步生成 Python
  (只允许 numpy/PIL/cv2/scipy/skimage 与标准库安全模块, 读写限于
  params.json / in/ / out/, 禁止网络与子进程);
- 不确定就返回 need_clarification。每次计划必须给中文 explanation。
"""


def build_catalog_text(registry: Registry, skills: SkillIndex | None) -> str:
    lines = ["## 已注册工具 (kind=tool)"]
    for info in registry.tool_infos():
        lines.append(f"- {info['id']}: {info['description'] or info['name']}"
                     f" | 参数: {info['input_schema'].get('properties', {})}")
    if skills is not None:
        lines.append("## 已注册技能 (kind=skill)")
        for s in skills.list():
            lines.append(f"- {s['id']}: {s['description'] or s['name']}"
                         f" | 参数: {s['params_schema']}")
    return "\n".join(lines)


class PydanticAIRuntime:
    """LLM 层的 Pydantic AI 实现; 未安装时构造抛 RuntimeError 并降级."""

    name = "pydantic-ai"

    def __init__(self, llm_cfg, registry: Registry,
                 skills: SkillIndex | None = None):
        try:
            from pydantic_ai import Agent
            from pydantic_ai.models.openai import OpenAIChatModel
            from pydantic_ai.providers.openai import OpenAIProvider
        except ImportError as e:
            raise RuntimeError(
                "Pydantic AI 未安装; 请 pip install 'algohub[llm]' "
                "或保持 llm.enabled=false 使用纯规则路由") from e
        self.registry = registry
        self.skills = skills
        model = OpenAIChatModel(
            llm_cfg.model,
            provider=OpenAIProvider(base_url=llm_cfg.base_url,
                                    api_key=llm_cfg.api_key()))
        self._agent = Agent(model, output_type=PlanSpec,
                            instructions=_SYSTEM_PROMPT
                            + "\n" + build_catalog_text(registry, skills))

    def _prompt(self, intent: str, context: dict | None) -> str:
        ctx = context or {}
        parts = [f"用户意图: {intent}"]
        if ctx.get("artifacts"):
            parts.append(f"上下文工件 id: {ctx['artifacts']}")
        for k, v in ctx.items():
            if k != "artifacts":
                parts.append(f"{k}: {v}")
        return "\n".join(parts)

    def _run(self, prompt: str) -> PlanResult:
        result = self._agent.run_sync(prompt)
        return PlanResult(kind="draft_plan", plan=result.output,
                          explanation=result.output.explanation)

    def plan(self, intent: str, session_id: str = "",
             context: dict | None = None) -> PlanResult:
        return self._run(self._prompt(intent, context))

    def repair(self, intent: str, errors: list[str], prev: PlanSpec,
               context: dict | None = None) -> PlanResult | None:
        prompt = (self._prompt(intent, context)
                  + f"\n上一次输出未通过校验: {'; '.join(errors)}"
                  + "\n请修正后重新输出完整 PlanSpec。")
        return self._run(prompt)

    def replan(self, intent: str, spec: PlanSpec, failure: dict,
               outputs: dict, context: dict | None = None) -> PlanResult:
        prompt = (self._prompt(intent, context)
                  + f"\n原计划: {spec.model_dump_json()}"
                  + f"\n失败步骤: {failure}"
                  + f"\n已完成步骤产物: {outputs}"
                  + "\n请给出修正后的完整 PlanSpec (可复用已完成产物)。")
        return self._run(prompt)
