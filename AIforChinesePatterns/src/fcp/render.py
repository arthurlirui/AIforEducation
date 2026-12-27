"""render: 用 PIL 把 Pattern 渲染成 PNG（抗锯齿 + 传统配色）。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

from .pattern import Pattern

__all__ = ["render_pattern", "compute_pattern_transform",
           "ViewTransform", "fit_transform"]


@dataclass(frozen=True)
class ViewTransform:
    """文档坐标 ↔ 渲染图像坐标 的仿射变换（等比缩放 + 居中 + y 翻转）。

    render_pattern / render_fill 渲染时实际使用的变换参数。
    点击命中测试用 image_to_doc 把画布点击逆推回文档坐标,
    与渲染坐标系严格一致（design-gui.md §2.3 的"画布→文档坐标
    逆推"意图由这对正逆变换落地）。

    渲染发生在 size*supersample 大画布再缩回 size, 故最终图像的
    等效变换是: px = (x-cx)*scale + size/2, py = size/2 - (y-cy)*scale。
    """

    size: int       # 渲染图像边长（正方形）
    scale: float    # 文档单位 → 最终图像像素
    cx: float       # 内容包围盒中心（文档坐标）
    cy: float

    def doc_to_image(self, x: float, y: float) -> Tuple[float, float]:
        px = (x - self.cx) * self.scale + self.size / 2.0
        py = self.size / 2.0 - (y - self.cy) * self.scale
        return px, py

    def image_to_doc(self, px: float, py: float) -> Tuple[float, float]:
        x = (px - self.size / 2.0) / self.scale + self.cx
        y = (self.size / 2.0 - py) / self.scale + self.cy
        return x, y


def fit_transform(points: np.ndarray, size: int, pad: float) -> ViewTransform:
    """按内容包围盒计算"自适应缩放 + 居中"变换（渲染与命中测试共用）。

    span 取包围盒宽高的较大者, 内容缩放到 size*(1-2*pad) 的可用区
    并在画布中居中——非正方形内容在短轴方向自然居中留白。
    """
    xs, ys = points[:, 0], points[:, 1]
    x0, x1 = xs.min(), xs.max()
    y0, y1 = ys.min(), ys.max()
    span = max(x1 - x0, y1 - y0, 1e-6)
    usable = size * (1.0 - 2.0 * pad)
    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    return ViewTransform(size=size, scale=usable / span, cx=cx, cy=cy)


def compute_pattern_transform(
    pattern: Pattern,
    size: int = 512,
    pad: float = 0.1,
) -> ViewTransform:
    """计算 render_pattern 将使用的文档→图像变换（点击逆推用）。

    与 render_pattern 用同一套曲线采样（to_contour(128)）求包围盒,
    保证变换参数与实际渲染严格一致。
    """
    instances = pattern.instances()
    if not instances:
        raise ValueError("纹样没有任何曲线实例")
    all_pts = np.vstack([c.to_contour(128) for c, _ in instances])
    return fit_transform(all_pts, size, pad)


def render_pattern(
    pattern: Pattern,
    size: int = 512,
    supersample: int = 4,
    pad: float = 0.1,
    background: Optional[str] = None,
) -> Image.Image:
    """渲染纹样为 PNG。

    Args:
        pattern: 纹样对象。
        size: 输出图像边长（正方形画布）。
        supersample: 超采样倍数（抗锯齿），最终缩回 size。
        pad: 画布四周留白比例。
        background: 背景色，None 时用 pattern.background。

    Returns:
        PIL.Image (RGB)。
    """
    instances = pattern.instances()
    if not instances:
        raise ValueError("纹样没有任何曲线实例")

    all_pts = np.vstack([c.to_contour(128) for c, _ in instances])
    # 让内容居中并按 span+2*pad 比例缩放到画布。
    # 注意: 绘制发生在 size*supersample 的大画布上，缩放系数必须
    # 乘上 supersample，否则内容只占画布的 1/supersample。
    tr = fit_transform(all_pts, size, pad)
    s = tr.scale * supersample

    big = size * supersample
    img = Image.new("RGB", (big, big), background or pattern.background)
    draw = ImageDraw.Draw(img)

    def to_px(p: np.ndarray):
        # 画布坐标: 像素中心约定，y 向下
        px = (p[:, 0] - tr.cx) * s + big / 2.0
        py = big / 2.0 - (p[:, 1] - tr.cy) * s
        return px, py

    for curve, pl in instances:
        pts = curve.to_contour(192)
        px, py = to_px(pts)
        poly = list(zip(px.tolist(), py.tolist()))
        if pl.filled:
            draw.polygon(poly, fill=pl.color)
        else:
            draw.line(poly + [poly[0]], fill=pl.color, width=2 * supersample)

    return img.resize((size, size), Image.LANCZOS)
