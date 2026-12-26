"""Curated content and honest, local-service-only live-generation bridge."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .. import config
from ..artilus_schema import Capabilities, ScenePlanResponse, SceneSpec

_DATA = Path(__file__).resolve().parent.parent / "data" / "artilus.json"


def catalog() -> dict:
    data = json.loads(_DATA.read_text(encoding="utf-8"))
    artworks = data.get("artworks", [])
    if not artworks or len({a.get("id") for a in artworks}) != len(artworks):
        raise RuntimeError("invalid Artilus artwork catalog")
    return data


_SCAN_DATA = _DATA.parent / "scan.json"


def scan_exhibits() -> dict:
    data = json.loads(_SCAN_DATA.read_text(encoding="utf-8"))
    exhibits = data.get("exhibits", [])
    if not exhibits or len({e.get("id") for e in exhibits}) != len(exhibits):
        raise RuntimeError("invalid Artilus scan exhibition catalogue")
    for exhibit in exhibits:
        spots = exhibit.get("hotspots", [])
        if len(spots) < 2 or len({s.get("id") for s in spots}) != len(spots):
            raise RuntimeError(f"invalid scan hotspots for {exhibit.get('id')}")
        for spot in spots:
            if not spot.get("detail_image") or not spot.get("rect") or len(spot["rect"]) != 4:
                raise RuntimeError(f"incomplete scan hotspot for {exhibit.get('id')}/{spot.get('id')}")
    return data


def _loopback_base() -> str | None:
    raw = os.environ.get("ARTILUS_GENERATION_URL", "http://127.0.0.1:8712").rstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.path:
        return None
    try:
        port = parsed.port or 80
    except ValueError:
        return None
    return f"http://{parsed.hostname}:{port}"


def _blender() -> str | None:
    explicit = os.environ.get("ARTILUS_BLENDER_PATH")
    return explicit if explicit and Path(explicit).is_file() else shutil.which("blender")


def capabilities() -> Capabilities:
    multimodal = bool(os.environ.get("ARTILUS_MULTIMODAL", "").strip() == "1")
    blender = bool(_blender())
    # A local URL alone is not evidence that a live GPU model is available.
    video = bool(os.environ.get("ARTILUS_VIDEO_ENABLED", "").strip() == "1")
    missing = []
    if not multimodal:
        missing.append("ARTILUS_MULTIMODAL=1（多模态服务预检已完成）")
    if not blender:
        missing.append("Blender 可执行文件")
    if not video:
        missing.append("ARTILUS_VIDEO_ENABLED=1（ComfyUI 与所需权重已预检）")
    base = _loopback_base()
    if base is None:
        missing.append("有效的本机 ARTILUS_GENERATION_URL")
    ready = multimodal and blender and base is not None
    if ready and video:
        reason = "场景策划与视频服务均已声明就绪，提交时将再次验证。"
    elif ready:
        reason = "场景策划依赖已声明就绪（提交时再验证）；真实视频服务尚未配置或未验证。"
    else:
        reason = "真实生成尚不可用：" + "；".join(missing)
    return Capabilities(live_generation=ready, multimodal=multimodal, blender=blender,
                        video=video, missing=missing, reason=reason)


async def generate_scene_plan(client: httpx.AsyncClient, payload: dict) -> ScenePlanResponse:
    caps = capabilities()
    if not caps.live_generation:
        raise RuntimeError(caps.reason)
    base = _loopback_base()
    if base is None:
        raise RuntimeError("只允许访问本机生成服务")
    response = await client.post(base + "/api/artilus/scene-plans", json=payload, timeout=120)
    if response.status_code != 200:
        raise RuntimeError("生成服务未能完成请求")
    data = response.json()
    # Re-validate the remote result rather than trusting arbitrary JSON or paths.
    SceneSpec.model_validate(data.get("spec"))
    return ScenePlanResponse.model_validate(data)
