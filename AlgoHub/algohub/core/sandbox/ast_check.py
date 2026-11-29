"""ast_check — LLM 生成代码的执行前静态检查 (强制关卡).

规则:
1. import 白名单 (数值/图像/标准库安全模块)
2. 危险调用黑名单 (进程/网络/动态执行/文件删除)
3. 疑似越出工作区的路径字面量 (绝对路径 / ".." 穿越)
"""

from __future__ import annotations

import ast

#: 生成代码允许 import 的顶层模块
IMPORT_ALLOWLIST = {
    # 标准库安全子集
    "math", "json", "io", "base64", "struct", "collections", "itertools",
    "functools", "typing", "time", "random", "statistics", "re", "csv",
    "datetime", "pathlib", "sys", "textwrap", "heapq", "bisect", "copy",
    # 数值/图像 (中台承诺的受限运行时)
    "numpy", "PIL", "cv2", "scipy", "skimage",
}

#: 危险调用前缀 (点分名匹配, 前缀命中即拒绝)
DANGEROUS_CALLS = {
    "os.system", "os.popen", "os.remove", "os.unlink", "os.rmdir",
    "os.rename", "os.mkdir", "os.makedirs", "os.chdir", "os.kill",
    "os.startfile", "subprocess.run", "subprocess.call", "subprocess.Popen",
    "subprocess.check_output", "socket.socket", "requests.get",
    "requests.post", "requests.request", "urllib.request.urlopen",
    "eval", "exec", "compile", "__import__", "shutil.rmtree",
}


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
    if len(s) >= 3 and s[1] == ":":        # Windows 盘符
        return f"疑似绝对路径字面量: {s!r}"
    if s.startswith("/") and not s.startswith("/in/") \
            and not s.startswith("/out/"):
        return f"疑似绝对路径字面量: {s!r}"
    return None


def check_code(source: str) -> list[str]:
    """返回错误列表; 空列表 = 通过. 语法错误也算失败."""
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
        elif isinstance(node, ast.Call):
            name = _dotted(node.func)
            if name in DANGEROUS_CALLS or \
                    any(name.startswith(p + ".") for p in DANGEROUS_CALLS):
                errors.append(f"禁止调用: {name}()")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            err = _check_path_literal(node.value)
            if err:
                errors.append(err)
    return errors
