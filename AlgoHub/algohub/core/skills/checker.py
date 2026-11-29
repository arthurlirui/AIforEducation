"""checker — 技能导入静态安全检查 (供应链防线).

社区/手工技能安装前必须通过: manifest 解析 + 入口脚本 AST 扫描
(import 白名单 = 生成代码白名单 ∪ manifest 声明的包 + 危险调用黑名单).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

from ..sandbox.ast_check import DANGEROUS_CALLS, IMPORT_ALLOWLIST, _dotted
from .loader import SkillManifest

#: 技能脚本额外的标准库白名单 (相比生成代码放宽: 允许 os 路径工具)
SKILL_EXTRA_ALLOWLIST = {"os", "sys", "glob", "tempfile", "shutil", "argparse",
                         "logging", "warnings", "abc", "enum", "dataclasses"}


def check_skill_dir(dir_path: Path) -> dict:
    """返回 {"ok", "errors", "warnings", "manifest"}."""
    errors: list[str] = []
    warnings: list[str] = []
    mf = dir_path / "skill.json"
    if not mf.is_file():
        return {"ok": False, "errors": ["缺少 skill.json"], "warnings": [],
                "manifest": None}
    try:
        manifest = SkillManifest.model_validate(
            json.loads(mf.read_text(encoding="utf-8")))
    except Exception as e:
        return {"ok": False, "errors": [f"manifest 解析失败: {e}"],
                "warnings": [], "manifest": None}

    entry = dir_path / manifest.entry
    if not entry.is_file():
        errors.append(f"入口脚本缺失: {manifest.entry}")

    allow = IMPORT_ALLOWLIST | SKILL_EXTRA_ALLOWLIST | \
        {p.split(".")[0] for p in manifest.runtime.packages}
    for script in sorted((dir_path / "scripts").glob("*.py")) \
            if (dir_path / "scripts").is_dir() else [entry] if entry.is_file() else []:
        errors.extend(_scan_script(script, allow))
    if manifest.permission == "auto" and manifest.origin == "community":
        warnings.append("社区技能声明 permission=auto, 建议先以 confirm 运行")
    return {"ok": not errors, "errors": errors, "warnings": warnings,
            "manifest": manifest.model_dump()}


def _scan_script(script: Path, allow: set[str]) -> list[str]:
    errors: list[str] = []
    try:
        tree = ast.parse(script.read_text(encoding="utf-8"))
    except SyntaxError as e:
        return [f"{script.name}: 语法错误 {e}"]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in allow:
                    errors.append(f"{script.name}: 疑似未声明 import "
                                  f"{alias.name}")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if node.level == 0 and top not in allow:
                errors.append(f"{script.name}: 疑似未声明 import "
                              f"from {node.module}")
        elif isinstance(node, ast.Call):
            name = _dotted(node.func)
            if name in DANGEROUS_CALLS or \
                    any(name.startswith(p + ".") for p in DANGEROUS_CALLS):
                errors.append(f"{script.name}: 危险调用 {name}()")
    return errors
