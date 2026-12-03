"""executor — TaskRunner: DAG 拓扑执行 / GPU 互斥 / 协作取消 / 确定性缓存.

skill / code / cli 三类步骤通过可注入的 runner 钩子执行
(批次5 沙箱与技能系统装配时注入; 未注入时报"未启用"失败, 不阻塞平台).
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import threading
from typing import Any, Callable

from pydantic import BaseModel

from .artifacts import ArtifactStore
from .events import TaskEventBus
from .plan import PlanSpec, PlanStep, resolve_params, topo_order
from .registry import Registry, Reporter, RunContext, TaskCancelled
from .store import Store, new_id

#: 步骤 runner 钩子: (step, 已解析 params, ctx) → 输出 dict
StepRunner = Callable[[PlanStep, dict, RunContext], dict]


def normalize_output(out: Any) -> dict:
    """把工具返回值规范为 {"result", "outputs", "data"} 契约."""
    if isinstance(out, BaseModel):
        d = out.model_dump()
    elif isinstance(out, dict):
        d = out
    else:
        d = {"result": out}
    result = d.get("result")
    # L4 (2026-12-04): falsy 但非 None 的 result (空串/0) 不再被丢弃
    outputs = d.get("outputs") or ([result] if result is not None else [])
    return {"result": result, "outputs": outputs, "data": d}


def cache_key(tool_id: str, version: str, params: dict) -> str:
    blob = json.dumps([tool_id, version, params], ensure_ascii=False,
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class Executor:
    #: 提交队列上限 (M6, 2026-12-04): 旧实现 submit 无限堆积,
    #: 洪峰时线程池队列无界增长; 满载抛 RuntimeError (路由转 503)
    MAX_PENDING = 128

    def __init__(self, store: Store, artifacts: ArtifactStore,
                 registry: Registry, events: TaskEventBus,
                 gpu_limit: int = 1, workers: int = 4):
        self.store = store
        self.artifacts = artifacts
        self.registry = registry
        self.events = events
        self._pool = concurrent.futures.ThreadPoolExecutor(
            max_workers=workers, thread_name_prefix="algohub-task")
        self._gpu = threading.Semaphore(gpu_limit)
        self._cancels: dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._pending = 0
        # 钩子 (批次5 注入)
        self.skill_runner: StepRunner | None = None
        self.code_runner: StepRunner | None = None
        self.cli_runner: StepRunner | None = None
        # H2 (2026-12-04): skill_id → manifest.permission ("auto"/
        # "confirm"); platform 装配时注入. None 时保守按 confirm 处理.
        self.skill_permission_fn: Callable[[str], str] | None = None

    # ------------------------------------------------------------------ 提交
    def submit(self, plan_id: str, spec: PlanSpec,
               approvals: dict[str, str] | None = None) -> str:
        with self._lock:
            if self._pending >= self.MAX_PENDING:
                raise RuntimeError(
                    f"任务队列已满 (≥{self.MAX_PENDING}), 请稍后重试")
            self._pending += 1
        task_id = new_id("task")
        self.store.create_task(task_id, plan_id)
        for step in spec.steps:
            self.store.init_step(task_id, step.key, step.kind, step.target())
        cancel = threading.Event()
        with self._lock:
            self._cancels[task_id] = cancel
        self._pool.submit(self._run, task_id, spec,
                          approvals or {}, cancel)
        return task_id

    def cancel(self, task_id: str) -> bool:
        with self._lock:
            ev = self._cancels.get(task_id)
        if ev is None:
            return False
        ev.set()
        # M6: 排队期取消直接落库 cancelled — 旧实现只 set Event,
        # _run 开头的 status=="cancelled" 检查分支因此是死代码
        task = self.store.get_task(task_id)
        if task is not None and task["status"] == "queued":
            self.store.set_task_status(task_id, "cancelled",
                                       error="排队期取消")
        return True

    def shutdown(self) -> None:
        """服务关闭时收尾线程池.

        M2 (2026-12-04): wait=True — 旧实现 wait=False 后 Platform 立即
        store.close(), 仍在跑的任务线程下一步写库即 ProgrammingError.
        等待在跑任务收尾 (研究型负载, 任务通常秒级).
        """
        self._pool.shutdown(wait=True)

    # ------------------------------------------------------------------ 执行
    def _publish(self, task_id: str, **event) -> None:
        self.events.publish(task_id, event)

    def _run(self, task_id: str, spec: PlanSpec,
             approvals: dict[str, str], cancel: threading.Event) -> None:
        try:
            self._run_inner(task_id, spec, approvals, cancel)
        finally:
            with self._lock:
                self._pending -= 1

    def _run_inner(self, task_id: str, spec: PlanSpec,
                   approvals: dict[str, str], cancel: threading.Event) -> None:
        task = self.store.get_task(task_id)
        if task and task["status"] == "cancelled":  # 排队期已取消
            self._finish(task_id, "cancelled", "排队期取消")
            return
        self.store.set_task_status(task_id, "running")
        self._publish(task_id, type="task.state", state="running")

        reporter = Reporter()
        state: dict[str, Any] = {"key": ""}
        lock = threading.Lock()

        def _on_progress(key: str, fraction: float, message: str) -> None:
            with lock:
                k = key or state["key"]
            self._publish(task_id, type="step.progress", key=k,
                          fraction=fraction, message=message)

        def _on_log(key: str, line: str) -> None:
            with lock:
                k = key or state["key"]
            self._publish(task_id, type="log", key=k, line=line)

        reporter.subscribe(on_progress=_on_progress, on_log=_on_log)

        results: dict[str, dict] = {}
        first_error: str | None = None
        failed_key: str | None = None
        any_cancelled = False

        for step in topo_order(spec.steps):
            if cancel.is_set():
                any_cancelled = True
                self.store.set_step(task_id, step.key, "cancelled",
                                    finished=True)
                self._publish(task_id, type="step.state", key=step.key,
                              state="cancelled")
                continue
            if first_error is not None:
                self.store.set_step(task_id, step.key, "skipped",
                                    error="前序步骤失败", finished=True)
                self._publish(task_id, type="step.state", key=step.key,
                              state="skipped")
                continue

            with lock:
                state["key"] = step.key
            self.store.set_step(task_id, step.key, "running", started=True)
            self._publish(task_id, type="step.state", key=step.key,
                          state="running")
            ctx = RunContext(self.artifacts, reporter, cancel,
                             device="cpu", task_id=task_id)
            try:
                params = resolve_params(step.params, results)
                # H1 (2026-12-04): 持久化解析后的实际参数 — plan spec 里的
                # 原始 params 含 "$s1.result" 占位符, crystallizer 推断
                # 技能 schema 必须基于解析后的值
                self.store.set_step_params(task_id, step.key, params)
                output = self._run_step(task_id, step, params, ctx, approvals)
            except TaskCancelled:
                self.store.set_step(task_id, step.key, "cancelled",
                                    error="已取消", finished=True)
                self._publish(task_id, type="step.state", key=step.key,
                              state="cancelled")
                any_cancelled = True
                continue
            except Exception as e:
                self.store.set_step(task_id, step.key, "failed",
                                    error=str(e), finished=True)
                self._publish(task_id, type="step.state", key=step.key,
                              state="failed", error=str(e))
                if first_error is None:
                    first_error, failed_key = str(e), step.key
                continue

            results[step.key] = output
            self.store.set_step(task_id, step.key, "succeeded",
                                output=output, finished=True)
            self._publish(task_id, type="step.state", key=step.key,
                          state="succeeded")
            for aid in output.get("outputs", []):
                if isinstance(aid, str) and self.artifacts.exists(aid):
                    self._publish(task_id, type="artifact.created",
                                  artifact_id=aid, key=step.key)

        # M6 (2026-12-04): 终态判据 — 有步骤被取消 → cancelled; 否则
        # 按错误/成功. 旧实现末次检查 cancel.is_set() 恰在全部步骤
        # 成功后置位时, 任务报 cancelled 而所有步骤都是 succeeded,
        # 状态自相矛盾.
        if any_cancelled:
            self._finish(task_id, "cancelled", "任务已取消")
        elif first_error is not None:
            self._finish(task_id, "failed",
                         f"步骤 {failed_key}: {first_error}")
        else:
            self._finish(task_id, "succeeded", None)

    def _finish(self, task_id: str, status: str, error: str | None) -> None:
        self.store.set_task_status(task_id, status, error=error)
        with self._lock:
            self._cancels.pop(task_id, None)
        self._publish(task_id, type="task.state", state=status, error=error)
        self._publish(task_id, type="done", outcome=status)

    # -------------------------------------------------------------- 步骤分派
    def _run_step(self, task_id: str, step: PlanStep, params: dict,
                  ctx: RunContext, approvals: dict[str, str]) -> dict:
        if step.kind == "tool":
            return self._run_tool(task_id, step, params, ctx)
        if step.kind == "skill":
            if self.skill_runner is None:
                raise RuntimeError("技能系统未启用")
            # H2 (2026-12-04): confirm 权限的技能步与 code/cli 同样
            # 需要显式审批 — 旧实现审批承诺可被"沉淀"永久绕过: 一段
            # LLM 代码经一次 approve + 一次 crystallize 后, 变成任何
            # 会话命中触发词即可自动执行的技能.
            perm = (self.skill_permission_fn(step.skill or "")
                    if self.skill_permission_fn is not None else "confirm")
            if perm == "confirm" and approvals.get(step.key) != "approve":
                raise RuntimeError(
                    f"技能 {step.skill} 为 confirm 权限, "
                    f"步骤 {step.key} 未经审批, 拒绝执行")
            return self.skill_runner(step, params, ctx)
        if step.kind == "code":
            if approvals.get(step.key) != "approve":
                raise RuntimeError("code 步未经审批, 拒绝执行")
            if self.code_runner is None:
                raise RuntimeError("沙箱未启用")
            return self.code_runner(step, params, ctx)
        if step.kind == "cli":
            if approvals.get(step.key) != "approve":
                raise RuntimeError("cli 步未经审批, 拒绝执行")
            if self.cli_runner is None:
                raise RuntimeError("CLI 白名单未启用")
            return self.cli_runner(step, params, ctx)
        raise RuntimeError(f"未知步骤类型: {step.kind}")

    def _run_tool(self, task_id: str, step: PlanStep, params: dict,
                  ctx: RunContext) -> dict:
        algo = self.registry.require(step.tool or "")
        if algo.deterministic:
            key = cache_key(algo.id, algo.version, params)
            cached = self.store.cache_get(key)
            if cached is not None:
                self._publish(task_id, type="step.progress", key=step.key,
                              fraction=1.0, message="缓存命中")
                return cached

        if algo.device == "gpu":
            # M5 (2026-12-04): GPU 档工具拿到 device="gpu" 的 ctx —
            # 旧实现硬编码 "cpu", 声明 gpu 的工具按 ctx.device 选设备
            # 时永远走 CPU
            gpu_ctx = RunContext(self.artifacts, ctx.reporter,
                                 ctx.cancel_event, device="gpu",
                                 task_id=task_id)
            with self._gpu:
                output = self._invoke(algo, params, gpu_ctx)
        else:
            output = self._invoke(algo, params, ctx)

        if algo.deterministic:
            self.store.cache_put(cache_key(algo.id, algo.version, params),
                                 output)
        return output

    def _invoke(self, algo, params: dict, ctx: RunContext) -> dict:
        validated = algo.input_model.model_validate(params)
        return normalize_output(algo.fn(validated, ctx))
