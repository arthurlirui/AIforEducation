"""Portal ↔ local ArtilusService contracts; no outbound network calls."""
from __future__ import annotations

import copy
from uuid import uuid4

import httpx
import pytest

from app.artilus_schema import AnimationRequest, SceneSpec
from app.services import artilus, artilus_proxy


@pytest.fixture(autouse=True)
def clear_generation_flags(monkeypatch):
    for key in ("ARTILUS_MULTIMODAL", "ARTILUS_VIDEO_ENABLED", "ARTILUS_GENERATION_URL"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def live_scene_plan(monkeypatch):
    monkeypatch.setenv("ARTILUS_MULTIMODAL", "1")
    monkeypatch.setattr(artilus, "_blender", lambda: "blender.exe")


def _plan_response():
    spec = {
        "title": "测试画境",
        "summary": "一个仅用于接口测试的结构化场景策划。",
        "palette": ["#163B46", "#40C0B3", "#F07152"],
        "layers": [
            {"id": "cypress", "name": "前景之树", "role": "foreground", "kind": "tree", "color": "#163B46", "position": [-3, 0, 1], "scale": [1, 5, 1]},
            {"id": "village", "name": "静谧的村庄", "role": "midground", "kind": "architecture", "color": "#40C0B3", "position": [2, 0, 7], "scale": [4, 3, 2]},
            {"id": "sky_lights", "name": "天空与星光", "role": "sky", "kind": "lights", "color": "#F07152", "position": [0, 15, 15], "scale": [12, 5, 3]},
        ],
        "camera_moves": ["观察全景", "接近前景", "仰望星空"],
    }
    return {"plan_id": str(uuid4()), "source": "multimodal-live", "provider": "test-vision-model", "spec": spec, "artifacts": {}}


def test_planning_capability_does_not_claim_video_ready(live_scene_plan):
    caps = artilus.capabilities()
    assert caps.live_generation
    assert not caps.video
    assert "场景策划" in caps.reason


@pytest.mark.asyncio
async def test_scene_plan_proxy_preserves_real_payload(live_scene_plan):
    async def handler(request):
        assert request.url.path == "/api/artilus/scene-plans"
        assert "authorization" not in request.headers
        return httpx.Response(200, json=_plan_response())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await artilus.generate_scene_plan(client, {"painting": "custom", "intent": "色彩观察", "image": None, "generate_glb": True})
    assert result.source == "multimodal-live"
    assert result.spec.layers[2].id == "sky_lights"


@pytest.mark.asyncio
async def test_scene_plan_proxy_rejects_bad_model_json(live_scene_plan):
    data = _plan_response()
    data["spec"]["palette"][0] = "red"
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=data))) as client:
        with pytest.raises(ValueError):
            await artilus.generate_scene_plan(client, {"painting": "custom"})


@pytest.mark.asyncio
async def test_artifact_proxy_is_uuid_and_filename_bound():
    job = str(uuid4())
    async def handler(request):
        assert request.url.path == f"/api/artilus/artifacts/{job}/scene.glb"
        return httpx.Response(200, content=b"glTFactual-data")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        data, mime, name = await artilus_proxy.download_artifact(client, job, "scene.glb")
        with pytest.raises(ValueError):
            await artilus_proxy.download_artifact(client, job, "../../etc/secrets.json")
    assert mime == "model/gltf-binary"
    assert name == "scene.glb"
    assert data == b"glTFactual-data"


@pytest.mark.asyncio
async def test_render_only_header_is_preserved(live_scene_plan, monkeypatch):
    monkeypatch.setenv("ARTILUS_VIDEO_ENABLED", "1")
    payload = {"scene_id": "starry-night", "route": "render-only"}
    assert AnimationRequest.model_validate(payload).route == "render-only"
    async def handler(_):
        return httpx.Response(200, content=b"true-guide-bytes", headers={"X-Artilus-Result": "render-only guide video; no ComfyUI or AI stylization was used"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        _, mime, headers = await artilus_proxy.generate_animation(client, payload)
    assert mime == "video/mp4"
    assert "no ComfyUI or AI stylization" in headers["x-artilus-result"]
