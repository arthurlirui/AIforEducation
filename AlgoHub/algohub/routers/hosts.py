"""hosts — 宿主注册表: probe 健康摘要 + 只读代理端点 (观测层 API)."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api", tags=["hosts"])

_TIMEOUT = 3.0


def _probe(plat, name: str) -> dict:
    host = plat.cfg.hosts.get(name)
    if host is None:
        raise HTTPException(404, f"宿主未登记: {name}")
    headers = {"X-AlgoHub-Token": host.token} if host.token else {}
    try:
        resp = httpx.get(host.url, headers=headers, timeout=_TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPError as e:
        raise HTTPException(502, f"宿主 probe 不可达: {e}")


@router.get("/hosts")
async def list_hosts(request: Request):
    plat = request.app.state.platform
    hosts = []
    for name, host in plat.cfg.hosts.items():
        item = {"name": name, "url": host.url}
        try:
            headers = {"X-AlgoHub-Token": host.token} if host.token else {}
            resp = httpx.get(host.url, headers=headers, timeout=_TIMEOUT)
            item["online"] = resp.status_code == 200
            if item["online"]:
                snap = resp.json()
                item["software"] = snap.get("software", {}).get("name")
                item["uptime_s"] = snap.get("runtime", {}).get("uptime_s")
        except httpx.HTTPError:
            item["online"] = False
        hosts.append(item)
    return {"hosts": hosts}


@router.get("/hosts/{name}/probe")
async def host_probe(name: str, request: Request):
    plat = request.app.state.platform
    return _probe(plat, name)
