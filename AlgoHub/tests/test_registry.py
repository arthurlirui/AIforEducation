"""registry 层测试: 装饰器注册 / tool_infos / 意图匹配 / 模块发现."""

import pytest
from pydantic import BaseModel

from algohub.core.registry import (AlgorithmSpec, Registry, Reporter,
                                   RunContext, TaskCancelled, algorithm,
                                   discover)
from algohub.core.store import Store
from algohub.core.artifacts import ArtifactStore


class _In(BaseModel):
    x: int


class _Out(BaseModel):
    result: str


def _fn(params: _In, ctx) -> _Out:
    return _Out(result=str(params.x))


def test_register_and_info():
    reg = Registry()
    spec = AlgorithmSpec(id="t.demo", name="演示", fn=_fn,
                         input_model=_In, output_model=_Out,
                         deterministic=True, examples=("演示工具",))
    reg.register(spec)
    assert reg.require("t.demo").name == "演示"
    info = reg.tool_infos()[0]
    assert info["id"] == "t.demo"
    assert info["deterministic"] is True
    assert info["input_schema"]["properties"]["x"]


def test_duplicate_id_rejected():
    reg = Registry()
    spec = AlgorithmSpec(id="t.dup", name="a", fn=_fn, input_model=_In)
    reg.register(spec)
    with pytest.raises(ValueError):
        reg.register(AlgorithmSpec(id="t.dup", name="b", fn=_fn,
                                   input_model=_In))


def test_decorator_registers_to_given_registry():
    reg = Registry()

    @algorithm(id="t.deco", name="装饰器", registry=reg,
               examples=("装饰器示例",))
    def f(params: _In, ctx) -> _Out:
        return _Out(result="")

    assert reg.get("t.deco") is not None
    assert hasattr(f, "__algohub_spec__")
    # 注解不是 BaseModel → 拒绝
    with pytest.raises(TypeError):
        @algorithm(id="t.bad", name="坏", registry=reg)
        def g(params, ctx):
            pass


def test_match_examples():
    reg = Registry()
    reg.register(AlgorithmSpec(id="t.a", name="a", fn=_fn, input_model=_In,
                               examples=("波点", "草间弥生")))
    reg.register(AlgorithmSpec(id="t.b", name="b", fn=_fn, input_model=_In,
                               examples=("去噪",)))
    assert reg.match_examples("帮我把这张图做成草间弥生风格") == "t.a"
    assert reg.match_examples("做个去噪处理") == "t.b"
    assert reg.match_examples("完全无关的句子") is None


def test_discover_echo_adapter():
    reg = Registry()
    # echo 适配器注册到 default_registry; 这里验证发现机制本身
    report = discover(reg, ["echo"], [])
    assert "echo" in report.loaded
    assert report.failures == {}
    # 未知适配器 → 降级单项, 不抛异常
    report2 = discover(reg, ["nonexistent_xyz"], [])
    assert "nonexistent_xyz" in report2.failures
    assert not report2.ok


class TestRunContext:
    def test_artifact_roundtrip_and_cancel(self, tmp_path):
        store = Store(tmp_path / "a.db")
        arts = ArtifactStore(tmp_path / "data", store)
        ctx = RunContext(arts, Reporter(), __import__("threading").Event(),
                         device="cpu", task_id="task_x")
        info = ctx.save_bytes(b"payload", "text/plain", title="原")
        assert ctx.load_bytes(info.id) == b"payload"
        assert ctx.device == "cpu"
        ctx.cancel_event.set()
        with pytest.raises(TaskCancelled):
            ctx.check_cancelled()
        # reporter 订阅回调
        seen = []
        rep = Reporter()
        rep.subscribe(on_progress=lambda k, f, m: seen.append((k, f, m)))
        rep.progress(0.5, "half")
        assert seen == [("", 0.5, "half")]
