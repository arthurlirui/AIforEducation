"""图生视频实验台后端测试 (全离线: MockTransport 模拟 Seedance / ComfyUI 协议)。"""
from __future__ import annotations

import asyncio
import base64
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import video_jobs
from app.services import video_providers
from app.services.video_providers import (
    ComfyuiProvider,
    PollResult,
    ProviderError,
    SeedanceProvider,
)

PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16).decode("ascii")
PNG_DATA_URL = f"data:image/png;base64,{PNG_B64}"
FAKE_VIDEO = b"\x00\x00\x00\x18ftypmp42FAKEVIDEO"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_VIDEO_OUT_DIR", str(tmp_path / "video"))
    monkeypatch.delenv("ARK_API_KEY", raising=False)
    monkeypatch.delenv("PORTAL_SEEDANCE_API_KEY", raising=False)
    return TestClient(create_app())


class FakeSeedance(SeedanceProvider):
    def __init__(self, *, lag_polls: int = 1, fail: bool = False, available: bool = True):
        super().__init__(
            api_key="test-key",
            base_url="http://fake-ark",
            model="doubao-seedance-2-6-261215",
            models=[("doubao-seedance-2-6-261215", "Seedance 2.6")],
        )
        self.lag_polls = lag_polls
        self.fail = fail
        self.available = available
        self.poll_count = 0
        self.submit_count = 0
        self.last_submit = None

    async def check_available(self):
        return (True, "") if self.available else (False, "Seedance key missing")

    async def submit(self, job_id, prompt, image, mime, params):
        self.submit_count += 1
        self.last_submit = (job_id, prompt, image, mime, params)
        if self.fail:
            raise ProviderError("provider rejected the job")
        return "task-123"

    async def poll(self, task_id):
        self.poll_count += 1
        if self.poll_count <= self.lag_polls:
            return PollResult("running")
        if self.fail:
            return PollResult("failed", error="render exploded")
        return PollResult("succeeded", video=FAKE_VIDEO, video_ext=".mp4")


class FakeComfy(ComfyuiProvider):
    def __init__(self, *, available: bool = False):
        super().__init__(base_url="http://127.0.0.1:9", model="ltx_i2v")
        self.available = available

    async def check_available(self):
        return (True, "") if self.available else (False, "Cannot reach ComfyUI at http://127.0.0.1:9")

    async def submit(self, job_id, prompt, image, mime, params):
        return "prompt-456"

    async def poll(self, task_id):
        return PollResult("succeeded", video=FAKE_VIDEO, video_ext=".mp4")


def _patch_providers(monkeypatch, seedance: FakeSeedance, comfy: FakeComfy | None = None):
    comfy = comfy or FakeComfy()
    monkeypatch.setattr(
        video_jobs, "provider_for", lambda pid: seedance if pid == "seedance" else comfy
    )


# ---------- 引擎探测 ----------

def test_providers_offline(client, monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    seedance = SeedanceProvider(
        api_key="",
        base_url="http://fake-ark",
        model="doubao-seedance-2-6-261215",
        models=[("doubao-seedance-2-6-261215", "Seedance 2.6")],
    )
    comfy = ComfyuiProvider(
        base_url="http://127.0.0.1:9",
        model="ltx_i2v",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    _patch_providers(monkeypatch, seedance, comfy)
    r = client.get("/api/video/providers")
    assert r.status_code == 200
    infos = {p["id"]: p for p in r.json()}
    assert infos["seedance"]["available"] is False
    assert "PORTAL_SEEDANCE_API_KEY" in infos["seedance"]["reason"]
    assert infos["comfyui"]["available"] is False
    assert "Cannot reach ComfyUI" in infos["comfyui"]["reason"]
    assert infos["comfyui"]["default_model"] == "ltx_i2v"
    assert infos["comfyui"]["kind"] == "local"


def test_providers_endpoint_reports_available(client, monkeypatch):
    _patch_providers(monkeypatch, FakeSeedance(available=True), FakeComfy(available=True))
    infos = {p["id"]: p for p in client.get("/api/video/providers").json()}
    assert infos["seedance"]["available"] is True
    assert infos["seedance"]["reason"] == ""
    assert infos["seedance"]["default_ratio"] == "adaptive"
    assert infos["comfyui"]["available"] is True
    assert "16:9" in infos["comfyui"]["ratios"]


# ---------- Seedance 协议 ----------

def test_seedance_submit_and_poll_protocol():
    calls: list[tuple[str, str, bytes]] = []
    state = {"polls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url), request.content))
        path = request.url.path
        if request.method == "POST" and path.endswith("/contents/generations/tasks"):
            assert request.headers["authorization"] == "Bearer test-key"
            body = json.loads(request.content)
            assert body["model"] == "doubao-seedance-2-6-261215"
            assert body["ratio"] == "adaptive"  # Seedance 2.6 first-frame 强制 adaptive
            assert body["duration"] == 5 and body["resolution"] == "720p"
            assert body["watermark"] is False
            assert body["content"][0] == {"type": "text", "text": "gentle motion"}
            img = body["content"][1]
            assert img["type"] == "image_url" and img["role"] == "first_frame"
            assert img["image_url"]["url"].startswith("data:image/png;base64,")
            return httpx.Response(200, json={"id": "task-xyz"})
        if request.method == "GET" and path.endswith("/contents/generations/tasks/task-xyz"):
            assert request.headers["authorization"] == "Bearer test-key"
            state["polls"] += 1
            if state["polls"] == 1:
                return httpx.Response(200, json={"id": "task-xyz", "status": "running"})
            return httpx.Response(200, json={
                "id": "task-xyz",
                "status": "succeeded",
                "content": {"video_url": "http://fake-cdn/video.mp4?sig=1"},
            })
        if request.method == "GET" and path == "/video.mp4":
            return httpx.Response(200, content=FAKE_VIDEO)
        return httpx.Response(404, json={"error": {"code": "NotFound", "message": "nope"}})

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            provider = SeedanceProvider(
                api_key="test-key",
                base_url="http://fake-ark/api/v3",
                model="doubao-seedance-2-6-261215",
                models=[("doubao-seedance-2-6-261215", "Seedance 2.6")],
                client=c,
            )
            assert await provider.check_available() == (True, "")
            task_id = await provider.submit(
                "job1", "gentle motion", b"PNGDATA", "image/png",
                {"model": "doubao-seedance-2-6-261215", "ratio": "16:9", "resolution": "720p", "duration": 5},
            )
            assert task_id == "task-xyz"
            first = await provider.poll(task_id)
            assert first.status == "running"
            second = await provider.poll(task_id)
            assert second.status == "succeeded"
            assert second.video == FAKE_VIDEO
            assert second.video_ext == ".mp4"

    asyncio.run(scenario())
    assert len(calls) == 4  # POST create + 2× GET status + GET video
    assert any("/video.mp4" in url for _, url, _ in calls)


def test_seedance_poll_failure_and_http_error():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/tasks/t-fail"):
            return httpx.Response(200, json={
                "id": "t-fail", "status": "failed",
                "error": {"code": "InvalidParameter", "message": "bad image"},
            })
        if request.url.path.endswith("/tasks/t-missing"):
            return httpx.Response(404, json={"error": {"code": "NotFound", "message": "no such task"}})
        return httpx.Response(404)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            provider = SeedanceProvider(
                api_key="k", base_url="http://fake-ark", model="m", models=[("m", "M")], client=c
            )
            res = await provider.poll("t-fail")
            assert res.status == "failed"
            assert "bad image" in (res.error or "")
            with pytest.raises(ProviderError) as exc:
                await provider.poll("t-missing")
            assert "404" in str(exc.value) and "no such task" in str(exc.value)

    asyncio.run(scenario())


# ---------- ComfyUI 协议 ----------

def test_comfyui_submit_and_poll_protocol(tmp_path):
    state = {"history_polls": 0, "prompt": None}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/system_stats":
            return httpx.Response(200, json={"system": {"comfyui_version": "test"}})
        if path == "/upload/image":
            body = request.content
            assert b"portal_job1.png" in body
            return httpx.Response(200, json={"name": "portal_job1.png", "subfolder": "", "type": "input"})
        if path == "/prompt":
            payload = json.loads(request.content)
            workflow = payload["prompt"]
            assert all(not str(k).startswith("_") for k in workflow)
            state["prompt"] = payload
            assert workflow["input_image"]["inputs"]["image"] == "portal_job1.png"
            assert workflow["ltx_pos"]["inputs"]["text"] == "a river at dusk"
            assert workflow["ltx_sampler"]["inputs"]["width"] == 1280
            assert workflow["ltx_sampler"]["inputs"]["height"] == 720
            assert workflow["ltx_sampler"]["inputs"]["num_frames"] == 73  # 3s * 24 + 1
            assert isinstance(workflow["ltx_sampler"]["inputs"]["seed"], int)
            assert workflow["ltx_save"]["inputs"]["frame_rate"] == 24
            assert "{{" not in json.dumps(workflow)
            return httpx.Response(200, json={"prompt_id": "p-123"})
        if path == "/history/p-123":
            state["history_polls"] += 1
            if state["history_polls"] == 1:
                return httpx.Response(200, json={})
            return httpx.Response(200, json={
                "p-123": {
                    "status": {"status_str": "success", "completed": True},
                    "outputs": {
                        "ltx_save": {"gifs": [
                            {"filename": "portal_i2v_ltx_00001.mp4", "subfolder": "", "type": "output"}
                        ]}
                    },
                }
            })
        if path == "/view":
            assert request.url.params["filename"] == "portal_i2v_ltx_00001.mp4"
            return httpx.Response(200, content=FAKE_VIDEO)
        return httpx.Response(404)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            provider = ComfyuiProvider(
                base_url="http://comfy.local", model="ltx_i2v", workflow_file="", client=c
            )
            assert await provider.check_available() == (True, "")
            task_id = await provider.submit(
                "job1", "a river at dusk", b"PNGDATA", "image/png",
                {"model": "ltx_i2v", "ratio": "16:9", "resolution": "720p", "duration": 3},
            )
            assert task_id == "p-123"
            assert (await provider.poll(task_id)).status == "running"
            done = await provider.poll(task_id)
            assert done.status == "succeeded"
            assert done.video == FAKE_VIDEO
            assert done.video_ext == ".mp4"

    asyncio.run(scenario())
    assert state["prompt"]["client_id"]


def test_comfyui_execution_error():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/history/p-err":
            return httpx.Response(200, json={
                "p-err": {
                    "status": {
                        "status_str": "error",
                        "messages": [["execution_error", {
                            "node_type": "LTXVSampler",
                            "exception_message": "CUDA out of memory",
                        }]],
                    },
                    "outputs": {},
                }
            })
        return httpx.Response(404)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            provider = ComfyuiProvider(base_url="http://comfy.local", model="ltx_i2v", workflow_file="", client=c)
            res = await provider.poll("p-err")
            assert res.status == "failed"
            assert "CUDA out of memory" in (res.error or "")

    asyncio.run(scenario())


# ---------- API 端到端 (假引擎) ----------

def test_api_generate_poll_and_download(client, monkeypatch):
    seedance = FakeSeedance(lag_polls=1)
    _patch_providers(monkeypatch, seedance)

    r = client.post("/api/video/generate", json={
        "provider": "seedance",
        "image": PNG_DATA_URL,
        "prompt": "  golden light  ",
        "duration": 5,
        "ratio": "16:9",
        "resolution": "720p",
    })
    assert r.status_code == 201
    job = r.json()
    job_id = job["id"]
    assert job["status"] == "running"
    assert job["provider_task_id"] == "task-123"
    assert job["prompt"] == "golden light"
    assert job["video_url"] is None
    assert job["input_url"] == f"/api/video/jobs/{job_id}/input"

    # 提交给引擎的参数已校正 (2.6 首帧 adaptive)
    _, prompt, image, mime, params = seedance.last_submit
    assert prompt == "golden light" and image.startswith(b"\x89PNG") and mime == "image/png"
    assert params["duration"] == 5 and params["resolution"] == "720p"
    assert params["model"] == "doubao-seedance-2-6-261215"

    # 输入图可访问
    inp = client.get(job["input_url"])
    assert inp.status_code == 200
    assert inp.content.startswith(b"\x89PNG")

    # 第一次轮询仍 running, 第二次 succeeded 并落盘
    j1 = client.get(f"/api/video/jobs/{job_id}").json()
    assert j1["status"] == "running"
    j2 = client.get(f"/api/video/jobs/{job_id}").json()
    assert j2["status"] == "succeeded"
    assert j2["video_url"] == f"/api/video/jobs/{job_id}/video"
    assert seedance.poll_count == 2

    video = client.get(j2["video_url"])
    assert video.status_code == 200
    assert video.content == FAKE_VIDEO
    assert video.headers["content-type"].startswith("video/mp4")

    # 终态不再触发引擎轮询
    client.get(f"/api/video/jobs/{job_id}")
    assert seedance.poll_count == 2

    # 历史列表包含该任务
    jobs = client.get("/api/video/jobs").json()
    assert [j["id"] for j in jobs] == [job_id]


def test_api_job_persists_across_app_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_VIDEO_OUT_DIR", str(tmp_path / "video"))
    seedance = FakeSeedance(lag_polls=0)
    _patch_providers(monkeypatch, seedance)
    c1 = TestClient(create_app())
    job_id = c1.post("/api/video/generate", json={
        "provider": "seedance", "image": PNG_DATA_URL, "prompt": "x",
    }).json()["id"]

    # 新 app 实例 + 新引擎实例 (模拟进程重启) 仍能查询并完成
    seedance2 = FakeSeedance(lag_polls=0)
    _patch_providers(monkeypatch, seedance2)
    c2 = TestClient(create_app())
    assert seedance2.submit_count == 0  # 重启后不重新提交
    done = c2.get(f"/api/video/jobs/{job_id}").json()
    assert done["status"] == "succeeded"
    assert c2.get(done["video_url"]).content == FAKE_VIDEO


def test_api_failure_paths(client, monkeypatch):
    seedance = FakeSeedance(fail=True)
    _patch_providers(monkeypatch, seedance)
    r = client.post("/api/video/generate", json={
        "provider": "seedance", "image": PNG_DATA_URL, "prompt": "x",
    })
    assert r.status_code == 201
    job = r.json()
    assert job["status"] == "failed"
    assert "provider rejected the job" in job["error"]
    assert client.get(f"/api/video/jobs/{job['id']}/video").status_code == 404

    # 成功提交后引擎返回 failed
    class PollFail(FakeSeedance):
        async def submit(self, job_id, prompt, image, mime, params):
            return "task-123"

        async def poll(self, task_id):
            return PollResult("failed", error="render exploded")

    _patch_providers(monkeypatch, PollFail())
    job = client.post("/api/video/generate", json={
        "provider": "seedance", "image": PNG_DATA_URL,
    }).json()
    assert job["status"] == "running"
    got = client.get(f"/api/video/jobs/{job['id']}").json()
    assert got["status"] == "failed" and "render exploded" in got["error"]


def test_api_validation_and_unavailable(client, monkeypatch):
    seedance = FakeSeedance(available=False)
    _patch_providers(monkeypatch, seedance)
    r = client.post("/api/video/generate", json={
        "provider": "seedance", "image": PNG_DATA_URL,
    })
    assert r.status_code == 503
    assert "key missing" in r.json()["detail"]

    seedance.available = True
    cases = [
        {"provider": "seedance", "image": "not-a-data-url"},
        {"provider": "seedance", "image": "data:image/gif;base64,R0lGOD"},
        {"provider": "seedance", "image": PNG_DATA_URL, "model": "nope"},
        {"provider": "seedance", "image": PNG_DATA_URL, "ratio": "99:1"},
        {"provider": "seedance", "image": PNG_DATA_URL, "resolution": "8k"},
        {"provider": "seedance", "image": PNG_DATA_URL, "duration": 9},
    ]
    for payload in cases:
        resp = client.post("/api/video/generate", json=payload)
        assert resp.status_code == 400, payload
        assert isinstance(resp.json()["detail"], str)

    # pydantic 层校验
    assert client.post("/api/video/generate", json={
        "provider": "unknown", "image": PNG_DATA_URL,
    }).status_code == 422
    assert client.post("/api/video/generate", json={
        "provider": "seedance", "image": PNG_DATA_URL, "prompt": "x" * 1001,
    }).status_code == 422

    # 不存在的任务 / 非法 id / 未完成视频
    assert client.get("/api/video/jobs/" + "0" * 32).status_code == 404
    assert client.get("/api/video/jobs/../../etc/passwd").status_code == 404
    assert client.get("/api/video/jobs/" + "a" * 32 + "/video").status_code == 404


def test_job_timeout_marks_failed(client, monkeypatch):
    monkeypatch.setenv("PORTAL_VIDEO_TIMEOUT", "0")
    seedance = FakeSeedance(lag_polls=99)
    _patch_providers(monkeypatch, seedance)
    job = client.post("/api/video/generate", json={
        "provider": "seedance", "image": PNG_DATA_URL,
    }).json()
    got = client.get(f"/api/video/jobs/{job['id']}").json()
    assert got["status"] == "failed"
    assert "timed out" in got["error"]
