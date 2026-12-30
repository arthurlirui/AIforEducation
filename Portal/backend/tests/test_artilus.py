"""Artilus curated assets, live-service boundaries and production static hosting."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.artilus_schema import SceneSpec
from app.main import create_app
from app.services import artilus


@pytest.fixture(autouse=True)
def no_live_services(monkeypatch):
    for key in ("ARTILUS_MULTIMODAL", "ARTILUS_VIDEO_ENABLED", "ARTILUS_GENERATION_URL"):
        monkeypatch.delenv(key, raising=False)


def _tmp_asset(root, relative):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG" + b"\x00" * 4)


def test_catalog_has_real_exhibits_and_explicit_rights():
    data = artilus.catalog()
    assert len(data["artworks"]) == 21
    assert len(data["chapters"]) == 6
    assert tuple(data["scenes"]) == ("gallery", "world")
    assert {a["mesh"] for a in data["artworks"]} >= {
        "StarryNight", "MonaLisa", "LadyErmine", "GinevraDeBenci", "ProphetJeremiah", "CastelfrancoMadonna",
        "BattledoreShuttlecock", "SonjaKnips", "AntonyCleopatra",
    }
    assert data["bounds"] == {"x": 12.65, "z": 18.45}
    assert all(a["rights_status"] == "original_public_domain_digital_source_pending" for a in data["artworks"])


def test_capabilities_do_not_report_a_url_as_live_inference(monkeypatch):
    monkeypatch.setenv("ARTILUS_GENERATION_URL", "http://example.com/external-service")
    caps = artilus.capabilities()
    assert not caps.live_generation
    assert not caps.multimodal
    assert not caps.video
    assert not artilus._loopback_base()
    assert any("ARTILUS_MULTIMODAL" in reason for reason in caps.missing)


def test_generation_requires_configured_service():
    client = TestClient(create_app())
    result = client.post("/api/artilus/scene-plans", json={"painting": "starry-night"})
    assert result.status_code == 503
    assert "真实生成" in result.json()["detail"]


def test_upload_guard_is_server_side():
    client = TestClient(create_app())
    result = client.post("/api/artilus/scene-plans", json={"painting": "custom", "image": "https://example.com/a.png"})
    assert result.status_code == 422


def test_scene_spec_requires_geometry_and_valid_palette():
    payload = {
        "title": "天空中的学习",
        "summary": "一幅画转化为可探索的空间方案。",
        "palette": ["#163B46", "#40C0B3", "#F07152"],
        "layers": [
            {"id": "tree", "name": "前景之树", "role": "foreground", "kind": "tree", "color": "#163B46", "position": [0, 0, -4], "scale": [1, 5, 1]},
            {"id": "village", "name": "村庄", "role": "midground", "kind": "architecture", "color": "#40C0B3", "position": [2, 0, 2], "scale": [4, 3, 2]},
            {"id": "sky", "name": "星空", "role": "sky", "kind": "lights", "color": "#F07152", "position": [0, 10, 5], "scale": [8, 8, 8]},
        ],
        "camera_moves": ["全景", "走向前景", "抬头看星空"],
    }
    spec = SceneSpec.model_validate(payload)
    assert len(spec.layers) == 3
    assert spec.layers[0].rotation == [0.0, 0.0, 0.0]
    payload["palette"][0] = "not-a-color"
    with pytest.raises(ValidationError):
        SceneSpec.model_validate(payload)


def test_artilus_folder_is_not_captured_by_spa(tmp_path, monkeypatch):
    _tmp_asset(tmp_path, "artilus/assets/gallery-poster.png")
    _tmp_asset(tmp_path, "artilus/curated.json")
    _tmp_asset(tmp_path, "index.html")
    monkeypatch.setattr("app.config.DIST_DIR", tmp_path)
    client = TestClient(create_app())
    assert client.get("/artilus/assets/gallery-poster.png").status_code == 200
    assert client.get("/artilus/assets/missing.png").status_code == 404
    assert client.get("/artilus/curated.json").status_code == 200


def test_blender_download_is_whitelisted(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_REPO_ROOT", str(tmp_path))
    _tmp_asset(tmp_path, "Portal/assets/artilus/museum.blend")
    client = TestClient(create_app())
    assert client.get("/media/Portal/assets/artilus/museum.blend").status_code == 200
    assert client.get("/media/Portal/secrets/credentials.json").status_code == 404
