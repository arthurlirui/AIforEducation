"""router — FastAPI 宿主形态: 一行挂载只读 probe 端点.

    from algohub_probe import probe_router
    state = ProbeState("ArtRealm3D", version="1.2.0",
                       capabilities=["3d-tour"], config={"api_key": "..."})
    app.include_router(probe_router(state, token="optional"))
    # 业务代码: state.track("chapter.open", {"chapter": "starry_night"})
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from .state import ProbeState


def probe_router(state: ProbeState | None = None, *,
                 app_name: str = "unknown-app", token: str | None = None,
                 **state_kwargs) -> APIRouter:
    """创建 /algohub/probe 只读端点; router.state 保留埋点句柄."""
    if state is None:
        state = ProbeState(app_name, **state_kwargs)
    router = APIRouter(tags=["algohub-probe"])

    @router.get("/algohub/probe")
    async def probe(request: Request):
        if token and request.headers.get("x-algohub-token") != token:
            raise HTTPException(401, "probe token 校验失败")
        return state.snapshot(app=request.app)

    router.state = state  # type: ignore[attr-defined]
    return router
