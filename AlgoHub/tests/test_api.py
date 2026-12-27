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
                        adapters=["echo"])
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


# ------------------------------------------------- 2026-12-26 XSS 加固回归
def test_upload_media_type_whitelist(client):
    """2026-12-26 修复: 客户端 Content-Type 不可信, 白名单外一律 415.

    旧实现照单全收 (可传 text/html 入库), 配合回发无 nosniff 即构成
    存储型 XSS → 同源脚本无鉴权调用 confirm/运行 code 步.
    """
    r = client.post("/api/uploads",
                    files={"file": ("evil.html",
                                    b"<script>alert(1)</script>",
                                    "text/html")})
    assert r.status_code == 415
    assert "不支持的文件类型" in r.text
    # 白名单内类型正常; 带 charset 参数的声明先剥离参数再比对
    assert client.post(
        "/api/uploads",
        files={"file": ("a.txt", b"hi", "text/plain; charset=utf-8")}
    ).status_code == 200


def test_upload_magic_consistency(client):
    """2026-12-26 修复: 声明类型与内容魔数一致性 — 伪造 image/png 被 415."""
    r = client.post("/api/uploads",
                    files={"file": ("fake.png", b"<html><script>x</script>",
                                    "image/png")})
    assert r.status_code == 415
    assert "魔数" in r.text
    # 真 PNG 正常入库
    import io

    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (1, 2, 3)).save(buf, format="PNG")
    r2 = client.post("/api/uploads",
                     files={"file": ("ok.png", buf.getvalue(), "image/png")})
    assert r2.status_code == 200
    assert r2.json()["artifact"]["media_type"] == "image/png"


def test_artifact_file_download_headers(client):
    """2026-12-26 修复: 文件回发带 nosniff; 非回发白名单类型强制
    octet-stream + attachment, 白名单类型按原类型内联."""
    # octet-stream (语义不明的二进制) → 强制下载
    sha = upload(client, data=b"\x00\x01binary", name="a.bin",
                 media="application/octet-stream")
    r = client.get(f"/api/artifacts/{sha}/file")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-type"].startswith("application/octet-stream")
    assert "attachment" in r.headers["content-disposition"]
    # 白名单内文本类型 → nosniff + 原类型内联 (不会被嗅探成 HTML 执行)
    sha2 = upload(client, data=b"<b>plain text, not html</b>", name="b.txt",
                  media="text/plain")
    r2 = client.get(f"/api/artifacts/{sha2}/file")
    assert r2.headers["x-content-type-options"] == "nosniff"
    assert r2.headers["content-type"].startswith("text/plain")
    assert "content-disposition" not in r2.headers


def test_artifact_file_legacy_evil_type_neutralized(client):
    """历史入库的任意类型 (如 text/html) 回发时同样被中和 —
    防御纵深: 即使存储层混入恶意类型也无法按其执行."""
    plat = client.app.state.platform
    info = plat.artifacts.save_bytes(b"<script>alert(1)</script>",
                                     "text/html", title="legacy")
    r = client.get(f"/api/artifacts/{info.id}/file")
    assert r.status_code == 200
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-type"].startswith("application/octet-stream")
    assert "attachment" in r.headers["content-disposition"]


def test_cors_only_local_dev_origins(client):
    """2026-12-26 修复: CORS 仅放行本机开发来源, 严禁 *."""
    # 恶意外源: 预检不放行 (响应不带 ACAO 头)
    r = client.options("/api/plans", headers={
        "Origin": "https://evil.example",
        "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
    # 本机开发来源: 预检放行且精确回显 (非 *)
    r2 = client.options("/api/plans", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "POST"})
    assert r2.headers["access-control-allow-origin"] == "http://localhost:5173"
