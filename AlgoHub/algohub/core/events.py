"""events — 每任务一个事件总线: 执行器线程发布, SSE 订阅者 asyncio 队列.

线程安全: publish 可在任意线程调用, 经 loop.call_soon_threadsafe 投递;
历史缓冲用于 SSE 重连补放与测试断言.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

_HISTORY_LIMIT = 2000


class TaskEventBus:
    def __init__(self):
        self._lock = threading.Lock()
        self._history: dict[str, list[dict]] = {}
        self._seq: dict[str, int] = {}
        self._subs: dict[str, list[tuple[asyncio.AbstractEventLoop,
                                         asyncio.Queue]]] = {}

    # ------------------------------------------------------------------ 订阅
    def subscribe(self, task_id: str) -> asyncio.Queue:
        """订阅任务事件; 返回的 queue 收到完整事件 dict (含 seq)."""
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        with self._lock:
            self._subs.setdefault(task_id, []).append((loop, q))
        return q

    def unsubscribe(self, task_id: str, q: asyncio.Queue) -> None:
        with self._lock:
            subs = self._subs.get(task_id, [])
            self._subs[task_id] = [s for s in subs if s[1] is not q]

    # ------------------------------------------------------------------ 发布
    def publish(self, task_id: str, event: dict[str, Any]) -> dict:
        """发布事件 (任意线程); 自动带 seq, 存历史并投递全部订阅者."""
        with self._lock:
            seq = self._seq.get(task_id, 0) + 1
            self._seq[task_id] = seq
            event = {"seq": seq, **event}
            hist = self._history.setdefault(task_id, [])
            hist.append(event)
            if len(hist) > _HISTORY_LIMIT:
                del hist[: len(hist) - _HISTORY_LIMIT]
            subs = list(self._subs.get(task_id, []))
        for loop, q in subs:
            def _put(q=q):
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:  # 订阅者落后 → 丢弃旧事件保住流
                    try:
                        q.get_nowait()
                        q.put_nowait(event)
                    except Exception:  # pragma: no cover
                        pass
            try:
                loop.call_soon_threadsafe(_put)
            except RuntimeError:  # loop 已关闭: 订阅者消失
                self.unsubscribe(task_id, q)
        return event

    # ------------------------------------------------------------------ 查询
    def history(self, task_id: str) -> list[dict]:
        with self._lock:
            return list(self._history.get(task_id, []))

    def last_seq(self, task_id: str) -> int:
        with self._lock:
            return self._seq.get(task_id, 0)
