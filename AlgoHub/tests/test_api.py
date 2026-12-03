"""API 层测试: TestClient 全链路 — 上传→建计划→确认→运行→工件→血缘→SSE."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from algohub.config import AlgoHubConfig
from algohub.main import create_app


@pytest.fixture
def client(tmp_path):
    cfg = AlgoHubConfig(data_dir=str(tmp_path / "data"),
                        adapters=["echo"], auto_approve=True)
    app = create_app(cfg)
    with TestClient(app) as c:
        yield c


def wait_task(client, task_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        t = client.get(f"/api/tasks/{task_id}").json()
        if t["status"] in ("succeeded", "failed", "cancelled"):
            return t
        time.sleep(0.03)
    raise TimeoutError("任务未完成")


def upload(client, data=b"hello", name="a.txt", media="text/plain"):
    r = client.post("/api/uploads",
                    files={"file": (name, data, media)})
    assert r.status_code == 200, r.text
    return r.json()["artifact"]["id"]


def test_health_and_catalog(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["algorithms"] >= 4
    assert "echo" in body["adapters_loaded"]
    assert body["agent"] == "layered"
    algos = client.get("/api/algorithms").json()["algorithms"]
    ids = [a["id"] for a in algos]
    assert "echo.run" in ids and "echo.slow" in ids
    # schema 同源暴露
    echo = next(a for a in algos if a["id"] == "echo.run")
    assert echo["input_schema"]["properties"]["image"]


def test_full_flow_plan_confirm_run(client):
    sha = upload(client)
    # echo.chain 拼接两份输入 → 产物字节不同于输入 (工件 sha 去重下血缘仍成立)
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "直建计划",
                 "steps": [{"key": "s1", "tool": "echo.chain",
                            "params": {"image": sha, "image2": sha,
                                       "text": "api"}}]}}).json()
    assert plan["status"] == "draft"
    r = client.post(f"/api/plans/{plan['id']}/confirm", json={"approvals": {}})
    assert r.json()["status"] == "confirmed"
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    task = wait_task(client, tid)
    assert task["status"] == "succeeded"
    out = json.loads(task["steps"][0]["output_json"])
    # 工件字节与血缘
    body = client.get(f"/api/artifacts/{out['result']}/file").content
    assert body == b"hellohello"
    lin = client.get(f"/api/artifacts/{out['result']}/lineage").json()
    assert lin["inputs"] == [sha]
    assert lin["task"]["id"] == tid


def test_plan_validation_422(client):
    sha = upload(client)
    r = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "坏计划",
                 "steps": [{"key": "s1", "tool": "no.such",
                            "params": {"image": sha}}]}})
    assert r.status_code == 422
    assert "未知工具" in r.text


def test_rule_agent_intent(client):
    # 零参数工具 → 规则直通 draft_plan
    r = client.post("/api/sessions/s1/plan",
                    json={"intent": "来个 ping 测试", "context": {}})
    body = r.json()
    assert body["kind"] == "draft_plan"
    assert body["plan"]["spec"]["steps"][0]["tool"] == "echo.ping"
    assert body["plan"]["status"] == "draft"
    # 命中但缺必填参数 → 追问并列出待补参数
    r1 = client.post("/api/sessions/s1/plan",
                     json={"intent": "做个回显测试", "context": {}})
    b1 = r1.json()
    assert b1["kind"] == "need_clarification"
    assert "echo.run" in b1["question"] and "image" in b1["question"]
    # 未知意图 → 追问
    r2 = client.post("/api/sessions/s1/plan",
                     json={"intent": "完全无关的请求", "context": {}})
    assert r2.json()["kind"] == "need_clarification"


def test_cancel_endpoint(client):
    sha = upload(client)
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "取消",
                 "steps": [{"key": "s1", "tool": "echo.slow",
                            "params": {"image": sha}}]}}).json()
    client.post(f"/api/plans/{plan['id']}/confirm", json={"approvals": {}})
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    time.sleep(0.2)
    assert client.post(f"/api/tasks/{tid}/cancel").json()["cancelled"]
    task = wait_task(client, tid)
    assert task["status"] == "cancelled"


def test_sse_replay_after_done(client):
    """任务完成后再订阅: 历史补放 + done 关流."""
    sha = upload(client)
    plan = client.post("/api/plans", json={
        "session_id": "s1",
        "spec": {"intent": "SSE",
                 "steps": [{"key": "s1", "tool": "echo.run",
                            "params": {"image": sha}}]}}).json()
    client.post(f"/api/plans/{plan['id']}/confirm", json={"approvals": {}})
    tid = client.post(f"/api/plans/{plan['id']}/run").json()["task_id"]
    wait_task(client, tid)

    events = []
    with client.stream("GET", f"/api/tasks/{tid}/events") as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        for line in resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[len("data: "):]))
            if events and events[-1].get("type") == "done":
                break
    types = [e["type"] for e in events]
    assert "task.state" in types and "done" in types
    assert events[-1]["outcome"] == "succeeded"


def test_sse_404_and_tasks_list(client):
    assert client.get("/api/tasks/nope/events").status_code == 404
    assert client.get("/api/tasks").json()["tasks"] == []


def test_upload_size_limit(client, monkeypatch):
    """M4 (2026-12-04): 超过上限的上传返回 413, 不再整文件进内存."""
    from algohub.routers import uploads as uploads_mod
    monkeypatch.setattr(uploads_mod, "_MAX_UPLOAD_BYTES", 1024)
    r = client.post("/api/uploads",
                    files={"file": ("big.bin", b"x" * 4096,
                                    "application/octet-stream")})
    assert r.status_code == 413
    # 上限内仍正常
    r2 = client.post("/api/uploads",
                     files={"file": ("ok.txt", b"hi", "text/plain")})
    assert r2.status_code == 200
