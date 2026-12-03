"""executor 层测试: DAG 执行 / 失败跳过 / 取消 / 缓存 / 审批门禁 / 事件."""

import json
import time

import pytest

from algohub.core.artifacts import ArtifactStore
from algohub.core.events import TaskEventBus
from algohub.core.executor import Executor
from algohub.core.plan import PlanSpec, PlanStep
from algohub.core.registry import Registry, discover
from algohub.core.store import Store


@pytest.fixture
def ex(tmp_path):
    store = Store(tmp_path / "a.db")
    arts = ArtifactStore(tmp_path / "data", store)
    reg = Registry()
    discover(reg, ["echo"], [])
    bus = TaskEventBus()
    executor = Executor(store, arts, reg, bus)
    yield {"store": store, "arts": arts, "reg": reg, "bus": bus,
           "ex": executor}
    executor.shutdown()


def wait_terminal(store, task_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        t = store.get_task(task_id)
        if t["status"] in ("succeeded", "failed", "cancelled"):
            return t
        time.sleep(0.02)
    raise TimeoutError("任务未在限时内到达终态")


def make_art(arts, data=b"hello"):
    return arts.save_bytes(data, "text/plain", title="输入").id


def test_single_tool_success(ex):
    sha = make_art(ex["arts"])
    spec = PlanSpec(intent="单步", steps=[
        PlanStep(key="s1", tool="echo.run",
                 params={"image": sha, "text": "hi"})])
    tid = ex["ex"].submit("plan1", spec)
    task = wait_terminal(ex["store"], tid)
    assert task["status"] == "succeeded"
    steps = ex["store"].get_steps(tid)
    out = json.loads(steps[0]["output_json"])
    assert ex["arts"].read_bytes(out["result"]) == b"hello"
    # 事件序列完整: task.state running → step running/succeeded → done
    types = [e["type"] for e in ex["bus"].history(tid)]
    assert ("task.state" in types)
    assert types[-1] == "done"
    done_ev = ex["bus"].history(tid)[-1]
    assert done_ev["outcome"] == "succeeded"
    assert "artifact.created" in types


def test_two_step_chain_with_placeholder(ex):
    sha = make_art(ex["arts"])
    spec = PlanSpec(intent="链式", steps=[
        PlanStep(key="s1", tool="echo.run", params={"image": sha}),
        PlanStep(key="s2", tool="echo.chain",
                 params={"image": "$s1.result", "image2": sha},
                 depends_on=["s1"]),
    ])
    tid = ex["ex"].submit("plan2", spec)
    task = wait_terminal(ex["store"], tid)
    assert task["status"] == "succeeded"
    steps = {s["key"]: s for s in ex["store"].get_steps(tid)}
    out2 = json.loads(steps["s2"]["output_json"])
    assert ex["arts"].read_bytes(out2["result"]) == b"hellohello"


def test_failure_marks_dependents_skipped(ex):
    sha = make_art(ex["arts"])
    spec = PlanSpec(intent="失败链", steps=[
        PlanStep(key="s1", tool="echo.fail", params={"image": sha}),
        PlanStep(key="s2", tool="echo.run", params={"image": sha},
                 depends_on=["s1"]),
    ])
    tid = ex["ex"].submit("plan3", spec)
    task = wait_terminal(ex["store"], tid)
    assert task["status"] == "failed"
    assert "boom" in task["error"]
    steps = {s["key"]: s for s in ex["store"].get_steps(tid)}
    assert steps["s1"]["status"] == "failed"
    assert steps["s2"]["status"] == "skipped"


def test_cancel_mid_run(ex):
    sha = make_art(ex["arts"])
    spec = PlanSpec(intent="取消", steps=[
        PlanStep(key="s1", tool="echo.slow", params={"image": sha})])
    tid = ex["ex"].submit("plan4", spec)
    time.sleep(0.25)                     # 让它跑进分段循环
    assert ex["ex"].cancel(tid) is True
    task = wait_terminal(ex["store"], tid)
    assert task["status"] == "cancelled"
    # 收到过部分进度事件
    progresses = [e for e in ex["bus"].history(tid)
                  if e["type"] == "step.progress"]
    assert 0 < len(progresses) < 10


def test_deterministic_cache_hit(ex):
    sha = make_art(ex["arts"])
    spec = PlanSpec(intent="缓存", steps=[
        PlanStep(key="s1", tool="echo.run", params={"image": sha})])
    tid1 = ex["ex"].submit("plan5", spec)
    assert wait_terminal(ex["store"], tid1)["status"] == "succeeded"
    out1 = json.loads(ex["store"].get_steps(tid1)[0]["output_json"])
    tid2 = ex["ex"].submit("plan6", spec)
    assert wait_terminal(ex["store"], tid2)["status"] == "succeeded"
    out2 = json.loads(ex["store"].get_steps(tid2)[0]["output_json"])
    assert out1["result"] == out2["result"]
    hist = ex["bus"].history(tid2)
    assert any(e.get("message") == "缓存命中"
               for e in hist if e["type"] == "step.progress")


def test_code_step_requires_approval(ex):
    spec = PlanSpec(intent="审批", steps=[
        PlanStep(key="c1", kind="code", source="print('hi')")])
    tid = ex["ex"].submit("plan7", spec, approvals={})   # 未审批
    task = wait_terminal(ex["store"], tid)
    assert task["status"] == "failed"
    assert "未经审批" in task["error"]
    # 审批通过但沙箱未装配 → 明确报"沙箱未启用"
    tid2 = ex["ex"].submit("plan8", spec, approvals={"c1": "approve"})
    task2 = wait_terminal(ex["store"], tid2)
    assert task2["status"] == "failed"
    assert "沙箱未启用" in task2["error"]


# ---------------------------------------------------------------------------
# M6 回归 (2026-12-04): 提交上限 / 排队期取消 / 末态一致性
# ---------------------------------------------------------------------------

def test_submit_queue_bounded(ex):
    """提交队列有界: 满载抛 RuntimeError (路由层转 503)."""
    ex["ex"].MAX_PENDING = 2
    # 占满 2 个槽位后第 3 个提交被拒
    ex["ex"]._pending = 2
    with pytest.raises(RuntimeError, match="队列已满"):
        ex["ex"].submit("plan1", PlanSpec(intent="x", steps=[
            PlanStep(key="s1", tool="echo.run",
                     params={"image": make_art(ex["arts"]), "text": "t"})]))


def test_cancel_queued_marks_status(ex):
    """排队期取消: 任务状态落库 cancelled (旧实现检查分支是死代码)."""
    sha = make_art(ex["arts"])
    # 慢工具占住唯一 worker? executor workers=4, 直接抢占并发窗口:
    # 用 slow 工具占位 + 立即取消第二个任务
    spec_slow = PlanSpec(intent="慢", steps=[
        PlanStep(key="s1", tool="echo.slow",
                 params={"image": sha, "text": "t", "seconds": 1.0})])
    spec2 = PlanSpec(intent="第二个", steps=[
        PlanStep(key="s1", tool="echo.slow",
                 params={"image": sha, "text": "t", "seconds": 1.0})])
    # 限流到 1 worker 保证第二个任务在排队
    import concurrent.futures
    ex["ex"]._pool.shutdown(wait=False)
    ex["ex"]._pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    ex["ex"].submit("p1", spec_slow)
    tid2 = ex["ex"].submit("p2", spec2)
    assert ex["store"].get_task(tid2)["status"] in ("queued", "running")
    assert ex["ex"].cancel(tid2) is True
    task2 = wait_terminal(ex["store"], tid2)
    assert task2["status"] == "cancelled"


def test_late_cancel_keeps_succeeded(ex):
    """全部步骤成功后才到来的取消不翻转终态 (旧实现状态自相矛盾)."""
    sha = make_art(ex["arts"])
    executor = ex["ex"]
    spec = PlanSpec(intent="快", steps=[
        PlanStep(key="s1", tool="echo.run",
                 params={"image": sha, "text": "t"})])
    tid = executor.submit("p1", spec)
    task = wait_terminal(ex["store"], tid)
    assert task["status"] == "succeeded"
    # 任务已终态, cancel 返回 False (Event 已清理), 状态保持 succeeded
    assert executor.cancel(tid) is False
    assert ex["store"].get_task(tid)["status"] == "succeeded"


# ---------------------------------------------------------------------------
# M3 回归 (2026-12-04): SSE 终止事件绝不丢弃 / 历史任务数封顶
# ---------------------------------------------------------------------------

def test_terminal_event_survives_full_queue(ex):
    """队列满时发布 done: 清空积压也要送达 (旧实现可能丢掉 done,
    SSE 客户端将永远挂在 keepalive 流上)."""
    import asyncio
    bus = ex["bus"]

    async def scenario():
        q = bus.subscribe("t-limit")
        for i in range(500):            # 灌满 (maxsize=500)
            q.put_nowait({"seq": i, "type": "log"})
        bus.publish("t-limit",
                    {"type": "done", "outcome": "succeeded"})
        await asyncio.sleep(0.05)       # 让 call_soon_threadsafe 执行
        drained = []
        while not q.empty():
            drained.append(q.get_nowait())
        assert any(e["type"] == "done" for e in drained)
        # 非终止事件在队列满时仍是"丢最旧保流"语义
        for i in range(500):
            q.put_nowait({"seq": i, "type": "log"})
        bus.publish("t-limit", {"type": "log", "line": "x"})
        await asyncio.sleep(0.05)
        assert q.qsize() == 500          # 未溢出

    asyncio.run(scenario())


def test_history_task_cap(ex, monkeypatch):
    """任务历史按任务数封顶 (旧实现只增不减, 长期运行内存泄漏)."""
    import algohub.core.events as ev_mod
    monkeypatch.setattr(ev_mod, "_MAX_TRACKED_TASKS", 4)
    bus = ev_mod.TaskEventBus()
    for i in range(20):
        bus.publish(f"task_{i}", {"type": "log"})
    assert len(bus._history) <= 4
    # 最新任务的历史仍在, 最老的已被清理
    assert bus.history("task_19")
    assert bus.history("task_0") == []
