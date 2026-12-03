"""platform — 平台装配: 把 config/store/工件/注册表/事件/执行器/Agent 拼起来."""

from __future__ import annotations

from pathlib import Path

from .config import AlgoHubConfig
from .core.artifacts import ArtifactStore
from .core.events import TaskEventBus
from .core.executor import Executor
from .core.registry import DiscoveryReport, Registry, discover
from .core.sandbox.runner import (Sandbox, make_cli_runner,
                                  make_code_runner, make_skill_runner)
from .core.skills.loader import SkillIndex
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

        # T2 技能系统: 目录加载, 失败仅记录
        self.skills = SkillIndex()
        if cfg.skills_dirs:
            self.skills.load_dirs(cfg.skills_dirs)

        # T3 沙箱 + 执行器钩子注入 (skill/code/cli 三类步骤)
        self.sandbox = Sandbox(data / "sandbox", cfg.sandbox,
                               self.artifacts)
        self.executor.skill_runner = make_skill_runner(self.skills,
                                                       self.sandbox)
        self.executor.code_runner = make_code_runner(self.sandbox)
        self.executor.cli_runner = make_cli_runner(self.sandbox)
        # H2: 技能权限查询 — 未知技能保守按 confirm (fail-safe)
        self.executor.skill_permission_fn = self._skill_permission

        self.discovery: DiscoveryReport | None = None
        # Agent: 分层运行时 (规则→技能→LLM); LLM 可选, 初始化失败仅降级
        llm = None
        if cfg.llm.enabled:
            try:
                from .core.agent.runtime import PydanticAIRuntime
                llm = PydanticAIRuntime(cfg.llm, self.registry, self.skills)
            except Exception as e:  # 未安装/配置错 → 纯规则路由
                self.agent_llm_error = str(e)
        from .core.agent.runtime import LayeredAgent
        from .core.skills.crystallizer import Crystallizer
        self.agent = LayeredAgent(self.registry, skills=self.skills, llm=llm)
        self.crystallizer = Crystallizer(self.skills,
                                         data / "skills_crystallized",
                                         self.store, self.artifacts)

    def _skill_permission(self, skill_id: str) -> str:
        skill = self.skills.get(skill_id)
        return skill.manifest.permission if skill is not None else "confirm"

    def load_adapters(self) -> DiscoveryReport:
        self.discovery = discover(self.registry, self.cfg.adapters,
                                  self.cfg.module_paths)
        return self.discovery

    def close(self) -> None:
        self.executor.shutdown()
        self.store.close()
