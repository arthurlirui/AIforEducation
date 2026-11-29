"""store 层测试: plans / tasks / steps / artifacts 索引 / 缓存."""

import json
import threading

from algohub.core.store import Store, new_id


def make_store(tmp_path):
    return Store(tmp_path / "test.db")


def test_plan_roundtrip(tmp_path):
    s = make_store(tmp_path)
    pid = new_id("plan")
    spec = {"intent": "测试", "steps": [{"key": "a", "kind": "tool",
                                        "tool": "echo.run", "params": {}}]}
    s.save_plan(pid, "sess1", spec, "draft")
    got = s.get_plan(pid)
    assert got["status"] == "draft"
    assert json.loads(got["spec_json"])["intent"] == "测试"
    s.set_plan_status(pid, "confirmed", approvals={"a": "approve"})
    got = s.get_plan(pid)
    assert got["status"] == "confirmed"
    assert json.loads(got["approvals_json"]) == {"a": "approve"}
    # list 过滤
    assert len(s.list_plans(session_id="sess1")) == 1
    assert len(s.list_plans(session_id="other")) == 0


def test_task_lifecycle(tmp_path):
    s = make_store(tmp_path)
    pid, tid = new_id("plan"), new_id("task")
    s.save_plan(pid, "s", {"intent": ""}, "confirmed")
    s.create_task(tid, pid)
    assert s.get_task(tid)["status"] == "queued"
    s.set_task_status(tid, "running")
    row = s.get_task(tid)
    assert row["status"] == "running" and row["started_at"]
    s.set_task_status(tid, "failed", error="boom")
    row = s.get_task(tid)
    assert row["status"] == "failed" and row["error"] == "boom"
    assert row["finished_at"]


def test_steps_upsert(tmp_path):
    s = make_store(tmp_path)
    tid = new_id("task")
    s.init_step(tid, "a", "tool", "echo.run")
    s.init_step(tid, "b", "skill", "cv.denoise")
    s.set_step(tid, "a", "running", started=True)
    s.set_step(tid, "a", "succeeded", output={"result": "sha1"}, finished=True)
    s.set_step(tid, "b", "skipped", error="依赖失败", finished=True)
    steps = {r["key"]: r for r in s.get_steps(tid)}
    assert steps["a"]["status"] == "succeeded"
    assert json.loads(steps["a"]["output_json"]) == {"result": "sha1"}
    assert steps["a"]["kind"] == "tool"          # kind 不被后续更新覆盖
    assert steps["b"]["status"] == "skipped"


def test_artifacts_index_and_cache(tmp_path):
    s = make_store(tmp_path)
    s.register_artifact("a" * 64, "image/png", "标题", 100, "task1")
    got = s.get_artifact("a" * 64)
    assert got["title"] == "标题" and got["created_by_task"] == "task1"
    assert len(s.list_artifacts()) == 1
    assert s.cache_get("k1") is None
    s.cache_put("k1", {"result": "sha"})
    assert s.cache_get("k1") == {"result": "sha"}
    s.cache_put("k1", {"result": "sha2"})        # 覆盖
    assert s.cache_get("k1") == {"result": "sha2"}


def test_thread_safety(tmp_path):
    """执行器线程与 API 线程并发写不崩库."""
    s = make_store(tmp_path)
    errors = []

    def writer(n):
        try:
            for i in range(20):
                pid = new_id("plan")
                s.save_plan(pid, f"s{n}", {"intent": str(i)}, "draft")
                s.cache_put(f"k{n}-{i}", {"i": i})
        except Exception as e:  # pragma: no cover
            errors.append(e)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert len(s.list_plans(limit=200)) == 80
