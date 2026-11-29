"""algohub_probe — 宿主观测 SDK.

嵌入宿主软件/后端, 通过只读 HTTP 契约暴露 软件信息/运行状态/用户上下文,
供 AlgoHub 中台 Agent 的探针工具读取. 两种形态:

- FastAPI 宿主: ``app.include_router(probe_router(app_name="..."))``
- 桌面软件:     ``state, sidecar = start_sidecar(app_name="...", port=8730)``
"""

from .router import probe_router
from .sidecar import ProbeSidecar, start_sidecar
from .state import ProbeState

__all__ = ["ProbeState", "probe_router", "ProbeSidecar", "start_sidecar"]
