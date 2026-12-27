"""波点生成实验台后端测试 (全离线: fake dotartkit.api, 无 numpy/PIL 依赖)。"""
from __future__ import annotations

import base64
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import dotart
from app.services.dotart import DotArtError

PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16).decode("ascii")
PNG_DATA_URL = f"data:image/png;base64,{PNG_B64}"
FAKE_PNG = b"FAKEPNG-BYTES"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DOTART_OUT_DIR", str(tmp_path / "dotart"))
    # 每个测试重置懒加载缓存, 避免跨测试泄漏
    monkeypatch.setattr(dotart, "_dotartkit", None)
    monkeypatch.setattr(dotart, "_import_error", "")
    return TestClient(create_app())


class FakeImg:
    """ stand-in for PIL Image: record save() calls. """

    def __init__(self, payload: bytes = FAKE_PNG):
        self.payload = payload
        self.saved: list[str] = []

    def save(self, path, format=None):  # noqa: A002 (对齐 PIL 签名)
        Path(path).write_bytes(self.payload)
        self.saved.append(str(path))


def _fake_api(monkeypatch, generate=None):
    """注入 fake dotartkit.api (mode_info 与真实包同构)。"""
    calls: dict = {}

    def _generate(mode, image, **kwargs):
        calls["mode"] = mode
        calls["kwargs"] = kwargs
        if generate is not None:
            return generate(mode, image, **kwargs)
        return FakeImg()

    api = SimpleNamespace(
        mode_info=lambda m: {"deps": [], "desc": f"{m}: fake"},
        generate=_generate,
    )
    monkeypatch.setattr(dotart, "_dotart_api", lambda: api)
    monkeypatch.setattr(dotart, "_import_dotartkit", lambda: SimpleNamespace())
    return api, calls




def _patch_decode(monkeypatch):
    """绕过 PIL: 输入图直接用 FakeImg。"""
    monkeypatch.setattr(dotart, "_decode_image", lambda data_url: FakeImg())


# ---------------------------------------------------------------- status

def test_status_offline(client, monkeypatch):
    def _raise():
        raise DotArtError("DotArtKit not found at /nowhere", 503)

    monkeypatch.setattr(dotart, "_import_dotartkit", _raise)
    res = client.get("/api/dotart/status")
    assert res.status_code == 200
    body = res.json()
    assert body["available"] is False
    assert "not found" in body["reason"]
    assert body["modes"] == []
    assert "black_red" in body["palettes"]


def test_status_modes_and_depth_gating(client, monkeypatch):
    _fake_api(monkeypatch)
    monkeypatch.setattr(dotart, "_depth_ready", lambda: (False, "ultralytics not installed"))
    body = client.get("/api/dotart/status").json()
    assert body["available"] is True
    ids = [m["id"] for m in body["modes"]]
    assert ids == ["seurat", "benday", "warp", "stipple", "vogel",
                   "kusama_basic", "kusama_depth"]
    depth = body["modes"][-1]
    assert depth["available"] is False
    assert "ultralytics" in depth["reason"]
    assert all(m["available"] for m in body["modes"][:-1])

    monkeypatch.setattr(dotart, "_depth_ready", lambda: (True, ""))
    body = client.get("/api/dotart/status").json()
    assert body["modes"][-1]["available"] is True


# --------------------------------------------------------------- generate

def test_generate_success_and_download(client, monkeypatch):
    _, calls = _fake_api(monkeypatch)
    _patch_decode(monkeypatch)

    res = client.post("/api/dotart/generate", json={
        "image": PNG_DATA_URL,
        "mode": "seurat",
        "options": {"dot_spacing": 99, "seed": 5},  # 99 → 白名单截断到 24
    })
    assert res.status_code == 201
    job = res.json()
    assert job["status"] == "succeeded"
    assert job["mode"] == "seurat"
    assert job["image_url"].endswith(f"/api/dotart/jobs/{job['id']}/image")
    assert calls["mode"] == "seurat"
    assert calls["kwargs"] == {"dot_spacing": 24, "seed": 5}

    # 成品与输入图可下载
    assert client.get(job["image_url"]).content == FAKE_PNG
    assert client.get(job["input_url"]).content == FAKE_PNG

    # 历史列表可见
    jobs = client.get("/api/dotart/jobs").json()
    assert [j["id"] for j in jobs] == [job["id"]]
    assert "elapsed_ms" in jobs[0]


def test_generate_kusama_depth_injects_model_paths(client, monkeypatch):
    _, calls = _fake_api(monkeypatch)
    _patch_decode(monkeypatch)
    monkeypatch.setattr(dotart, "_depth_ready", lambda: (True, ""))

    res = client.post("/api/dotart/generate", json={
        "image": PNG_DATA_URL,
        "mode": "kusama_depth",
        "options": {"palette": "black_red", "alpha": 1.5},
    })
    assert res.status_code == 201
    kw = calls["kwargs"]
    assert kw["palette"] == "black_red"
    assert kw["alpha"] == 1.5
    assert Path(kw["depth_model_path"]).as_posix().endswith("DotArtKit/models/yolo26x-depth.pt")
    assert Path(kw["sem_model_path"]).as_posix().endswith("DotArtKit/models/yolo26x-sem.pt")
    assert kw["device"] == "0"


def test_generate_validation_errors(client, monkeypatch):
    _fake_api(monkeypatch)
    _patch_decode(monkeypatch)

    # 未知模式
    res = client.post("/api/dotart/generate", json={"image": PNG_DATA_URL, "mode": "nope"})
    assert res.status_code == 400
    # 未知参数
    res = client.post("/api/dotart/generate", json={
        "image": PNG_DATA_URL, "mode": "seurat", "options": {"evil": 1}})
    assert res.status_code == 400
    assert "evil" in res.json()["detail"]
    # 非法双色板
    res = client.post("/api/dotart/generate", json={
        "image": PNG_DATA_URL, "mode": "kusama_basic", "options": {"palette": "rainbow"}})
    assert res.status_code == 400


def test_generate_rejects_non_data_url(client, monkeypatch):
    """非 data URL 图片走真实 _decode_image 的正则分支 (无需 PIL)。"""
    _fake_api(monkeypatch)
    res = client.post("/api/dotart/generate", json={
        "image": "http://x/a.png", "mode": "seurat"})
    assert res.status_code == 400
    res = client.post("/api/dotart/generate", json={
        "image": "data:image/png;base64,@@not-base64@@", "mode": "seurat"})
    assert res.status_code == 400


def test_generate_internal_failure_records_failed_job(client, monkeypatch):
    def _boom(mode, image, **kwargs):
        raise RuntimeError("density field collapsed")

    _fake_api(monkeypatch, generate=_boom)
    _patch_decode(monkeypatch)

    res = client.post("/api/dotart/generate", json={
        "image": PNG_DATA_URL, "mode": "stipple"})
    assert res.status_code == 500
    assert "density field collapsed" in res.json()["detail"]

    # 失败任务进历史: status=failed, 无图片 URL
    jobs = client.get("/api/dotart/jobs").json()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "failed"
    assert jobs[0]["image_url"] is None
    assert "density field collapsed" in jobs[0]["error"]


# ----------------------------------------------------------------- 404s

def test_job_not_found_and_bad_ids(client):
    assert client.get("/api/dotart/jobs/deadbeef").status_code == 404
    assert client.get("/api/dotart/jobs/zzz/image").status_code == 404
    # 合法格式但不存在的 id
    missing = "f" * 32
    assert client.get(f"/api/dotart/jobs/{missing}/image").status_code == 404


def test_job_persists_across_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DOTART_OUT_DIR", str(tmp_path / "dotart"))
    monkeypatch.setattr(dotart, "_dotartkit", None)
    monkeypatch.setattr(dotart, "_import_error", "")
    _fake_api(monkeypatch)
    _patch_decode(monkeypatch)

    c1 = TestClient(create_app())
    job = c1.post("/api/dotart/generate", json={
        "image": PNG_DATA_URL, "mode": "vogel"}).json()

    c2 = TestClient(create_app())  # 模拟重启: 历史从磁盘恢复
    jobs = c2.get("/api/dotart/jobs").json()
    assert [j["id"] for j in jobs] == [job["id"]]
    assert c2.get(job["image_url"]).content == FAKE_PNG
