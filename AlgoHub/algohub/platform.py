"""platform — 平台装配: 把 config/store/工件/注册表/事件/执行器/Agent 拼起来."""

from __future__ import annotations

from pathlib import Path

from .config import AlgoHubConfig
from .core.agent.router import RuleAgent
from .core.artifacts import ArtifactStore
from .core.events import TaskEventBus
from .core.executor import Executor
from .core.registry import DiscoveryReport, Registry, discover
from .core.store import Store


class Platform:
    """FastAPI app.state.platform 挂载的唯一对象."""

    def __init__(self, cfg: AlgoHubConfig):
        self.cfg = cfg
        data = Path(cfg.data_dir)
        data.mkdir(parents=True, exist_ok=True)
        self.store = Store(data / "algohub.db")
        self.artifacts = ArtifactStore(data, self.store)
        self.registry = Registry()
        self.events = TaskEventBus()
        self.executor = Executor(self.store, self.artifacts, self.registry,
                                 self.events, gpu_limit=cfg.gpu_limit)
        # 技能系统 / 沙箱 (批次5 装配后注入 executor 钩子)
        self.skills = None
        self.discovery: DiscoveryReport | None = None
        # Agent: 规则路由为基线, LLM 运行时可替换 (批次6)
        self.agent = RuleAgent(self.registry)

    def load_adapters(self) -> DiscoveryReport:
        self.discovery = discover(self.registry, self.cfg.adapters,
                                  self.cfg.module_paths)
        return self.discovery

    def close(self) -> None:
        self.executor.shutdown()
        self.store.close()
