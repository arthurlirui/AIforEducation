"""checker — 技能导入静态安全检查 (供应链防线).

社区/手工技能安装前必须通过: manifest 解析 + 目录内**全部** .py 文件
AST 扫描 (import 白名单 = 生成代码白名单 ∪ manifest 声明的包 +
危险调用/dunder/路径字面量黑名单).

2026-12-04 加固 (C2): 旧实现只扫 scripts/*.py, 技能根目录下的其他
.py 模块完全不在扫描范围; 现改为 rglob 全目录扫描. 运行期另有
runner.check_runtime 每次执行前复检, 收窄导入→运行的 TOCTOU 窗口.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

from ..sandbox.ast_check import IMPORT_ALLOWLIST, _walk_errors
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
    # C2 修复: 扫描技能目录内全部 .py (旧实现只扫 scripts/*.py,
    # 根目录下的 helper 模块完全不在供应链检查范围内)
    scripts = sorted(dir_path.rglob("*.py"))
    if not scripts and entry.is_file():
        scripts = [entry]
    for script in scripts:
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
    # 危险调用 / dunder 属性 / 路径字面量: 与生成代码共用一套扫描
    # (rglob 全目录扫描时错误信息保留脚本名前缀以便定位)
    errors.extend(f"{script.name}: {e}" for e in _walk_errors(tree))
    return errors
