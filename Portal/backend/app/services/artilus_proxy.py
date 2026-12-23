"""Bounded proxy calls from the public browser route to local Artilus services."""
from __future__ import annotations

from uuid import UUID

import httpx

from . import artilus


async def download_artifact(client: httpx.AsyncClient, job_id: str, filename: str) -> tuple[bytes, str, str]:
    expected = str(UUID(job_id))
    if expected != job_id or filename not in {"scene.glb", "animation.mp4", "guide.mp4"}:
        raise ValueError("artifact not found")
    base = artilus._loopback_base()
    if base is None:
        raise RuntimeError("只允许下载本机生成服务的指定产物")
    url = f"{base}/api/artilus/artifacts/{job_id}/{filename}"
    response = await client.get(url, timeout=60)
    if response.status_code != 200:
        raise ValueError("artifact not found")
    data = response.content
    if len(data) > 128 * 1024 * 1024:
        raise RuntimeError("generated artifact exceeds the download budget")
    mime = "model/gltf-binary" if filename == "scene.glb" else "video/mp4"
    return data, mime, filename


async def generate_animation(client: httpx.AsyncClient, request: dict) -> tuple[bytes, str, dict[str, str]]:
    caps = artilus.capabilities()
    if not caps.video:
        raise RuntimeError(caps.reason)
    base = artilus._loopback_base()
    if base is None:
        raise RuntimeError("只允许访问本机动画服务")
    response = await client.post(base + "/api/artilus/animations", json=request, timeout=600)
    if response.status_code != 200:
        raise RuntimeError("真实视频生成未完成；请检查模型、权重与 ComfyUI 节点配置")
    data = response.content
    if len(data) > 128 * 1024 * 1024:
        raise RuntimeError("generated animation exceeds the download budget")
    headers = {key: response.headers[key] for key in ("x-artilus-route", "x-artilus-result") if key in response.headers}
    return data, "video/mp4", headers
