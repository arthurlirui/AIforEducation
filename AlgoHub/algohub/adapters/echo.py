"""echo — 测试/冒烟适配器: 回显、慢速(取消测试)、失败(replan 测试).

永远可用 (零重依赖), 是执行器与 API 全链路测试的基座.
"""

from __future__ import annotations

import time

from pydantic import BaseModel, Field

from algohub.core.registry import RunContext, algorithm


class EchoInput(BaseModel):
    image: str = Field(description="输入工件 id (任意类型, 将被原样回显)")
    text: str = ""


class EchoOutput(BaseModel):
    result: str


class ChainInput(BaseModel):
    """两输入相接 (多步管线测试): 输出 = image 字节 + text."""

    image: str
    image2: str = ""
    text: str = ""


class PingInput(BaseModel):
    """零参数工具: 规则路由直通 draft_plan 的测试路径."""

    text: str = "pong"


@algorithm(
    id="echo.run",
    name="回显测试工具",
    description="原样回显输入工件字节, 标题附 text 参数. 用于全链路冒烟.",
    deterministic=True,
    examples=("回显测试", "echo 测试"),
    typical_seconds=(0, 2),
)
def echo_run(params: EchoInput, ctx: RunContext) -> EchoOutput:
    ctx.progress(0.5, "读取输入")
    data = ctx.load_bytes(params.image)
    out = ctx.save_bytes(data, "application/octet-stream",
                         title=f"echo:{params.text}")
    return EchoOutput(result=out.id)


@algorithm(
    id="echo.chain",
    name="双图拼接工具",
    description="把 image 与 image2 两个工件字节拼接为一个新工件.",
    deterministic=True,
    examples=("拼接测试",),
    typical_seconds=(0, 2),
)
def echo_chain(params: ChainInput, ctx: RunContext) -> EchoOutput:
    data = ctx.load_bytes(params.image)
    if params.image2:
        data += ctx.load_bytes(params.image2)
    out = ctx.save_bytes(data, "application/octet-stream",
                         title=f"chain:{params.text}")
    return EchoOutput(result=out.id)


@algorithm(
    id="echo.slow",
    name="慢速工具",
    description="分 10 段 sleep, 每段检查取消并上报进度. 取消测试用.",
    deterministic=False,
    examples=("慢速测试",),
    typical_seconds=(0, 5),
)
def echo_slow(params: EchoInput, ctx: RunContext) -> EchoOutput:
    for i in range(10):
        ctx.check_cancelled()
        time.sleep(0.1)
        ctx.progress((i + 1) / 10, f"阶段 {i + 1}/10")
    out = ctx.save_bytes(b"slow-done", "text/plain", title="slow")
    return EchoOutput(result=out.id)


@algorithm(
    id="echo.ping",
    name="零参数工具",
    description="无需输入, 直接产出一个文本工件. 规则直通测试用.",
    deterministic=True,
    examples=("ping 测试",),
    typical_seconds=(0, 1),
)
def echo_ping(params: PingInput, ctx: RunContext) -> EchoOutput:
    out = ctx.save_bytes(params.text.encode("utf-8"), "text/plain",
                         title="ping")
    return EchoOutput(result=out.id)


@algorithm(
    id="echo.fail",
    name="失败工具",
    description="总是抛出 RuntimeError('boom'). replan 测试用.",
    deterministic=False,
    examples=("失败测试",),
    typical_seconds=(0, 1),
)
def echo_fail(params: EchoInput, ctx: RunContext) -> EchoOutput:
    raise RuntimeError("boom")
