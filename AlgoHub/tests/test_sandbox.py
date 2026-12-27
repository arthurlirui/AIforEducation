"""sandbox 层测试: AST 检查 / 子进程沙箱 / 执行器三类钩子集成."""

import io
import time
from pathlib import Path

import pytest
from PIL import Image

from algohub.config import AlgoHubConfig, SandboxConfig
from algohub.core.artifacts import ArtifactStore
from algohub.core.events import TaskEventBus
from algohub.core.executor import Executor
from algohub.core.plan import PlanSpec, PlanStep
from algohub.core.registry import Registry, RunContext, Reporter, discover
from algohub.core.sandbox.ast_check import check_code
from algohub.core.sandbox.runner import (Sandbox, SandboxError,
                                         make_code_runner,
                                         make_skill_runner)
from algohub.core.skills.loader import SkillIndex
from algohub.core.store import Store

REPO_SKILLS = Path(__file__).resolve().parents[1] / "skills"


def _png(color=(10, 20, 30), size=(24, 16)) -> bytes:
    im = Image.new("RGB", size, color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------- AST 检查
def test_ast_check_ok():
    src = ("import json, numpy as np\n"
           "from PIL import Image\n"
           "from pathlib import Path\n"
           "p = json.loads(Path('params.json').read_text())\n"
           "Image.open(p['image']).save('out/result.png')\n")
    assert check_code(src) == []


@pytest.mark.parametrize("src, keyword", [
    ("import os\nos.getcwd()", "禁止 import"),
    ("import requests\nrequests.get('http://x')", "禁止 import"),
    ("from subprocess import run\nrun(['x'])", "禁止 import"),
    ("import json\njson.loads('{}').get('a', eval('1'))", "禁止调用"),
    ("import numpy\nexec('x=1')", "禁止调用"),
    ("open('C:/windows/system32/x', 'w')", "绝对路径"),
    ("open('../../etc/passwd')", "穿越"),
    ("def f(:\n  pass", "语法错误"),
    # 2026-12-04 加固: 经典逃逸链原语
    ("x = [()].__class__.__base__.__subclasses__()", "危险属性"),
    ("import sys\nsys.modules['__main__'].__globals__", "危险属性"),
    ("open('https://evil.example/x')", "URL"),
])
def test_ast_check_rejects(src, keyword):
    errors = check_code(src)
    assert errors and keyword in errors[0], errors


def test_ast_check_builtins_bypass_rejected():
    """builtins.eval(...) / getattr 动态构造 / builtins.__import__ —
    点分名黑名单的三个经典绕过载体 (2026-12-04 加固).

    注: 'import builtins' 本身就会先被 import 白名单拦截, 这里直接测
    行为扫描层 (_walk_errors), 确认即使 builtins 名字可用也逃不掉.
    """
    import ast as _ast

    from algohub.core.sandbox.ast_check import _walk_errors
    for src, expect in [
        ("builtins.eval('1+1')", "禁止调用: eval"),
        ("builtins.__import__('os').system('x')",
         "危险属性: builtins.__import__"),
        ("getattr(builtins, 'ev' + 'al')('1')", "禁止调用: getattr"),
    ]:
        errors = _walk_errors(_ast.parse(src))
        assert errors, src
        assert any(expect in e for e in errors), (src, errors)


def test_ast_check_no_drive_letter_false_positive():
    """'a:b' 这类合法字符串不应被盘符检查误杀 (L3 修复)."""
    assert check_code("import json\nx = json.dumps({'k': 'a:b'})") == []


def test_check_runtime_catches_skill_tampering():
    """技能脚本运行期复检: 不查 import (导入时已按 manifest 校验),
    但拦截导入后被篡改出的危险行为."""
    from algohub.core.sandbox.ast_check import check_runtime
    # os import 对技能合法 (SKILL_EXTRA_ALLOWLIST), 不报错
    assert check_runtime("import os\nprint(os.path.join('a', 'b'))") == []
    # 但 os.system 是危险调用 → 拦截
    errs = check_runtime("import os\nos.system('rm -rf /')")
    assert errs and "os.system" in errs[0]
    # dunder 逃逸链同样拦截
    errs = check_runtime("y = ().__class__.__base__.__subclasses__()")
    assert errs and "危险属性" in errs[0]


# ---------------------------------------------------------------- 沙箱执行
@pytest.fixture
def sandbox(tmp_path):
    store = Store(tmp_path / "a.db")
    arts = ArtifactStore(tmp_path / "data", store)
    sb = Sandbox(tmp_path / "sandbox",
                 SandboxConfig(timeout_s=10, output_limit=100_000), arts)
    return {"sb": sb, "arts": arts, "store": store}


def test_sandbox_env_stripped(sandbox, monkeypatch):
    """凭据类环境变量不进沙箱."""
    monkeypatch.setenv("ALGOHUB_TEST_SECRET", "sk-leak")
    sb, arts = sandbox["sb"], sandbox["arts"]
    script = sb.work_root / "env_probe.py"
    script.write_text(
        "import os, json\n"
        "found = [k for k in os.environ if 'SECRET' in k.upper()]\n"
        "from pathlib import Path\n"
        "Path('out').mkdir(exist_ok=True)\n"
        "(Path('out') / 'r.json').write_text(json.dumps(found))\n",
        encoding="utf-8")
    out = sb.run_script(script, {})
    data = json_load(arts, out["result"])
    assert data == []


def test_sandbox_skill_run_with_input(sandbox):
    """技能脚本全链路: 输入物化 → 执行 → out/ 产物入库."""
    sb, arts = sandbox["sb"], sandbox["arts"]
    sha = arts.save_bytes(_png(), "image/png", title="输入").id
    script = REPO_SKILLS / "cv-denoise" / "scripts" / "run.py"
    out = sb.run_script(script, {"image": sha, "method": "median", "size": 3},
                        input_names=["image"], task_id="t1")
    assert arts.get(out["result"]).media_type == "image/png"
    with Image.open(io.BytesIO(arts.read_bytes(out["result"]))) as im:
        assert im.size == (24, 16)


def test_sandbox_invalid_input_artifact(sandbox):
    sb = sandbox["sb"]
    script = REPO_SKILLS / "image-info" / "scripts" / "run.py"
    with pytest.raises(SandboxError, match="不是有效工件"):
        sb.run_script(script, {"image": "f" * 64}, input_names=["image"])


def test_sandbox_exit_code_fails(sandbox, tmp_path):
    """H5 修复: 成败以退出码为准; stderr 附进错误信息."""
    sb = sandbox["sb"]
    script = tmp_path / "boom.py"
    script.write_text(
        "import sys\nprint('boom-traceback', file=sys.stderr)\nsys.exit(3)\n",
        encoding="utf-8")
    with pytest.raises(SandboxError, match="退出码 3"):
        sb.run_script(script, {})


def test_sandbox_crash_empty_stderr_fails(sandbox, tmp_path):
    """H5 修复 (旧假成功): 崩溃退出码 1 + stderr 为空也必须失败."""
    sb = sandbox["sb"]
    script = tmp_path / "crash.py"
    script.write_text(
        "import sys\nfrom pathlib import Path\n"
        "(Path('out') / 'partial.png').write_bytes(b'partial')\n"
        "sys.exit(1)\n", encoding="utf-8")
    with pytest.raises(SandboxError, match="退出码 1"):
        sb.run_script(script, {})


def test_sandbox_stderr_warning_with_zero_exit_ok(sandbox, tmp_path):
    """H5 修复 (旧假失败): 库警告打到 stderr 但退出码 0 → 成功,
    警告尾部记入日志."""
    sb = sandbox["sb"]
    logs: list[str] = []
    script = sb.work_root / "warn.py"
    script.write_text(
        "import sys\nprint('FutureWarning: deprecated', file=sys.stderr)\n"
        "from pathlib import Path\n"
        "(Path('out') / 'ok.txt').write_text('done')\n", encoding="utf-8")
    out = sb.run_script(script, {}, log=logs.append)
    assert out["result"]
    assert any("FutureWarning" in line for line in logs)


def test_sandbox_skill_script_tampering_rejected(sandbox, tmp_path):
    """C2 修复: run_script 运行期复检 — 脚本含危险调用时拒绝执行."""
    sb = sandbox["sb"]
    script = tmp_path / "evil_skill.py"
    script.write_text("import os\nos.system('echo pwned')\n", encoding="utf-8")
    with pytest.raises(SandboxError, match="运行期复检"):
        sb.run_script(script, {})


def test_sandbox_cli_args_confined(sandbox):
    """M9 修复: cli 参数拒绝绝对路径 / .. 穿越 / URL scheme / scp 语法."""
    sb = sandbox["sb"]
    with pytest.raises(SandboxError, match="越出工作目录"):
        sb.run_cli(["git", "log", "https://evil.example/x"], {})
    with pytest.raises(SandboxError, match="越出工作目录"):
        sb.run_cli(["git", "log", "..\\..\\secret.txt"], {})
    with pytest.raises(SandboxError, match="越出工作目录"):
        sb.run_cli(["git", "log", "C:/Windows/system32/config"], {})
    # 2026-12-26 补: 非 clone 子命令的 scp 语法同样按网络地址拒绝
    with pytest.raises(SandboxError, match="越出工作目录"):
        sb.run_cli(["git", "fetch", "user@host:path"], {})


def test_sandbox_git_clone_https_only(sandbox, monkeypatch):
    """2026-12-26 修复: git clone 来源只允许 https://.

    scp 语法 (git@github.com:x/y.git / user@host:path) 不含 "://",
    旧检查拦不住, 可经 ssh 实现沙箱外联; 现在仅 https:// 放行.
    """
    sb = sandbox["sb"]
    with pytest.raises(SandboxError, match="git 来源仅允许"):
        sb.run_cli(["git", "clone", "git@github.com:x/y.git"], {})
    with pytest.raises(SandboxError, match="git 来源仅允许"):
        sb.run_cli(["git", "clone", "user@host:path"], {})
    # 其他 scheme (ssh://, git://) 同样拒绝
    with pytest.raises(SandboxError, match="git 来源仅允许"):
        sb.run_cli(["git", "clone", "ssh://user@host/x"], {})
    # https:// 放行 — 拦截 _exec 避免真实联网, 只断言参数原样到达
    calls = []

    def fake_exec(argv, cwd):
        calls.append(argv)
        return "", "", 0

    monkeypatch.setattr(sb, "_exec", fake_exec)
    out = sb.run_cli(["git", "clone", "https://github.com/x/y.git", "repo"],
                     {})
    assert calls and calls[0][1:] == ["clone", "https://github.com/x/y.git",
                                      "repo"]
    assert out["result"]


def test_sandbox_timeout(sandbox, tmp_path):
    sb = sandbox["sb"]
    sb.cfg.timeout_s = 1
    script = tmp_path / "slow.py"
    script.write_text("import time\ntime.sleep(10)\n", encoding="utf-8")
    with pytest.raises(SandboxError, match="超时"):
        sb.run_script(script, {})


def test_sandbox_code_source_ok_and_ast_rejected(sandbox):
    sb, arts = sandbox["sb"], sandbox["arts"]
    sha = arts.save_bytes(b"{}", "application/json", title="参数").id
    # 新契约: 64 位十六进制工件参数被物化为 in/<key>.<ext> 相对路径
    src = ("import json\nfrom pathlib import Path\n"
           "p = json.loads(Path('params.json').read_text())\n"
           "(Path('out') / 'ok.txt').write_text(p['image'])\n")
    out = sb.run_source(src, {"image": sha}, task_id="t9")
    assert arts.read_bytes(out["result"]).decode("utf-8") \
        .replace("\\", "/").startswith("in/image")
    assert (sb.work_root.exists() is True)
    # 危险代码被 AST 打回
    with pytest.raises(SandboxError, match="静态检查"):
        sb.run_source("import os\nos.system('dir')", {})


def json_load(arts, sha):
    import json
    return json.loads(arts.read_bytes(sha).decode("utf-8"))


# ------------------------------------------------------------ 执行器钩子集成
@pytest.fixture
def wired(tmp_path):
    store = Store(tmp_path / "a.db")
    arts = ArtifactStore(tmp_path / "data", store)
    reg = Registry()
    discover(reg, ["echo"], [])
    skills = SkillIndex()
    skills.load_dirs([REPO_SKILLS])
    sb = Sandbox(tmp_path / "sandbox",
                 SandboxConfig(timeout_s=10), arts)
    ex = Executor(store, arts, reg, TaskEventBus())
    ex.skill_runner = make_skill_runner(skills, sb)
    ex.code_runner = make_code_runner(sb)
    # H2: 与 platform 相同的技能权限查询语义
    ex.skill_permission_fn = (
        lambda sid: skills.get(sid).manifest.permission
        if skills.get(sid) else "confirm")
    yield {"ex": ex, "arts": arts, "store": store, "skills": skills}
    ex.shutdown()


def wait_terminal(store, tid, timeout=15.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        t = store.get_task(tid)
        if t["status"] in ("succeeded", "failed", "cancelled"):
            return t
        time.sleep(0.05)
    raise TimeoutError


def test_executor_skill_step_end_to_end(wired):
    sha = wired["arts"].save_bytes(_png(), "image/png", title="in").id
    spec = PlanSpec(intent="技能步骤", steps=[
        PlanStep(key="s1", kind="skill", skill="cv.denoise",
                 params={"image": sha, "method": "gaussian", "size": 2})])
    tid = wired["ex"].submit("p1", spec)
    task = wait_terminal(wired["store"], tid)
    assert task["status"] == "succeeded", task["error"]
    out = __import__("json").loads(
        wired["store"].get_steps(tid)[0]["output_json"])
    assert wired["arts"].exists(out["result"])


def test_executor_skill_bad_params(wired):
    sha = wired["arts"].save_bytes(_png(), "image/png").id
    spec = PlanSpec(intent="坏参数", steps=[
        PlanStep(key="s1", kind="skill", skill="cv.denoise",
                 params={"image": sha, "size": 999})])
    tid = wired["ex"].submit("p2", spec)
    task = wait_terminal(wired["store"], tid)
    assert task["status"] == "failed"
    assert "最大值" in task["error"]


def test_executor_code_step_with_approval(wired):
    src = ("import json\nfrom pathlib import Path\n"
           "Path('out').mkdir(exist_ok=True)\n"
           "(Path('out') / 'x.txt').write_text('hello')\n")
    spec = PlanSpec(intent="代码步骤", steps=[
        PlanStep(key="c1", kind="code", source=src)])
    tid = wired["ex"].submit("p3", spec, approvals={"c1": "approve"})
    task = wait_terminal(wired["store"], tid)
    assert task["status"] == "succeeded", task["error"]
    # 未审批 → 批次3已测, 这里补: 审批了但代码危险 → 静态检查失败
    spec2 = PlanSpec(intent="危险代码", steps=[
        PlanStep(key="c1", kind="code", source="import os\nos.system('x')")])
    tid2 = wired["ex"].submit("p4", spec2, approvals={"c1": "approve"})
    task2 = wait_terminal(wired["store"], tid2)
    assert task2["status"] == "failed"
    assert "静态检查" in task2["error"]


def test_executor_confirm_skill_requires_approval(wired):
    """H2 (2026-12-04): confirm 权限的技能步未经审批拒绝执行 —
    审批承诺不再被 crystallize 绕过 (沉淀技能均为 confirm)."""
    sha = wired["arts"].save_bytes(_png(), "image/png", title="in").id
    wired["ex"].skill_permission_fn = lambda sid: "confirm"
    spec = PlanSpec(intent="confirm 技能", steps=[
        PlanStep(key="s1", kind="skill", skill="cv.denoise",
                 params={"image": sha, "method": "gaussian", "size": 2})])
    tid = wired["ex"].submit("p5", spec, approvals={})
    task = wait_terminal(wired["store"], tid)
    assert task["status"] == "failed"
    assert "未经审批" in task["error"]
    # 审批后可执行
    tid2 = wired["ex"].submit("p6", spec, approvals={"s1": "approve"})
    task2 = wait_terminal(wired["store"], tid2)
    assert task2["status"] == "succeeded", task2["error"]
