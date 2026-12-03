"""loader — 技能清单/加载/触发词匹配/参数校验.

目录约定 (与开源 SKILL.md 生态兼容):
    skills/<skill-dir>/skill.json   manifest (本文件 SkillManifest)
    skills/<skill-dir>/SKILL.md     Agent 指令
    skills/<skill-dir>/scripts/     参数化脚本 (入口由 manifest.entry 指定)
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from pydantic import BaseModel, Field


class SkillRuntime(BaseModel):
    packages: list[str] = Field(default_factory=list)
    device: str = "cpu"
    typical_seconds: list[int] = Field(default_factory=lambda: [1, 30])


class SkillManifest(BaseModel):
    id: str
    name: str
    version: str = "1.0.0"
    description: str = ""
    triggers: list[str] = Field(default_factory=list)
    category: str = ""
    entry: str = "scripts/run.py"
    inputs: list[str] = Field(default_factory=list)   # 值为工件 id 的参数名
    params_schema: dict = Field(default_factory=dict)  # JSON Schema (子集)
    runtime: SkillRuntime = Field(default_factory=SkillRuntime)
    permission: str = "confirm"      # auto | confirm
    origin: str = "builtin"          # builtin | community | crystallized | manual


class Skill:
    def __init__(self, manifest: SkillManifest, root: Path):
        self.manifest = manifest
        self.root = root

    @property
    def id(self) -> str:
        return self.manifest.id

    def entry_path(self) -> Path:
        p = self.root / self.manifest.entry
        if not p.is_file():
            raise FileNotFoundError(
                f"技能 {self.id} 入口脚本缺失: {p}")
        return p

    def info(self) -> dict:
        m = self.manifest
        return {"id": m.id, "name": m.name, "version": m.version,
                "description": m.description, "triggers": m.triggers,
                "category": m.category, "inputs": m.inputs,
                "params_schema": m.params_schema, "permission": m.permission,
                "origin": m.origin, "runtime": m.runtime.model_dump()}


# ---------------------------------------------------------------------------
# JSON Schema 子集校验 (required / type / enum / minimum / maximum)
# ---------------------------------------------------------------------------

_TYPES = {"string": str, "integer": int, "number": (int, float),
          "boolean": bool, "array": list, "object": dict}


def validate_json_schema(params: dict, schema: dict) -> str | None:
    """返回错误描述; None = 通过. 只实现技能参数所需的 schema 子集."""
    if not isinstance(params, dict):
        return f"参数须为 object, 实际为 {type(params).__name__}"
    for req in schema.get("required", []):
        if req not in params:
            return f"缺少必填参数: {req}"
    props = schema.get("properties", {})
    for key, value in params.items():
        if key not in props:
            continue  # 未声明的键放行 (便于扩展)
        spec = props[key] or {}
        expected = spec.get("type")
        if expected:
            py = _TYPES.get(expected)
            if py is int and isinstance(value, bool):
                return f"参数 {key} 须为 integer, 实际为 boolean"
            if py is not None and not isinstance(value, py):
                return (f"参数 {key} 须为 {expected}, "
                        f"实际为 {type(value).__name__}")
        if "enum" in spec and value not in spec["enum"]:
            return f"参数 {key} 取值 {value!r} 不在允许范围 {spec['enum']}"
        if "minimum" in spec and isinstance(value, (int, float)) \
                and value < spec["minimum"]:
            return f"参数 {key}={value} 低于最小值 {spec['minimum']}"
        if "maximum" in spec and isinstance(value, (int, float)) \
                and value > spec["maximum"]:
            return f"参数 {key}={value} 超过最大值 {spec['maximum']}"
    return None


class SkillIndex:
    """技能注册表: 目录加载 / 触发词匹配 / 参数校验."""

    def __init__(self):
        self._skills: dict[str, Skill] = {}
        self.failures: dict[str, str] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------- 加载
    def load_dirs(self, dirs: list[str | Path]) -> None:
        for d in dirs:
            self.load_dir(Path(d))

    def load_dir(self, dir_path: Path) -> None:
        if not dir_path.is_dir():
            self.failures[str(dir_path)] = "目录不存在"
            return
        for sub in sorted(dir_path.iterdir()):
            if not sub.is_dir():
                continue
            mf = sub / "skill.json"
            if not mf.is_file():
                continue
            try:
                manifest = SkillManifest.model_validate(
                    json.loads(mf.read_text(encoding="utf-8")))
                skill = Skill(manifest, sub)
                skill.entry_path()            # 入口缺失 → 加载失败
                with self._lock:
                    self._skills[manifest.id] = skill
                    # M8: 加载成功清掉该目录此前的失败记录 (旧实现
                    # failures 永不清理, 回滚重装后残留陈旧错误)
                    self.failures.pop(sub.name, None)
            except Exception as e:
                self.failures[sub.name] = f"{type(e).__name__}: {e}"

    # ------------------------------------------------------------- 查询
    # M7 (2026-12-04): 读路径全部先在锁内做快照 — 旧实现无锁迭代
    # _skills.values(), 与 crystallize 的运行时 register() 并发时抛
    # "dictionary changed size during iteration" (500)
    def register(self, skill: Skill) -> None:
        """运行时注册 (动态沉淀的技能不经目录加载)."""
        with self._lock:
            self._skills[skill.id] = skill

    def get(self, skill_id: str) -> Skill | None:
        return self._skills.get(skill_id)

    def require(self, skill_id: str) -> Skill:
        s = self.get(skill_id)
        if s is None:
            raise KeyError(f"未知技能: {skill_id}")
        return s

    def list(self) -> list[dict]:
        with self._lock:
            skills = list(self._skills.values())
        return [s.info() for s in skills]

    def ids(self) -> list[str]:
        with self._lock:
            return list(self._skills.keys())

    def match_triggers(self, text: str) -> str | None:
        """触发词子串匹配 (规则路由的技能层)."""
        low = text.strip().lower()
        if not low:
            return None
        with self._lock:
            skills = list(self._skills.values())
        for skill in skills:
            for trig in skill.manifest.triggers:
                if trig and trig.lower() in low:
                    return skill.id
        return None

    def validate_params(self, skill_id: str, params: dict) -> str | None:
        skill = self.require(skill_id)
        return validate_json_schema(
            params, skill.manifest.params_schema or
            {"type": "object", "properties": {}})
