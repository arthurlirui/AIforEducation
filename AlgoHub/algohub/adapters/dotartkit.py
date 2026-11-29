"""dotartkit — 波点艺术适配器 (兄弟项目 DotArtKit, 懒加载).

module_paths 配置 ../DotArtKit 后, `from dotartkit.api import generate`
在函数体内执行 —— 平台启动不依赖 DotArtKit 及其重依赖.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from algohub.core.registry import RunContext, algorithm


#: 纯 numpy/PIL 流派 (无 scipy/ultralytics/torch 依赖也可运行)
_PURE_MODES = ("seurat", "benday", "warp", "stipple", "vogel",
               "kusama_basic")


class DotArtInput(BaseModel):
    image: str = Field(description="输入图片工件 id")
    mode: str = Field(description="波点流派模式键")
    options: dict = Field(default_factory=dict,
                          description="透传给流派生成函数的额外参数")

    @field_validator("mode")
    @classmethod
    def _mode_pure(cls, v: str) -> str:
        if v not in _PURE_MODES:
            raise ValueError(
                f"未知或非纯 numpy 流派 {v!r}; 可选 {_PURE_MODES}; "
                "深度版请用 dotartkit.kusama_depth")
        return v


class DotArtOutput(BaseModel):
    result: str


@algorithm(
    id="dotartkit.generate",
    name="波点艺术生成",
    description="DotArtKit 统一入口: 输入图片 + 流派模式 → 波点艺术图像."
                "纯 numpy 流派 (seurat/benday/warp/stipple/vogel/kusama_basic).",
    device="cpu",
    deterministic=False,
    examples=("波点艺术", "点彩", "波点生成"),
    typical_seconds=(1, 60),
)
def dotart_generate(params: DotArtInput, ctx: RunContext) -> DotArtOutput:
    from dotartkit.api import generate            # 懒加载 (module_paths)
    img = ctx.load_image(params.image)
    ctx.progress(0.2, f"生成中: {params.mode}")
    out_img = generate(params.mode, img, **params.options)
    ctx.progress(0.9, "保存工件")
    art = ctx.save_image(out_img, title=f"dotart:{params.mode}")
    return DotArtOutput(result=art.id)


class KusamaDepthInput(BaseModel):
    image: str = Field(description="输入图片工件 id")
    palette: str = "red_black"
    options: dict = Field(default_factory=dict)


@algorithm(
    id="dotartkit.kusama_depth",
    name="草间弥生深度感知波点",
    description="YOLO26 深度+语义三层波点; 需要 ultralytics + YOLO26 权重, "
                "缺依赖时该工具的调用会以清晰错误失败 (不影响其他工具).",
    device="gpu",
    deterministic=False,
    examples=("草间弥生", "深度感知波点"),
    typical_seconds=(3, 120),
)
def dotart_kusama_depth(params: KusamaDepthInput,
                        ctx: RunContext) -> DotArtOutput:
    from dotartkit.api import generate
    img = ctx.load_image(params.image)
    out_img = generate("kusama_depth", img, palette=params.palette,
                       **params.options)
    art = ctx.save_image(out_img, title="dotart:kusama_depth")
    return DotArtOutput(result=art.id)
