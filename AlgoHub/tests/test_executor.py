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
