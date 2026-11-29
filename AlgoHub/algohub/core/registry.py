"""registry — T1 插件协议: AlgorithmSpec 声明 + 装饰器注册 + 模块发现.

AlgorithmSpec 的全部元数据同时服务三个消费者:
REST 文档(/algorithms)、前端表单(schema 自动渲染)、LLM 工具描述(tool_infos).
"""

from __future__ import annotations

import importlib
import sys
import threading
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel

from .artifacts import ArtifactStore


class TaskCancelled(Exception):
    """协作式取消: 工具在阶段边界检查并抛出."""


class Reporter:
    """进度回调桩; 执行器会把 progress/log 转成 SSE 事件."""

    def __init__(self):
        self._on_progress: list[Callable[[str, float, str], None]] = []
        self._on_log: list[Callable[[str, str], None]] = []
        self._lock = threading.Lock()

    def subscribe(self, on_progress=None, on_log=None) -> None:
        with self._lock:
            if on_progress:
                self._on_progress.append(on_progress)
            if on_log:
                self._on_log.append(on_log)

    def progress(self, fraction: float, message: str = "", key: str = "") -> None:
        with self._lock:
            cbs = list(self._on_progress)
        for cb in cbs:
            cb(key, float(fraction), message)

    def log(self, line: str, key: str = "") -> None:
        with self._lock:
            cbs = list(self._on_log)
        for cb in cbs:
            cb(key, line)


class RunContext:
    """工具运行环境: 工件读写 / 进度上报 / 取消 / 设备档位."""

    def __init__(self, artifacts: ArtifactStore, reporter: Reporter,
                 cancel_event: threading.Event, device: str = "cpu",
                 task_id: str | None = None):
        self.artifacts = artifacts
        self.reporter = reporter
        self.cancel_event = cancel_event
        self.device = device
        self.task_id = task_id

    # ------------------------------------------------------------- 工件读写
    def load_bytes(self, sha: str) -> bytes:
        return self.artifacts.read_bytes(sha)

    def load_image(self, sha: str):
        """工件 → PIL.Image; 全程内存解码, 规避 Windows 中文路径."""
        import io

        from PIL import Image
        data = self.load_bytes(sha)
        return Image.open(io.BytesIO(data)).copy()

    def save_bytes(self, data: bytes, media_type="application/octet-stream",
                   title: str = ""):
        return self.artifacts.save_bytes(data, media_type, title,
                                         task_id=self.task_id)

    def save_image(self, img, title: str = "", fmt: str = "PNG"):
        return self.artifacts.save_image(img, title, task_id=self.task_id,
                                         fmt=fmt)

    def save_text(self, text: str, title: str = ""):
        return self.artifacts.save_text(text, title, task_id=self.task_id)

    # ------------------------------------------------------------- 取消/进度
    def check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            raise TaskCancelled("任务已被取消")

    def progress(self, fraction: float, message: str = "") -> None:
        self.reporter.progress(fraction, message)


@dataclass
class AlgorithmSpec:
    """一个已注册算法的全部声明."""

    id: str
    name: str
    fn: Callable[[Any, RunContext], Any]
    input_model: type[BaseModel]
    output_model: type[BaseModel] | None = None
    version: str = "1.0"
    description: str = ""
    device: Literal["cpu", "gpu", "any"] = "cpu"
    deterministic: bool = False
    examples: tuple[str, ...] = ()
    typical_seconds: tuple[int, int] = (1, 60)

    def info(self) -> dict:
        """REST/LLM 同源的能力描述."""
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "device": self.device,
            "deterministic": self.deterministic,
            "examples": list(self.examples),
            "typical_seconds": list(self.typical_seconds),
            "input_schema": self.input_model.model_json_schema(),
        }


class Registry:
    """工具注册表; 线程安全, 支持按 examples 关键词匹配意图."""

    def __init__(self):
        self._specs: dict[str, AlgorithmSpec] = {}
        self._lock = threading.Lock()

    def register(self, spec: AlgorithmSpec) -> AlgorithmSpec:
        with self._lock:
            if spec.id in self._specs:
                raise ValueError(f"duplicate algorithm id: {spec.id}")
            self._specs[spec.id] = spec
        return spec

    def get(self, tool_id: str) -> AlgorithmSpec | None:
        return self._specs.get(tool_id)

    def require(self, tool_id: str) -> AlgorithmSpec:
        spec = self.get(tool_id)
        if spec is None:
            raise KeyError(f"unknown algorithm: {tool_id}")
        return spec

    def specs(self) -> list[AlgorithmSpec]:
        return list(self._specs.values())

    def ids(self) -> list[str]:
        return list(self._specs.keys())

    def tool_infos(self) -> list[dict]:
        return [s.info() for s in self._specs.values()]

    def match_examples(self, text: str) -> str | None:
        """规则路由: 任一 example 作为子串出现在意图文本中即命中."""
        low = text.strip().lower()
        if not low:
            return None
        for spec in self._specs.values():
            for ex in spec.examples:
                if ex and ex.lower() in low:
                    return spec.id
        return None


#: 全局默认注册表; 适配器模块在 import 时通过装饰器注册到这里.
default_registry = Registry()


def algorithm(id: str, name: str, *, version: str = "1.0",
              description: str = "", device: Literal["cpu", "gpu", "any"] = "cpu",
              deterministic: bool = False, examples: tuple[str, ...] = (),
              typical_seconds: tuple[int, int] = (1, 60),
              registry: Registry | None = None):
    """声明式注册装饰器.

    被装饰函数签名固定为 ``fn(params: <BaseModel>, ctx: RunContext)``,
    返回值应为 BaseModel 实例 (含 ``result`` 字段指向输出工件).
    """
    reg = registry or default_registry

    def deco(fn: Callable) -> Callable:
        hints = typing.get_type_hints(fn)
        input_model = hints.get("params")
        if not (isinstance(input_model, type) and issubclass(input_model, BaseModel)):
            raise TypeError(
                f"@algorithm {id}: 函数第一个参数须注解为 BaseModel 子类, "
                f"当前为 {input_model!r}")
        output_model = hints.get("return")
        if not (isinstance(output_model, type) and issubclass(output_model, BaseModel)):
            output_model = None
        spec = AlgorithmSpec(
            id=id, name=name, fn=fn, input_model=input_model,
            output_model=output_model, version=version,
            description=description, device=device,
            deterministic=deterministic, examples=tuple(examples),
            typical_seconds=tuple(typical_seconds))
        reg.register(spec)
        fn.__algohub_spec__ = spec
        return fn

    return deco


@dataclass
class DiscoveryReport:
    """适配器发现报告: 失败项仅降级, 不阻止启动."""

    loaded: list[str] = field(default_factory=list)
    failures: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.failures


def discover(registry: Registry, adapters: list[str],
             module_paths: list[str] | None = None) -> DiscoveryReport:
    """按配置导入适配器模块; module_paths 先加入 sys.path (兄弟项目包).

    适配器 import 时注册到 default_registry; 模块被缓存后重复 import 不会
    重新执行, 因此这里把 default_registry 中目标注册表缺少的 spec 同步过去,
    让调用方可以传入独立 Registry (测试隔离).
    """
    for p in module_paths or []:
        p = str(Path(p))
        if p not in sys.path:
            sys.path.insert(0, p)
    report = DiscoveryReport()
    for name in adapters:
        try:
            importlib.import_module(f"algohub.adapters.{name}")
            report.loaded.append(name)
        except Exception as e:  # 依赖缺失等 → 降级单项
            report.failures[name] = f"{type(e).__name__}: {e}"
    for spec in default_registry.specs():
        if registry.get(spec.id) is None:
            registry.register(spec)
    return report
