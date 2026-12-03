"""ast_check — LLM 生成代码的执行前静态检查 (强制关卡).

规则:
1. import 白名单 (数值/图像/标准库安全模块)
2. 危险调用黑名单 (进程/网络/动态执行/文件删除/动态属性访问)
3. 危险 dunder 属性链 (``__subclasses__``/``__globals__`` 等逃逸原语)
4. 疑似越出工作区的路径字面量 (绝对路径 / ".." 穿越 / URL scheme)

⚠ 信任边界声明 (2026-12-04 审阅加固): 本检查是**启发式绊线**, 不是
OS 级安全边界 — 沙箱子进程以当前用户完整权限运行, 理论上任何图灵
完备的代码都存在绕过静态检查的构造. 它的价值在于拦截 LLM 的
"顺手"危险输出与最常见的逃逸模式, 让攻击需要刻意构造; approve 一个
code/cli 步骤意味着**信任这段代码本身**, 而不是信任本检查.
"""

from __future__ import annotations

import ast
import re

#: 生成代码允许 import 的顶层模块
IMPORT_ALLOWLIST = {
    # 标准库安全子集
    "math", "json", "io", "base64", "struct", "collections", "itertools",
    "functools", "typing", "time", "random", "statistics", "re", "csv",
    "datetime", "pathlib", "sys", "textwrap", "heapq", "bisect", "copy",
    # 数值/图像 (中台承诺的受限运行时)
    "numpy", "PIL", "cv2", "scipy", "skimage",
}

#: 危险调用前缀 (点分名匹配, 前缀命中即拒绝).
#: 2026-12-04 加固: 动态属性访问原语 (getattr/setattr/delattr/vars/
#: globals/locals) 整体拉黑 — 它们是绕过点分名黑名单的主要载体
#: (``getattr(builtins, "ev" + "al")`` 类构造).
DANGEROUS_CALLS = {
    "os.system", "os.popen", "os.remove", "os.unlink", "os.rmdir",
    "os.rename", "os.mkdir", "os.makedirs", "os.chdir", "os.kill",
    "os.startfile", "subprocess.run", "subprocess.call", "subprocess.Popen",
    "subprocess.check_output", "socket.socket", "requests.get",
    "requests.post", "requests.request", "urllib.request.urlopen",
    "eval", "exec", "compile", "__import__", "shutil.rmtree",
    "getattr", "setattr", "delattr", "vars", "globals", "locals",
    "breakpoint", "input",
}

#: 危险 dunder 属性 — 经典沙箱逃逸链的原语:
#: ``[()].__class__.__base__.__subclasses__()`` / ``f.__globals__`` /
#: ``sys.modules['__main__'].__loader__`` 等. 拦截其中任一环节即断链.
DANGEROUS_ATTRS = {
    "__import__", "__subclasses__", "__base__", "__bases__", "__mro__",
    "__globals__", "__builtins__", "__loader__", "__spec__",
    "__code__", "__closure__", "__reduce__", "__reduce_ex__",
}

#: Windows 盘符 (必须后跟分隔符, 避免 "a:b" 这类合法字符串误伤)
_WIN_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


def _dotted(node: ast.AST) -> str:
    """把 Name/Attribute 链还原为点分名 (a.b.c)."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def _check_path_literal(s: str) -> str | None:
    """疑似越出工作区的路径字面量 → 错误描述."""
    if ".." in s:
        return f"路径字面量包含 '..' 穿越片段: {s!r}"
    if _WIN_DRIVE.match(s):
        return f"疑似绝对路径字面量: {s!r}"
    if "://" in s:
        return f"疑似 URL 字面量: {s!r}"
    if s.startswith("/") and not s.startswith("/in/") \
            and not s.startswith("/out/"):
        return f"疑似绝对路径字面量: {s!r}"
    return None


def _walk_errors(tree: ast.AST) -> list[str]:
    """公共扫描: 危险调用 / dunder 属性 / 路径字面量 (不含 import 白名单).

    供 check_code 与 check_runtime (技能脚本运行期复检) 共用 —
    后者不检查 import (技能的 import 在导入时已按 manifest 白名单
    校验), 只拦截运行前被篡改出的危险行为.
    """
    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _dotted(node.func)
            if name.startswith("builtins."):
                # builtins.eval(...) 直接等价于 eval(...)
                name = name[len("builtins."):]
            if name in DANGEROUS_CALLS or \
                    any(name.startswith(p + ".") for p in DANGEROUS_CALLS):
                errors.append(f"禁止调用: {name}()")
        elif isinstance(node, ast.Attribute):
            if node.attr in DANGEROUS_ATTRS:
                owner = _dotted(node.value) or "<expr>"
                errors.append(
                    f"禁止访问危险属性: {owner}.{node.attr}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            err = _check_path_literal(node.value)
            if err:
                errors.append(err)
    return errors


def check_code(source: str) -> list[str]:
    """LLM 生成代码全量检查; 空列表 = 通过. 语法错误也算失败."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [f"语法错误: {e}"]

    errors: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in IMPORT_ALLOWLIST:
                    errors.append(f"禁止 import: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if node.level == 0 and top not in IMPORT_ALLOWLIST:
                errors.append(f"禁止 import: from {node.module} import ...")
    errors.extend(_walk_errors(tree))
    return errors


def check_runtime(source: str) -> list[str]:
    """技能脚本运行期复检: 只查行为原语, 不查 import.

    导入时的 check_skill_dir 扫描与运行之间存在 TOCTOU 窗口 (磁盘上的
    脚本可被替换). 每次运行前重新扫描危险调用/dunder/路径字面量,
    把窗口从"自导入起"收窄到"毫秒级". 仍非原子 — 信任边界声明同上.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [f"语法错误: {e}"]
    return _walk_errors(tree)
