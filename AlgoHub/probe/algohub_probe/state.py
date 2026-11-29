"""state — probe 共享状态: 用户操作流 / 错误环形缓冲 / 只读快照.

契约三分段 (设计稿 §5.2):
software: name/version/routes/capabilities/config(脱敏)
runtime : uptime/memory(尽力而为)/recent_errors
user    : recent_actions
"""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any

_SECRET_MARKERS = ("key", "secret", "token", "password", "credential")


def _mask(value: Any) -> Any:
    """递归脱敏: 键名含敏感词 → 值替换为 ***."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if any(m in str(k).lower() for m in _SECRET_MARKERS):
                out[k] = "***"
            else:
                out[k] = _mask(v)
        return out
    if isinstance(value, list):
        return [_mask(v) for v in value]
    return value


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ProbeState:
    """宿主内共享的 probe 状态; 业务代码通过 track()/record_error() 埋点."""

    def __init__(self, app_name: str, version: str = "unknown",
                 capabilities: list[str] | None = None,
                 config: dict | None = None,
                 actions_limit: int = 100, errors_limit: int = 50):
        self.app_name = app_name
        self.version = version
        self.capabilities = list(capabilities or [])
        self.config = dict(config or {})
        self.started_at = time.time()
        self._actions: deque[dict] = deque(maxlen=actions_limit)
        self._errors: deque[dict] = deque(maxlen=errors_limit)
        self._lock = threading.Lock()

    # ------------------------------------------------------------- 埋点 API
    def track(self, event: str, detail: dict | None = None,
              session: str | None = None) -> None:
        """记录一次用户操作 (业务代码手动埋点)."""
        with self._lock:
            self._actions.append({"at": _now(), "event": event,
                                  "detail": detail or {},
                                  "session": session})

    def record_error(self, where: str, summary: str) -> None:
        """记录一次异常 (宿主异常处理器调用)."""
        with self._lock:
            self._errors.append({"at": _now(), "where": where,
                                 "summary": summary[:500]})

    # ------------------------------------------------------------- 快照
    def snapshot(self, app=None) -> dict:
        """只读快照; app 为 FastAPI 实例时自动带出路由清单."""
        with self._lock:
            actions = list(self._actions)
            errors = list(self._errors)
        routes: list[str] = _collect_paths(app) if app is not None else []
        return {
            "software": {
                "name": self.app_name,
                "version": self.version,
                "routes": routes,
                "capabilities": list(self.capabilities),
                "config": _mask(self.config),
            },
            "runtime": {
                "uptime_s": round(time.time() - self.started_at, 1),
                "memory_mb": self._memory_mb(),
                "recent_errors": errors,
            },
            "user": {
                "recent_actions": actions,
            },
        }

    def _memory_mb(self) -> float | None:
        try:
            import psutil
            return round(psutil.Process().memory_info().rss / 1048576, 1)
        except Exception:  # psutil 未装 → 尽力而为
            return None


def _collect_paths(app) -> list[str]:
    """递归收集路由路径.

    兼容两种 FastAPI 形态: 旧版 include_router 直接复制 APIRoute;
    新版 (0.13x+) 懒封装为 _IncludedRouter, 真实路由在其 original_router.routes.
    """
    paths: set[str] = set()

    def walk(routes) -> None:
        for r in routes:
            path = getattr(r, "path", None)
            if path:
                paths.add(path)
            orig = getattr(r, "original_router", None)
            if orig is not None and getattr(orig, "routes", None):
                walk(orig.routes)
            elif getattr(r, "routes", None):
                walk(r.routes)

    walk(getattr(app, "routes", []))
    return sorted(paths)
