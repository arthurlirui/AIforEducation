"""fcp — 中国传统纹样适配器 (兄弟项目 AIforChinesePatterns, 懒加载).

module_paths 配置 ../AIforChinesePatterns/src 后可 import fcp;
PatternSpec JSON 是纹样的完整结构化描述 (LLM 生成目标).
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from algohub.core.registry import RunContext, algorithm


class RenderSpecInput(BaseModel):
    spec_json: str = Field(description="PatternSpec JSON 文本")
    size: int = Field(default=512, ge=64, le=2048,
                      description="输出画布边长 px")
    background: str = Field(default="", description="背景色, 空用 spec 默认")


class RenderSpecOutput(BaseModel):
    result: str


@algorithm(
    id="fcp.render_spec",
    name="纹样规格渲染",
    description="PatternSpec JSON → 传统纹样 PNG (fcp 傅里叶曲线内核渲染).",
    device="cpu",
    deterministic=True,
    examples=("渲染纹样", "纹样渲染"),
    typical_seconds=(1, 10),
)
def fcp_render_spec(params: RenderSpecInput,
                    ctx: RunContext) -> RenderSpecOutput:
    from fcp.pattern import Pattern, PatternSpec        # 懒加载
    from fcp.render import render_pattern
    ctx.progress(0.3, "解析 PatternSpec")
    spec = PatternSpec.from_json(params.spec_json)
    pattern = Pattern.from_spec(spec)
    ctx.progress(0.7, "渲染曲线")
    img = render_pattern(pattern, size=params.size,
                         background=params.background or None)
    art = ctx.save_image(img, title=f"fcp:{spec.name}")
    return RenderSpecOutput(result=art.id)
