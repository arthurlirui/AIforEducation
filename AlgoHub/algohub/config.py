"""config — algohub.yaml 加载 (支持 ${ENV_VAR} 替换)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

_ENV_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


class LLMConfig(BaseModel):
    """Agent 运行时 LLM 配置; enabled=False 时仅规则路由+技能匹配."""

    enabled: bool = False
    base_url: str = ""
    model: str = ""
    api_key_env: str = "ALGOHUB_LLM_API_KEY"

    def api_key(self) -> str:
        return os.environ.get(self.api_key_env, "")


class SandboxConfig(BaseModel):
    """T3 动态接管沙箱资源限制."""

    timeout_s: int = 120
    memory_mb: int = 2048
    output_limit: int = 1_000_000  # stdout/stderr 合计截断阈值(字节)


class HostConfig(BaseModel):
    """宿主 probe 端点登记."""

    url: str
    token: str = ""


class AlgoHubConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8720
    data_dir: str = "./data"
    adapters: list[str] = Field(default_factory=list)
    skills_dirs: list[str] = Field(default_factory=lambda: ["./skills"])
    module_paths: list[str] = Field(default_factory=list)
    auto_approve: bool = True
    gpu_limit: int = 1
    llm: LLMConfig = Field(default_factory=LLMConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)
    hosts: dict[str, HostConfig] = Field(default_factory=dict)

    def resolve(self, base: Path) -> "AlgoHubConfig":
        """把相对路径(data_dir/skills_dirs/module_paths)锚定到 base 目录."""
        cfg = self.model_copy(deep=True)

        def _rp(p: str) -> str:
            q = Path(p)
            return str(q) if q.is_absolute() else str((base / q).resolve())

        cfg.data_dir = _rp(self.data_dir)
        cfg.skills_dirs = [_rp(p) for p in self.skills_dirs]
        cfg.module_paths = [_rp(p) for p in self.module_paths]
        return cfg


def _substitute_env(value: Any) -> Any:
    """递归替换字符串中的 ${VAR}; 未定义的环境变量替换为空串."""
    if isinstance(value, str):
        return _ENV_RE.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, dict):
        return {k: _substitute_env(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_substitute_env(v) for v in value]
    return value


def load_config(path: str | Path | None = None) -> AlgoHubConfig:
    """加载配置; path 为 None 时使用包内置默认值 (data_dir=./data)."""
    if path is None:
        return AlgoHubConfig().resolve(Path.cwd())
    p = Path(path)
    with p.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    cfg = AlgoHubConfig.model_validate(_substitute_env(raw))
    return cfg.resolve(p.parent.resolve())
