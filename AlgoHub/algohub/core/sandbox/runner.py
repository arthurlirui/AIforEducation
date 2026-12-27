"""runner — 受控子进程执行器 + skill/code/cli 三类步骤的执行器钩子.

沙箱契约 (工作目录内):
    params.json   已校验参数 (工件 id 参数已替换为 in/<name>.<ext> 相对路径)
    in/           输入工件按 manifest.inputs 物化
    out/          脚本写产物, 平台执行后逐文件入库
受控措施: 独立临时工作目录 / -I 隔离模式 / 超时 / 输出截断 /
    环境变量裁剪(剥离凭据) / AST 绊线 (code 步强制, skill 步运行期复检).

⚠ 信任边界声明 (2026-12-04 审阅修正): 本模块**不提供 OS 级隔离** —
子进程以当前用户完整权限运行, 可读写工作目录之外的任意可达路径.
AST 静态检查是启发式绊线而非安全边界 (详见 ast_check 模块文档).
approve 一个 code/cli 步骤 = 信任该代码本身.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ...config import SandboxConfig
from ..artifacts import ArtifactStore
from ..media_types import EXT_TO_MEDIA, ext_for_media
from ..plan import PlanStep
from ..registry import RunContext
from ..skills.loader import SkillIndex
from .ast_check import check_code, check_runtime

#: cli 步白名单 (可执行文件名 → shutil.which 解析)
CLI_WHITELIST = ("ffmpeg", "magick", "soffice", "git")

_SECRET_MARKERS = ("key", "secret", "token", "password", "credential")

_WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")

#: scp 语法 (user@host:path) — 不含 "://" 却经 ssh 实现网络访问,
#: 2026-12-26 修复: git clone 来源逃逸即由此穿过 M9 的 URL 检查
_SCP_LIKE_RE = re.compile(r"^[^/@:\s\\]+@[^/@:\s\\]+:")

# L2 (2026-12-04): 扩展名 ↔ MIME 映射统一收敛到 media_types 模块


class SandboxError(RuntimeError):
    pass


def _stripped_env() -> dict[str, str]:
    """剥离疑似凭据的环境变量 (Windows 下保留系统必需键)."""
    env = {}
    for k, v in os.environ.items():
        if any(m in k.lower() for m in _SECRET_MARKERS):
            continue
        env[k] = v
    return env


class Sandbox:
    """T3 沙箱执行器; run_script/run_source 返回步骤输出契约 dict."""

    def __init__(self, work_root: Path, cfg: SandboxConfig,
                 artifacts: ArtifactStore):
        self.work_root = Path(work_root)
        self.work_root.mkdir(parents=True, exist_ok=True)
        self.cfg = cfg
        self.artifacts = artifacts

    # ------------------------------------------------------------- 核心
    def run_script(self, script: Path, params: dict,
                   input_names: list[str] | None = None,
                   task_id: str | None = None,
                   log=None) -> dict:
        """执行技能脚本: 运行期复检 → 物化输入 → 子进程 → 收集 out/ 产物.

        运行期复检 (2026-12-04, C2 修复): 导入时的 check_skill_dir 扫描
        与运行之间存在 TOCTOU 窗口, 每次运行前用 check_runtime 重新
        扫描危险调用/dunder/路径字面量, 把窗口收窄到毫秒级.
        """
        try:
            source = script.read_text(encoding="utf-8")
        except OSError as e:
            raise SandboxError(f"技能脚本不可读: {e}")
        errors = check_runtime(source)
        if errors:
            raise SandboxError(
                "技能脚本运行期复检未通过 (可能已被篡改): "
                + "; ".join(errors[:5]))

        input_names = input_names or []
        workdir = Path(tempfile.mkdtemp(prefix="job_", dir=self.work_root))
        try:
            (workdir / "in").mkdir()
            (workdir / "out").mkdir()
            run_params = dict(params)
            for name in input_names:
                sha = params.get(name)
                if not isinstance(sha, str) or not self.artifacts.exists(sha):
                    raise SandboxError(f"输入参数 {name} 不是有效工件 id")
                info = self.artifacts.get(sha)
                ext = ext_for_media(info.media_type)
                rel = f"in/{name}{ext}"
                (workdir / rel).write_bytes(self.artifacts.read_bytes(sha))
                run_params[name] = rel
            (workdir / "params.json").write_text(
                _json(run_params), encoding="utf-8")

            stdout, stderr, rc = self._exec(
                [sys.executable, "-I", str(script)], cwd=workdir)
            if log and stdout:
                for line in stdout.splitlines()[-20:]:
                    log(line)
            return self._collect_outputs(workdir, task_id, stderr, rc, log)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def run_source(self, source: str, params: dict,
                   task_id: str | None = None, log=None) -> dict:
        """执行 LLM 生成代码 (先过 AST 强制检查).

        参数中"长得像工件 id"(64 位十六进制且已入库)的值会被物化为
        in/<key>.<ext> 并替换为相对路径 —— 与技能脚本契约一致,
        这也是 code 步能沉淀为技能的前提.
        """
        errors = check_code(source)
        if errors:
            raise SandboxError("静态检查未通过: " + "; ".join(errors[:5]))
        workdir = Path(tempfile.mkdtemp(prefix="code_", dir=self.work_root))
        try:
            (workdir / "in").mkdir()
            (workdir / "out").mkdir()
            run_params = self._materialize_ref_params(params, workdir)
            (workdir / "params.json").write_text(_json(run_params),
                                                 encoding="utf-8")
            script = workdir / "_generated.py"
            script.write_text(source, encoding="utf-8")
            stdout, stderr, rc = self._exec(
                [sys.executable, "-I", str(script)], cwd=workdir)
            if log and stdout:
                for line in stdout.splitlines()[-20:]:
                    log(line)
            return self._collect_outputs(workdir, task_id, stderr, rc, log)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def run_cli(self, argv: list[str], params: dict,
                task_id: str | None = None, log=None) -> dict:
        """CLI 白名单执行; argv 中 $key 引用被物化的输入工件路径."""
        if not argv:
            raise SandboxError("cli 步缺少命令")
        exe = shutil.which(argv[0]) if argv[0] in CLI_WHITELIST else None
        if exe is None:
            raise SandboxError(
                f"可执行文件 {argv[0]!r} 不在白名单 {CLI_WHITELIST}")
        workdir = Path(tempfile.mkdtemp(prefix="cli_", dir=self.work_root))
        try:
            (workdir / "in").mkdir()
            (workdir / "out").mkdir()
            real_argv = [exe]
            # 2026-12-26 修复: git clone 的来源参数 (紧跟 clone 的第一个
            # 参数) 只允许 https:// — scp 语法 (git@host:repo) 不含
            # "://" 可绕过下述通用检查, 经 ssh 打通沙箱外联
            git_source = argv[2] if len(argv) > 2 \
                and argv[:2] == ["git", "clone"] else None
            for arg in argv[1:]:
                if git_source is not None and arg == git_source:
                    if not arg.startswith("https://"):
                        raise SandboxError(
                            f"git 来源仅允许 https:// URL "
                            f"(scp/ssh 语法与其他 scheme 均被拒绝): {arg!r}")
                    real_argv.append(arg)
                    continue
                # M9 修复 (2026-12-04): 白名单只约束了可执行名, 参数
                # 此前完全放行 — 拒绝绝对路径/.. 穿越/URL scheme,
                # 收窄到工作目录内的相对路径操作;
                # 2026-12-26 补: scp 语法同样按网络地址拒绝
                #(防 git fetch/pull 等其余子命令的 ssh 逃逸)
                if _WIN_DRIVE_RE.match(arg) or arg.startswith("/") \
                        or ".." in arg or "://" in arg \
                        or _SCP_LIKE_RE.match(arg):
                    raise SandboxError(
                        f"cli 参数疑似越出工作目录或含网络地址: {arg!r}")
                if arg.startswith("$"):
                    sha = params.get(arg[1:])
                    if not isinstance(sha, str) or \
                            not self.artifacts.exists(sha):
                        raise SandboxError(f"cli 参数 {arg} 不是有效工件引用")
                    info = self.artifacts.get(sha)
                    ext = ext_for_media(info.media_type)
                    rel = f"in/{arg[1:]}{ext}"
                    (workdir / rel).write_bytes(self.artifacts.read_bytes(sha))
                    real_argv.append(rel)
                else:
                    real_argv.append(arg)
            stdout, stderr, rc = self._exec(real_argv, cwd=workdir)
            if log and stdout:
                for line in stdout.splitlines()[-20:]:
                    log(line)
            if rc != 0:
                detail = stderr.strip()[-400:] or "(stderr 为空)"
                raise SandboxError(f"cli 命令以退出码 {rc} 失败: {detail}")
            outs = self._ingest_dir(workdir / "out", task_id)
            if not outs:
                outs = [self.artifacts.save_text(
                    stdout, title="cli-stdout", task_id=task_id).id]
            return {"result": outs[0], "outputs": outs,
                    "data": {"outputs": outs}}
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    # ------------------------------------------------------------- 内部
    def _materialize_ref_params(self, params: dict, workdir: Path) -> dict:
        """把参数中 64 位十六进制且已入库的值物化为 in/<key>.<ext>."""
        out = dict(params)
        for key, value in list(out.items()):
            if not isinstance(value, str) or len(value) != 64:
                continue
            if not all(c in "0123456789abcdef" for c in value):
                continue
            if not self.artifacts.exists(value):
                continue
            info = self.artifacts.get(value)
            ext = ext_for_media(info.media_type)
            rel = f"in/{key}{ext}"
            (workdir / rel).write_bytes(self.artifacts.read_bytes(value))
            out[key] = rel
        return out

    def _exec(self, argv: list[str], cwd: Path) -> tuple[str, str, int]:
        try:
            proc = subprocess.run(
                argv, cwd=str(cwd), env=_stripped_env(),
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=self.cfg.timeout_s)
        except subprocess.TimeoutExpired:
            raise SandboxError(f"沙箱执行超时 (>{self.cfg.timeout_s}s)")
        limit = self.cfg.output_limit
        return proc.stdout[:limit], proc.stderr[:limit], proc.returncode

    def _collect_outputs(self, workdir: Path, task_id, stderr, returncode,
                         log=None) -> dict:
        """成败判定以退出码为准 (H5 修复, 2026-12-04).

        旧实现有两重错误: stderr 非空即判失败 (numpy/cv2 的
        FutureWarning/deprecation 警告会误杀步骤), 且从不检查退出码
        (崩溃退出码 1 + stderr 空 + out/ 有部分文件 = 假成功入库
        残缺产物). 现在: returncode != 0 → 失败 (stderr 尾部附进错误);
        stderr 仅作为警告记入日志, 不单独判失败.
        """
        if returncode != 0:
            detail = stderr.strip()[-400:] or "(stderr 为空)"
            raise SandboxError(
                f"脚本以退出码 {returncode} 失败: {detail}")
        if stderr.strip() and log:
            for line in stderr.strip().splitlines()[-5:]:
                log(f"[stderr] {line}")
        outs = self._ingest_dir(workdir / "out", task_id)
        if not outs:
            raise SandboxError("脚本未在 out/ 产生任何输出文件")
        return {"result": outs[0], "outputs": outs, "data": {"outputs": outs}}

    def _ingest_dir(self, out_dir: Path, task_id) -> list[str]:
        ids: list[str] = []
        for f in sorted(out_dir.iterdir()):
            if not f.is_file():
                continue
            media = EXT_TO_MEDIA.get(f.suffix.lower(),
                                      "application/octet-stream")
            ids.append(self.artifacts.save_bytes(
                f.read_bytes(), media, title=f.name,
                task_id=task_id).id)
        return ids


def _json(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# 执行器钩子 (platform 装配时注入 executor)
# ---------------------------------------------------------------------------

def make_skill_runner(skills: SkillIndex, sandbox: Sandbox):
    def skill_runner(step: PlanStep, params: dict, ctx: RunContext) -> dict:
        skill = skills.require(step.skill or "")
        err = skills.validate_params(skill.id, params)
        if err:
            raise SandboxError(f"技能参数校验失败: {err}")
        return sandbox.run_script(
            skill.entry_path(), params,
            input_names=skill.manifest.inputs, task_id=ctx.task_id,
            log=lambda line: ctx.reporter.log(line, key=step.key))
    return skill_runner


def make_code_runner(sandbox: Sandbox):
    def code_runner(step: PlanStep, params: dict, ctx: RunContext) -> dict:
        return sandbox.run_source(
            step.source or "", params, task_id=ctx.task_id,
            log=lambda line: ctx.reporter.log(line, key=step.key))
    return code_runner


def make_cli_runner(sandbox: Sandbox):
    def cli_runner(step: PlanStep, params: dict, ctx: RunContext) -> dict:
        return sandbox.run_cli(
            step.cli or [], params, task_id=ctx.task_id,
            log=lambda line: ctx.reporter.log(line, key=step.key))
    return cli_runner
