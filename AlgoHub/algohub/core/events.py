"""events — 每任务一个事件总线: 执行器线程发布, SSE 订阅者 asyncio 队列.

线程安全: publish 可在任意线程调用, 经 loop.call_soon_threadsafe 投递;
历史缓冲用于 SSE 重连补放与测试断言.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any

_HISTORY_LIMIT = 2000
#: 单实例跟踪的任务数上限 (每任务历史 ≤ _HISTORY_LIMIT 条);
#: 超出后丢弃最老任务的历史 — 旧实现按任务只增不减, 长期运行内存泄漏
_MAX_TRACKED_TASKS = 512
#: 终止事件类型 — SSE 客户端据此结束流, 绝不可因队列满而丢弃
_TERMINAL_TYPES = {"done"}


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
            # M3: 任务数封顶 — dict 保插入序, 丢弃最老任务的历史
            if len(self._history) > _MAX_TRACKED_TASKS:
                overflow = len(self._history) - _MAX_TRACKED_TASKS
                for old in list(self._history.keys()):
                    if overflow <= 0 or old == task_id:
                        break
                    del self._history[old]
                    self._seq.pop(old, None)
                    overflow -= 1
            subs = list(self._subs.get(task_id, []))
        for loop, q in subs:
            terminal = event.get("type") in _TERMINAL_TYPES

            def _put(q=q, terminal=terminal):
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    if terminal:
                        # M3 (2026-12-04): 终止事件绝不丢弃 — 旧实现
                        # 队列满时丢最旧事件, 恰好丢掉 done 会让 SSE
                        # 客户端永远挂在 keepalive 流上. 清空积压也要送达.
                        while True:
                            try:
                                q.get_nowait()
                            except asyncio.QueueEmpty:
                                break
                        try:
                            q.put_nowait(event)
                        except Exception:  # pragma: no cover
                            pass
                    else:
                        # 订阅者落后 → 丢弃旧事件保住流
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
