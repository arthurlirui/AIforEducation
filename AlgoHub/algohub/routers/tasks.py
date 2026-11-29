"""tasks — 任务列表 / 详情 / 取消 / SSE 事件流."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/api", tags=["tasks"])

_KEEPALIVE_S = 15.0


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.get("/tasks")
async def list_tasks(request: Request, status: str | None = None,
                     limit: int = 100):
    plat = request.app.state.platform
    rows = plat.store.list_tasks(status=status, limit=limit)
    for r in rows:
        r["steps"] = plat.store.get_steps(r["id"])
    return {"tasks": rows}


@router.get("/tasks/{task_id}")
async def get_task(task_id: str, request: Request):
    plat = request.app.state.platform
    task = plat.store.get_task(task_id)
    if task is None:
        raise HTTPException(404, f"任务不存在: {task_id}")
    task["steps"] = plat.store.get_steps(task_id)
    return task


@router.post("/tasks/{task_id}/cancel")
async def cancel_task(task_id: str, request: Request):
    plat = request.app.state.platform
    task = plat.store.get_task(task_id)
    if task is None:
        raise HTTPException(404, f"任务不存在: {task_id}")
    if task["status"] in ("succeeded", "failed", "cancelled"):
        raise HTTPException(409, f"任务已终态: {task['status']}")
    ok = plat.executor.cancel(task_id)
    return {"cancelled": ok}


@router.get("/tasks/{task_id}/events")
async def task_events(task_id: str, request: Request):
    """SSE: 先补放历史, 再直播; done 事件后关流, 空闲发 keepalive."""
    plat = request.app.state.platform
    task = plat.store.get_task(task_id)
    if task is None:
        raise HTTPException(404, f"任务不存在: {task_id}")
    queue = plat.events.subscribe(task_id)

    async def gen():
        try:
            history = plat.events.history(task_id)
            last_seq = 0
            for ev in history:
                yield _sse(ev)
                last_seq = ev["seq"]
                if ev.get("type") == "done":
                    return
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), _KEEPALIVE_S)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if ev.get("seq", 0) <= last_seq:
                    continue
                yield _sse(ev)
                if ev.get("type") == "done":
                    return
        finally:
            plat.events.unsubscribe(task_id, queue)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})
