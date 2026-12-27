"""Artilus live backend tests: fake LMM/transport plus deterministic local paths.

No test in this module calls an external LLM or ComfyUI service. The separately
opted-in Blender smoke test invokes only a caller-selected local Blender binary.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import struct
import threading
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from oilpainting_studio.artilus import planner
from oilpainting_studio.artilus.api import (
    get_artilus_settings,
    get_gpu_lock,
    get_llm_client,
    router,
)
from oilpainting_studio.artilus.planner import planning_messages
from oilpainting_studio.artilus.schemas import ScenePlanRequest
from oilpainting_studio.common.config import Settings
from oilpainting_studio.common.llm_client import LLMClient, LLM_ERROR_PREFIX


def _spec() -> dict:
    return {
        "title": "Starlight lesson",
        "summary": "A calm village beneath a moving sky.",
        "palette": ["#163B46", "#40C0B3", "#F07152"],
        "layers": [
            {
                "id": "tree",
                "name": "Cypress",
                "role": "foreground",
                "kind": "tree",
                "color": "#163B46",
                "position": [-3, 0, -2],
                "scale": [1, 2, 1],
                "rotation": [0, 0, 0],
            },
            {
                "id": "village",
                "name": "Village",
                "role": "midground",
                "kind": "architecture",
                "color": "#40C0B3",
                "position": [1, 0, 2],
                "scale": [2, 1, 1],
                "rotation": [0, 0, 0],
            },
            {
                "id": "sky",
                "name": "Stars",
                "role": "sky",
                "kind": "lights",
                "color": "#F07152",
                "position": [0, 6, 3],
                "scale": [3, 3, 3],
                "rotation": [0, 0, 0],
            },
        ],
        "camera_moves": ["village overview", "approach cypress", "look at stars"],
        "narration": "Compare the quiet ground with the moving sky.",
    }


def _data_url(fmt="PNG", size=(8, 6), color=(20, 40, 60)) -> str:
    output = BytesIO()
    Image.new("RGB", size, color).save(output, format=fmt)
    mime = "image/png" if fmt == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(output.getvalue()).decode('ascii')}"


class FakeLMM:
    def __init__(self, result=None, raw="ok"):
        self.result = _spec() if result is None else result
        self.raw = raw
        self.calls = []
        self.closed = False

    async def chat_json(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return self.result, self.raw

    async def aclose(self):
        self.closed = True


def _settings(tmp_path, **updates) -> Settings:
    values = {
        "llm_api_key": "sk-test-do-not-return",
        "llm_base_url": "https://unit.invalid/v1",
        "llm_model": "unit-multimodal-model",
        "artilus_output_dir": tmp_path,
    }
    values.update(updates)
    return Settings(**values)


def _client(settings: Settings, llm=None):
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_artilus_settings] = lambda: settings
    if llm is not None:
        app.dependency_overrides[get_llm_client] = lambda: llm
    lock = threading.Lock()
    app.dependency_overrides[get_gpu_lock] = lambda: lock
    return TestClient(app)


def _mesh_path(tmp_path: Path) -> Path:
    trimesh = pytest.importorskip("trimesh")
    path = tmp_path / "curated.glb"
    trimesh.creation.box(extents=[1, 1, 1]).export(str(path))
    return path


@pytest.mark.asyncio
async def test_llm_multimodal_mock_transport_and_legacy_text():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = json.loads(request.content)
        content = body["messages"][-1]["content"]
        response_content = "text answer" if isinstance(content, str) else json.dumps(_spec())
        return httpx.Response(200, json={"choices": [{"message": {"content": response_content}}]})

    llm = LLMClient("https://unit.invalid/v1", "sk-test-secret", "unit-multimodal-model")
    llm._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    messages = planning_messages(ScenePlanRequest(image=_data_url(), intent="teach depth"))
    parsed, _ = await llm.chat_json(messages, retries=1)
    assert parsed["title"] == "Starlight lesson"
    parts = json.loads(seen[0].content)["messages"][-1]["content"]
    assert parts[0]["type"] == "text"
    assert parts[1] == {
        "type": "image_url",
        "image_url": {"url": _data_url()},
    }
    assert "sk-test-secret" not in seen[0].content.decode()

    # Existing text-only call sites retain their original shape and behavior.
    answer = await llm.chat([{"role": "user", "content": "hello"}], retries=1)
    assert answer == "text answer"
    assert json.loads(seen[1].content)["messages"][-1]["content"] == "hello"
    await llm.aclose()


@pytest.mark.asyncio
async def test_llm_provider_error_redacts_credentials(caplog):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text='{"error":"sk-test-secret leaked upstream"}')

    llm = LLMClient("https://unit.invalid/v1", "sk-test-secret", "unit-model")
    llm._http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    raw = await llm.chat([{"role": "user", "content": "hello"}], retries=1)
    assert raw.startswith(LLM_ERROR_PREFIX)
    assert "sk-test-secret" not in raw
    assert "sk-test-secret" not in caplog.text
    await llm.aclose()


def test_scene_plan_fake_lmm_validates_schema_and_payload(tmp_path):
    llm = FakeLMM()
    client = _client(_settings(tmp_path), llm)
    response = client.post(
        "/api/artilus/scene-plans",
        json={"painting": "custom", "image": _data_url(), "intent": "show the tree"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "multimodal-live"
    assert body["provider"] == "unit-multimodal-model"
    assert body["spec"]["title"] == "Starlight lesson"
    assert body["artifacts"] == {}
    assert llm.closed
    messages, kwargs = llm.calls[0]
    assert messages[-1]["content"][0]["type"] == "text"
    assert messages[-1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert kwargs["model"] == "unit-multimodal-model"
    serialized = json.dumps(body)
    assert "sk-test" not in serialized and "unit.invalid" not in serialized


def test_scene_plan_curated_image_and_provider_errors(tmp_path):
    llm = FakeLMM()
    client = _client(_settings(tmp_path), llm)
    response = client.post("/api/artilus/scene-plans", json={"painting": "starry-night"})
    assert response.status_code == 200
    assert llm.calls[0][0][-1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")

    bad = FakeLMM(result={"title": "untrusted incomplete output"})
    response = _client(_settings(tmp_path), bad).post(
        "/api/artilus/scene-plans", json={"painting": "starry-night"}
    )
    assert response.status_code == 502
    assert "untrusted incomplete output" not in response.text
    assert list(tmp_path.iterdir()) == []

    unavailable = FakeLMM(result=None, raw=f"{LLM_ERROR_PREFIX} HTTP 401: sk-test-do-not-return]")
    response = _client(_settings(tmp_path), unavailable).post(
        "/api/artilus/scene-plans", json={"painting": "starry-night"}
    )
    assert response.status_code == 502
    assert "sk-test-do-not-return" not in response.text
    assert "unit.invalid" not in response.text


def test_scene_plan_missing_llm_settings_returns_503(tmp_path):
    settings = _settings(tmp_path, llm_api_key="")
    response = _client(settings).post("/api/artilus/scene-plans", json={})
    assert response.status_code == 503
    assert "LLM_API_KEY" in response.json()["detail"]
    assert "sk-test" not in response.text


def test_image_validation_rejects_bad_bytes_limits_and_mismatch(tmp_path, monkeypatch):
    llm = FakeLMM()
    client = _client(_settings(tmp_path), llm)
    malformed = "data:image/png;base64," + base64.b64encode(b"not a png").decode()
    response = client.post("/api/artilus/scene-plans", json={"image": malformed})
    assert response.status_code == 400
    assert llm.calls == []

    mismatch = _data_url("PNG").replace("data:image/png", "data:image/jpeg", 1)
    assert client.post("/api/artilus/scene-plans", json={"image": mismatch}).status_code == 400
    too_wide = _data_url(size=(9000, 1))
    assert client.post("/api/artilus/scene-plans", json={"image": too_wide}).status_code == 400

    monkeypatch.setattr(planner, "MAX_IMAGE_BYTES", 64)
    assert client.post("/api/artilus/scene-plans", json={"image": _data_url()}).status_code == 400
    assert llm.calls == []
    assert client.post("/api/artilus/scene-plans", json={"image": "https://example.com/a.png"}).status_code == 422
    assert client.post("/api/artilus/scene-plans", json={"intent": "x" * 1201}).status_code == 422


def test_job_artifact_whitelist_and_uuid_security(tmp_path):
    settings = _settings(tmp_path)
    job_id = str(uuid4())
    job = tmp_path / job_id
    job.mkdir()
    (job / "scene.glb").write_bytes(b"glTF-test")
    (job / "spec.json").write_text("{}", encoding="utf-8")
    client = _client(settings, FakeLMM())
    assert client.get(f"/api/artilus/artifacts/{job_id}/scene.glb").status_code == 200
    assert client.get(f"/api/artilus/artifacts/{job_id}/spec.json").status_code == 404
    assert client.get("/api/artilus/artifacts/not-a-uuid/scene.glb").status_code == 404
    assert client.get(f"/api/artilus/artifacts/{uuid4()}/scene.glb").status_code == 404


def test_animation_requires_opt_in_curated_asset_and_loopback(tmp_path):
    client = _client(_settings(tmp_path), FakeLMM())
    response = client.post(
        "/api/artilus/animations",
        json={"scene_id": "starry-night", "route": "render-only"},
    )
    assert response.status_code == 503
    assert "ARTILUS_ALLOW_VIDEO=1" in response.json()["detail"]

    settings = _settings(tmp_path, artilus_allow_video=True)
    response = _client(settings, FakeLMM()).post(
        "/api/artilus/animations",
        json={"scene_id": "starry-night", "route": "render-only"},
    )
    assert response.status_code == 503
    assert "ARTILUS_CURATED_GLTF" in response.json()["detail"]

    mesh = _mesh_path(tmp_path)
    settings = _settings(
        tmp_path,
        artilus_allow_video=True,
        artilus_curated_gltf=str(mesh),
        comfy_host="example.com",
    )
    response = _client(settings, FakeLMM()).post(
        "/api/artilus/animations",
        json={"scene_id": "starry-night", "route": "wan"},
    )
    assert response.status_code == 503
    assert "loopback" in response.json()["detail"]

    # Request bodies cannot replace the operator-selected local mesh.
    response = client.post(
        "/api/artilus/animations",
        json={"scene_id": "starry-night", "route": "wan", "mesh_path": "C:/secrets/file.glb"},
    )
    assert response.status_code == 422


def test_comfy_missing_prerequisites_is_503_not_placeholder(tmp_path, monkeypatch):
    mesh = _mesh_path(tmp_path)
    settings = _settings(
        tmp_path,
        artilus_allow_video=True,
        artilus_curated_gltf=str(mesh),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/system_stats":
            return httpx.Response(200, json={})
        if request.url.path == "/object_info":
            return httpx.Response(200, json={})
        return httpx.Response(500, text="unexpected external path")

    from oilpainting_studio.common.comfy.client import ComfyClient

    monkeypatch.setattr(
        ComfyClient,
        "_get_http",
        lambda self: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    response = _client(settings, FakeLMM()).post(
        "/api/artilus/animations",
        json={"scene_id": "starry-night", "route": "wan"},
    )
    assert response.status_code == 503, response.text
    assert "missing required node classes" in response.json()["detail"]
    assert "output.mp4" not in response.text


def test_render_only_returns_real_labeled_guide_video(tmp_path):
    mesh = _mesh_path(tmp_path)
    settings = _settings(
        tmp_path,
        artilus_allow_video=True,
        artilus_curated_gltf=str(mesh),
    )
    response = _client(settings, FakeLMM()).post(
        "/api/artilus/animations",
        json={"scene_id": "starry-night", "route": "render-only"},
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("video/mp4")
    assert response.headers["x-artilus-route"] == "render-only"
    assert "no ComfyUI or AI stylization" in response.headers["x-artilus-result"]
    assert response.content[4:8] == b"ftyp"


def test_artilus_routes_mounted_on_gui_and_desktop():
    from oilpainting_studio.desktop.__main__ import app as desktop_app
    from oilpainting_studio.gui.server import app as gui_app

    for app in (desktop_app, gui_app):
        paths = set(app.openapi()["paths"])
        assert "/api/artilus/scene-plans" in paths
        assert "/api/artilus/animations" in paths
        assert "/api/artilus/artifacts/{job_id}/{filename}" in paths


def test_blender_glb_smoke(tmp_path):
    # Explicit local opt-in: never downloads Blender or any dependencies.
    executable = os.environ.get("ARTILUS_BLENDER_PATH") or shutil.which("blender")
    if not executable or not Path(executable).is_file():
        pytest.skip("caller-selected local Blender is not configured")
    settings = _settings(tmp_path, artilus_blender_path=str(executable))
    client = _client(settings, FakeLMM())
    response = client.post(
        "/api/artilus/scene-plans",
        json={"painting": "starry-night", "generate_glb": True},
    )
    assert response.status_code == 200, response.text
    artifact_url = response.json()["artifacts"]["glb"]
    assert artifact_url == f"/api/artilus/artifacts/{response.json()['plan_id']}/scene.glb"
    downloaded = client.get(artifact_url)
    assert downloaded.status_code == 200
    data = downloaded.content
    magic, version, declared_length = struct.unpack_from("<4sII", data)
    json_length, json_type = struct.unpack_from("<II", data, 12)
    document = json.loads(data[20:20 + json_length])
    assert magic == b"glTF" and version == 2
    assert declared_length == len(data) and json_type == 0x4E4F534A
    assert len(document.get("meshes", [])) >= 3
    assert len(document.get("nodes", [])) >= 3
