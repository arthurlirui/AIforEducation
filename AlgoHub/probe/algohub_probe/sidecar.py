"""sidecar — 桌面软件形态: stdlib http.server 后台线程, 零框架依赖.

    from algohub_probe import start_sidecar
    state, sidecar = start_sidecar("DotArtKitEditor", port=8730)
    state.track("generate", {"mode": "kusama_depth"})
    ...
    sidecar.stop()
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .state import ProbeState


class _Handler(BaseHTTPRequestHandler):
    state: ProbeState = None          # type: ignore[assignment]
    token: str | None = None

    def do_GET(self):  # noqa: N802 (http.server 约定)
        if self.path.split("?", 1)[0] != "/algohub/probe":
            self.send_error(404)
            return
        if self.token and self.headers.get("X-Algohub-Token") != self.token:
            self.send_error(401)
            return
        body = json.dumps(self.state.snapshot(),
                          ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # 静默: 不污染宿主控制台
        pass


class ProbeSidecar:
    """在后台线程提供 probe HTTP 端点; 面向 tkinter/pywebview 桌面软件."""

    def __init__(self, state: ProbeState, host: str = "127.0.0.1",
                 port: int = 0, token: str | None = None):
        self.state = state
        handler = type("ProbeHandler", (_Handler,),
                       {"state": state, "token": token})
        self._server = ThreadingHTTPServer((host, port), handler)
        self.port = self._server.server_address[1]
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/algohub/probe"

    def start(self) -> "ProbeSidecar":
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        name="algohub-probe", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def start_sidecar(app_name: str, port: int = 8730,
                  token: str | None = None, **state_kwargs
                  ) -> tuple[ProbeState, ProbeSidecar]:
    """一键启动; 返回 (埋点句柄, sidecar). port=0 时自动分配."""
    state = ProbeState(app_name, **state_kwargs)
    sidecar = ProbeSidecar(state, port=port, token=token).start()
    return state, sidecar
