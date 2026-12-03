"""hosts — 宿主注册表: probe 健康摘要 + 只读代理端点 (观测层 API).

H3 (2026-12-04): 旧实现把同步 httpx.get 直接跑在 async 端点里,
list_hosts 串行探测 N 个宿主最长阻塞事件循环 N×timeout; 现改用
httpx.AsyncClient 并发探测.
"""

from __future__ import annotations

import asyncio

import httpx
from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api", tags=["hosts"])

_TIMEOUT = 3.0


async def _fetch_snapshot(host) -> dict | None:
    """探活单宿主; 返回 snapshot JSON, 不可达返回 None."""
    headers = {"X-AlgoHub-Token": host.token} if host.token else {}
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(host.url, headers=headers)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError:
        return None


@router.get("/hosts")
async def list_hosts(request: Request):
    plat = request.app.state.platform
    names = list(plat.cfg.hosts.items())

    async def _one(name: str, host) -> dict:
        item = {"name": name, "url": host.url}
        snap = await _fetch_snapshot(host)
        if snap is not None:
            item["online"] = True
            item["software"] = snap.get("software", {}).get("name")
            item["uptime_s"] = snap.get("runtime", {}).get("uptime_s")
        else:
            item["online"] = False
        return item

    hosts = await asyncio.gather(*(_one(n, h) for n, h in names))
    return {"hosts": list(hosts)}


@router.get("/hosts/{name}/probe")
async def host_probe(name: str, request: Request):
    plat = request.app.state.platform
    host = plat.cfg.hosts.get(name)
    if host is None:
        raise HTTPException(404, f"宿主未登记: {name}")
    snap = await _fetch_snapshot(host)
    if snap is None:
        raise HTTPException(502, f"宿主 probe 不可达: {host.url}")
    return snap
