"""algohub_probe SDK 测试: 状态埋点/脱敏/快照 + FastAPI router + sidecar."""

import json
import time
import urllib.request

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from algohub_probe import (ProbeState, ProbeSidecar, probe_router,
                            start_sidecar)
from algohub_probe.state import _mask


# --------------------------------------------------------------------- state
def test_track_and_snapshot():
    st = ProbeState("TestApp", version="1.0",
                    capabilities=["cap-a"],
                    config={"api_key": "sk-secret", "name": "x",
                            "db": {"password": "p", "host": "h"}})
    st.track("chapter.open", {"chapter": "starry_night"}, session="s1")
    st.record_error("GET /api/x", "TypeError: boom")
    snap = st.snapshot()
    assert snap["software"]["name"] == "TestApp"
    assert snap["software"]["capabilities"] == ["cap-a"]
    # 脱敏: 敏感键 → ***, 其余保留 (含嵌套)
    assert snap["software"]["config"]["api_key"] == "***"
    assert snap["software"]["config"]["db"]["password"] == "***"
    assert snap["software"]["config"]["db"]["host"] == "h"
    assert snap["runtime"]["uptime_s"] >= 0
    assert snap["runtime"]["recent_errors"][0]["where"] == "GET /api/x"
    assert snap["user"]["recent_actions"][0]["event"] == "chapter.open"
    assert snap["software"]["routes"] == []       # 非 FastAPI 快照


def test_ring_buffer_limits():
    st = ProbeState("App", actions_limit=3, errors_limit=2)
    for i in range(5):
        st.track("e", {"i": i})
        st.record_error("w", str(i))
    snap = st.snapshot()
    assert len(snap["user"]["recent_actions"]) == 3
    assert snap["user"]["recent_actions"][-1]["detail"]["i"] == 4
    assert len(snap["runtime"]["recent_errors"]) == 2


def test_mask_recursive():
    assert _mask({"token": "t", "list": [{"api_key": "k"}, 1]}) == \
        {"token": "***", "list": [{"api_key": "***"}, 1]}


# --------------------------------------------------------------------- router
def _make_app(token=None):
    app = FastAPI()
    router = probe_router(app_name="ArtRealm3D", version="1.2.0",
                          token=token, capabilities=["3d-tour"],
                          config={"api_key": "sk"})
    app.include_router(router)

    @app.get("/api/chapters")
    def chapters():
        return []

    return app, router.state


def test_router_snapshot_with_routes():
    app, state = _make_app()
    state.track("open", session="u1")
    with TestClient(app) as client:
        r = client.get("/algohub/probe")
        assert r.status_code == 200
        body = r.json()
        assert body["software"]["name"] == "ArtRealm3D"
        assert "/api/chapters" in body["software"]["routes"]
        assert "/algohub/probe" in body["software"]["routes"]
        assert body["user"]["recent_actions"][0]["session"] == "u1"
        assert body["software"]["config"]["api_key"] == "***"


def test_router_token_enforced():
    app, _ = _make_app(token="s3cret")
    with TestClient(app) as client:
        assert client.get("/algohub/probe").status_code == 401
        r = client.get("/algohub/probe",
                       headers={"X-Algohub-Token": "s3cret"})
        assert r.status_code == 200


# -------------------------------------------------------------------- sidecar
def test_sidecar_serves_probe():
    state, sidecar = start_sidecar("DotEditor", port=0,
                                   config={"openai_key": "k"})
    try:
        state.track("generate", {"mode": "seurat"})
        time.sleep(0.05)
        with urllib.request.urlopen(sidecar.url, timeout=5) as resp:
            assert resp.status == 200
            body = json.loads(resp.read().decode("utf-8"))
        assert body["software"]["name"] == "DotEditor"
        assert body["software"]["config"]["openai_key"] == "***"
        assert body["user"]["recent_actions"][0]["detail"]["mode"] == "seurat"
        # 非 probe 路径 404
        try:
            urllib.request.urlopen(
                f"http://127.0.0.1:{sidecar.port}/other", timeout=5)
            raised = False
        except urllib.error.HTTPError as e:
            raised = e.code == 404
        assert raised
    finally:
        sidecar.stop()


def test_sidecar_token_enforced():
    state, sidecar = start_sidecar("App", port=0, token="t1")
    try:
        try:
            urllib.request.urlopen(sidecar.url, timeout=5)
            assert False, "应拒绝无 token 请求"
        except urllib.error.HTTPError as e:
            assert e.code == 401
        req = urllib.request.Request(
            sidecar.url, headers={"X-Algohub-Token": "t1"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
    finally:
        sidecar.stop()
