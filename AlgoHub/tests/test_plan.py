"""plan 层测试: PlanSpec 校验 / 占位符解析 / 拓扑排序."""

import pytest
from pydantic import BaseModel, ValidationError

from algohub.adapters.echo import ChainInput, EchoInput
from algohub.core.plan import (PlanResult, PlanSpec, PlanStep, resolve_params,
                               sanitize_placeholders, topo_order,
                               validate_plan)
from algohub.core.registry import Registry, discover


@pytest.fixture(scope="module")
def reg():
    r = Registry()
    discover(r, ["echo"], [])
    return r


def _spec(steps, intent="测试") -> PlanSpec:
    return PlanSpec(intent=intent, steps=steps)


def test_planspec_validation():
    with pytest.raises(ValidationError):
        PlanSpec(intent="空计划", steps=[])
    with pytest.raises(ValidationError):
        PlanSpec(intent="key重复", steps=[
            PlanStep(key="a", tool="echo.run"),
            PlanStep(key="a", tool="echo.run")])


def test_validate_ok_and_placeholder(reg):
    spec = _spec([
        PlanStep(key="s1", tool="echo.run",
                 params={"image": "a" * 64, "text": "hi"}),
        PlanStep(key="s2", tool="echo.chain",
                 params={"image": "$s1.result", "text": "t2"},
                 depends_on=["s1"]),
    ])
    assert validate_plan(spec, reg) == []


def test_validate_unknown_tool_and_bad_params(reg):
    errors = validate_plan(_spec([
        PlanStep(key="s1", tool="no.such.tool", params={})]), reg)
    assert any("未知工具" in e for e in errors)
    # 参数类型错 (image 应为 str)
    errors = validate_plan(_spec([
        PlanStep(key="s1", tool="echo.run", params={"image": 123})]), reg)
    assert any("参数校验失败" in e for e in errors)
    # code 步缺源码
    errors = validate_plan(_spec([
        PlanStep(key="c", kind="code")]), reg)
    assert any("缺少源码" in e for e in errors)


def test_validate_dep_errors(reg):
    errors = validate_plan(_spec([
        PlanStep(key="s2", tool="echo.run", params={"image": "a" * 64},
                 depends_on=["missing"])]), reg)
    assert any("依赖不存在" in e for e in errors)
    # 循环依赖
    errors = validate_plan(_spec([
        PlanStep(key="a", tool="echo.run", params={"image": "a" * 64},
                 depends_on=["b"]),
        PlanStep(key="b", tool="echo.run", params={"image": "a" * 64},
                 depends_on=["a"])]), reg)
    assert any("循环依赖" in e for e in errors)


def test_validate_ref_requires_depends_on(reg):
    """H4 (2026-12-04): $ref 引用必须声明 depends_on, 否则拓扑序不
    保证被引用步骤先执行, 运行期才以 KeyError 爆炸."""
    # 引用未声明依赖 → 校验期给出可修复错误
    errors = validate_plan(_spec([
        PlanStep(key="s1", tool="echo.run", params={"image": "a" * 64}),
        PlanStep(key="s2", tool="echo.chain",
                 params={"image": "$s1.result", "text": "t"})]), reg)
    assert any("depends_on" in e and "s1" in e for e in errors)
    # 声明后通过
    errors = validate_plan(_spec([
        PlanStep(key="s1", tool="echo.run", params={"image": "a" * 64}),
        PlanStep(key="s2", tool="echo.chain",
                 params={"image": "$s1.result", "text": "t"},
                 depends_on=["s1"])]), reg)
    assert errors == []
    # 自引用
    errors = validate_plan(_spec([
        PlanStep(key="s1", tool="echo.run",
                 params={"image": "$s1.result"})]), reg)
    assert any("引用自身" in e for e in errors)


def test_resolve_params_malformed_ref():
    """M12: 畸形占位符 ($s1.outputs.foo) 抛 KeyError 而非裸 ValueError."""
    results = {"s1": {"result": "sha", "outputs": ["sha"]}}
    with pytest.raises(KeyError):
        resolve_params({"a": "$s1.outputs.foo"}, results)


def test_topo_order():
    steps = [
        PlanStep(key="c", tool="t", depends_on=["b"]),
        PlanStep(key="a", tool="t"),
        PlanStep(key="b", tool="t", depends_on=["a"]),
    ]
    order = [s.key for s in topo_order(steps)]
    assert order.index("a") < order.index("b") < order.index("c")
    with pytest.raises(ValueError):
        topo_order([PlanStep(key="x", tool="t", depends_on=["x"])])


def test_resolve_params():
    results = {
        "s1": {"result": "sha111", "outputs": ["sha111", "sha222"]},
    }
    out = resolve_params({"a": "$s1.result", "b": ["$s1.outputs.1"],
                          "c": "literal", "d": {"e": "$s1.outputs.0"}},
                         results)
    assert out == {"a": "sha111", "b": ["sha222"], "c": "literal",
                   "d": {"e": "sha111"}}
    with pytest.raises(KeyError):
        resolve_params({"a": "$nope.result"}, results)
    with pytest.raises(KeyError):
        resolve_params({"a": "$s1.outputs.9"}, results)


def test_sanitize_placeholders():
    assert sanitize_placeholders({"x": "$s1.result"}) == {"x": "0" * 64}
    assert sanitize_placeholders("plain") == "plain"


def test_plan_result_kinds():
    r = PlanResult(kind="need_clarification", question="哪种风格?",
                   options=["波点", "点彩"])
    assert r.options == ["波点", "点彩"]
    assert PlanResult(kind="direct_answer", text="你好").plan is None
