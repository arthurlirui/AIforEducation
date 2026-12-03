"""crystallizer — 动态沉淀: 成功的 code 步 → 可复用技能 (能力飞轮核心).

从已完成任务的 code 步提取: 生成源码(=技能脚本) + 参数 schema(类型推断,
工件引用参数标记为 inputs) + 触发词(调用方给定或取意图), 打包成技能目录
并注册进 SkillIndex. 契约与技能脚本一致 (params.json / in/ / out/),
因为沙箱的 run_source 已按同一契约物化工件参数.

H1 修复 (2026-12-04): schema 推断基于 steps.params_json 里**执行期解析
后**的参数 (executor 在 resolve_params 后持久化), 而非 plan spec 的
原始参数 — 后者仍含 "$s1.result" 占位符, 会被推断成普通 string,
工件参数漏出 inputs, 沉淀出的技能运行时必然崩溃.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from ..plan import PlanSpec
from ..skills.loader import Skill, SkillManifest, SkillRuntime

_HEX64 = re.compile(r"^[0-9a-f]{64}$")

#: 源码 import 顶层名 → pip 包名 (仅平台已知运行时; 标准库不进 packages)
_PIP_NAMES = {"PIL": "Pillow", "cv2": "opencv-python",
              "skimage": "scikit-image"}
_KNOWN_RUNTIME = {"numpy", "PIL", "cv2", "scipy", "skimage"}


def _infer_packages(source: str) -> list[str]:
    """从源码 import 推断 runtime.packages (L4 修复: 旧实现硬编码
    ["Pillow"], 即使源码实际只用 numpy/cv2)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    tops: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            tops.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                and node.module:
            tops.add(node.module.split(".")[0])
    return sorted(_PIP_NAMES.get(t, t)
                  for t in tops if t in _KNOWN_RUNTIME)


def _infer_schema(params: dict, artifacts) -> tuple[dict, list[str]]:
    """从实际参数值推断 JSON Schema 子集; 返回 (schema, 工件参数名)."""
    props: dict[str, dict] = {}
    inputs: list[str] = []
    for key, value in params.items():
        if isinstance(value, bool):
            props[key] = {"type": "boolean"}
        elif isinstance(value, int):
            props[key] = {"type": "integer"}
        elif isinstance(value, float):
            props[key] = {"type": "number"}
        elif isinstance(value, str):
            if _HEX64.match(value) and artifacts.exists(value):
                props[key] = {"type": "string", "description": "输入工件 id"}
                inputs.append(key)
            else:
                props[key] = {"type": "string"}
        else:
            props[key] = {"type": "string",
                          "description": f"原值类型 {type(value).__name__}"}
    schema = {"type": "object", "required": list(params.keys()),
              "properties": props}
    return schema, inputs


class Crystallizer:
    def __init__(self, skills, root: Path, store, artifacts):
        self.skills = skills
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.store = store
        self.artifacts = artifacts

    def from_code_step(self, task_id: str, step_key: str, *,
                       name: str | None = None,
                       triggers: list[str] | None = None,
                       skill_id: str | None = None) -> Skill:
        """把任务的 code 步沉淀为技能; 返回已注册的 Skill."""
        task = self.store.get_task(task_id)
        if task is None:
            raise KeyError(f"任务不存在: {task_id}")
        if task["status"] != "succeeded":
            raise ValueError(f"仅成功的任务可沉淀 (当前 {task['status']})")
        plan_row = self.store.get_plan(task["plan_id"])
        spec = PlanSpec.model_validate(json.loads(plan_row["spec_json"]))
        step = next((s for s in spec.steps if s.key == step_key), None)
        if step is None:
            raise KeyError(f"步骤不存在: {step_key}")
        if step.kind != "code":
            raise ValueError(f"仅 code 步可沉淀 (当前 kind={step.kind})")
        steps_by_key = {s["key"]: s for s in self.store.get_steps(task_id)}
        if steps_by_key[step_key]["status"] != "succeeded":
            raise ValueError("该 code 步未成功")

        # H1: 优先用执行期解析后的参数 (steps.params_json); 旧任务/
        # 缺失时回退 plan spec 原始 params (可能含 $ref 占位符, 推断
        # 会漏 inputs — 只作兼容回退, 不再是主路径)
        step_row = steps_by_key[step_key]
        resolved = None
        if "params_json" in step_row.keys() and step_row["params_json"]:
            try:
                resolved = json.loads(step_row["params_json"])
            except (TypeError, ValueError):
                resolved = None
        if resolved is None:
            resolved = step.params
        schema, inputs = _infer_schema(resolved, self.artifacts)
        sid = skill_id or f"cryst.{task_id.replace('task_', '')[:8]}.{step_key}"
        if not re.fullmatch(r"[a-z][a-z0-9.]*", sid):
            raise ValueError(f"技能 id 不合法: {sid!r} (小写字母数字点)")
        if self.skills.get(sid) is not None:
            raise ValueError(f"技能 id 已存在: {sid}")

        skill_dir = self.root / sid.replace(".", "-")
        skill_dir.mkdir(parents=True, exist_ok=True)
        (skill_dir / "scripts").mkdir(exist_ok=True)
        (skill_dir / "scripts" / "run.py").write_text(
            step.source or "", encoding="utf-8")

        manifest = SkillManifest(
            id=sid,
            name=name or f"沉淀技能 {sid}",
            version="0.1.0",
            description=f"由任务 {task_id} 的 code 步 {step_key} 沉淀; "
                        f"原始意图: {spec.intent[:80]}",
            triggers=triggers or ([spec.intent] if len(spec.intent) <= 16
                                  else []),
            category="crystallized",
            entry="scripts/run.py",
            inputs=inputs,
            params_schema=schema,
            runtime=SkillRuntime(packages=_infer_packages(step.source or ""),
                                 device="cpu"),
            permission="confirm",
            origin="crystallized")
        (skill_dir / "skill.json").write_text(
            json.dumps(manifest.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8")
        (skill_dir / "SKILL.md").write_text(
            f"# {manifest.name}\n\n"
            f"由动态接管沉淀而来 (任务 {task_id} 步骤 {step_key})。\n\n"
            f"## 原始意图\n{spec.intent}\n\n"
            f"## 触发词\n{', '.join(manifest.triggers) or '(待补充)'}\n\n"
            f"## 参数\n见 skill.json 的 params_schema; "
            f"工件输入: {', '.join(inputs) or '无'}。\n",
            encoding="utf-8")

        skill = Skill(manifest, skill_dir)
        skill.entry_path()                     # 自检: 脚本就位
        self.skills.register(skill)
        return skill
