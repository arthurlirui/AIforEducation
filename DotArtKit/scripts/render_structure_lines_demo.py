"""render_structure_lines_demo.py — 结构曲线检测几何图形可视化 (2026-12 二期).

对三个合成几何形状运行脊线/谷线/坡折线检测并可视化, 同时渲染
结构线布点的波点图, 保存到 outputs/structure_lines_demo/:

    01_ribs_masks.png      三棱表面 (南瓜棱): 深度图 + 脊线(红)掩码叠加
    01_ribs_polka.png      同表面: structure_lines="ridges" 波点渲染
    02_groove_masks.png    棱+槽组合: 脊线(红) + 谷线(蓝) 叠加
    03_step_masks.png      深度台阶 (遮挡轮廓): 坡折线(绿) 叠加
    03_step_polka.png      同台阶: structure_lines="slope_break" 波点

用法 (在 DotArtKit/ 下):
    py -X utf8 scripts/render_structure_lines_demo.py
"""

import os
import sys

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotartkit.ops.structure import (  # noqa: E402
    ridge_valley_lines, depth_slope_break_lines,
)
from dotartkit.gui.polka_document import PolkaDocument  # noqa: E402

OUT = os.path.join("outputs", "structure_lines_demo")
os.makedirs(OUT, exist_ok=True)

H, W = 240, 320


def _surface(h):
    """高度场 h → PolkaDocument (伪图像 + 直接注入 d̂ 与均匀密度)."""
    d = PolkaDocument()
    d.load_image(np.full((H, W, 3), 128, np.uint8))
    d.ensure_depth("luminance")
    d.d_norm = np.clip(1.0 - h, 0.0, 1.0).astype(np.float32)
    d.density = np.ones((H, W), np.float32) * 0.5
    return d


def _overlay(d_norm, ridge=None, valley=None, slope=None):
    """深度伪彩 + 曲线掩码叠加 (脊=红, 谷=蓝, 坡折=绿)."""
    vis = cv2.applyColorMap((d_norm * 255).astype(np.uint8),
                            cv2.COLORMAP_INFERNO)
    vis = cv2.cvtColor(vis, cv2.COLOR_BGR2RGB)
    if ridge is not None:
        vis[ridge > 0] = (255, 40, 40)
    if valley is not None:
        vis[valley > 0] = (60, 90, 255)
    if slope is not None:
        vis[slope > 0] = (60, 230, 60)
    return vis


def _report(name, d_norm, ridge, valley, slope):
    r = int((ridge > 0).sum()) if ridge is not None else 0
    v = int((valley > 0).sum()) if valley is not None else 0
    s = int((slope > 0).sum()) if slope is not None else 0
    print(f"  {name}: ridge={r}px valley={v}px slope_break={s}px")


# --- 形状 1: 三棱表面 (南瓜棱) ---
yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
h1 = np.zeros((H, W))
for cx in (60, 160, 260):
    h1 += 0.8 * np.exp(-((xx - cx) ** 2) / (2 * 14.0 ** 2))
d1 = _surface(h1)
ridge, valley = ridge_valley_lines(d1.d_norm)
slope = depth_slope_break_lines(d1.d_norm)
_report("三棱表面", d1.d_norm, ridge, valley, slope)
Image.fromarray(_overlay(d1.d_norm, ridge=ridge)).save(
    os.path.join(OUT, "01_ribs_masks.png"))
stats = d1.generate(n_points=3000, r_max=8.0, alpha=1.5, sigma=0.1,
                    feature="depth", structure_lines="ridges",
                    line_spacing=10.0, prune="overlap",
                    edge_dots=False, bg_fill=False, seed=42)
Image.fromarray(d1.render("black_red")).save(
    os.path.join(OUT, "01_ribs_polka.png"))
print(f"    polka: {stats['n_dots']} dots (line={stats['n_line']})")

# --- 形状 2: 棱 + 槽组合 ---
h2 = (0.5 + 0.35 * np.exp(-((xx - 80) ** 2) / (2 * 14.0 ** 2))
      - 0.35 * np.exp(-((xx - 240) ** 2) / (2 * 14.0 ** 2)))
d2 = _surface(h2)
ridge2, valley2 = ridge_valley_lines(d2.d_norm)
_report("棱+槽", d2.d_norm, ridge2, valley2, None)
Image.fromarray(_overlay(d2.d_norm, ridge=ridge2, valley=valley2)).save(
    os.path.join(OUT, "02_groove_masks.png"))

# --- 形状 3: 深度台阶 (遮挡轮廓) ---
h3 = np.where(xx < W // 2, 0.7, 0.3)   # d̂ 左近右远 → h 左低右高
d3 = _surface(h3)
slope3 = depth_slope_break_lines(d3.d_norm, smooth_sigma=2.0)
_report("深度台阶", d3.d_norm, None, None, slope3)
Image.fromarray(_overlay(d3.d_norm, slope=slope3)).save(
    os.path.join(OUT, "03_step_masks.png"))
stats = d3.generate(n_points=2000, r_max=8.0, alpha=1.5, sigma=0.1,
                    feature="depth", structure_lines="slope_break",
                    line_spacing=10.0, prune="overlap",
                    edge_dots=False, bg_fill=False, seed=42)
Image.fromarray(d3.render("yellow_black")).save(
    os.path.join(OUT, "03_step_polka.png"))
print(f"    polka: {stats['n_dots']} dots (line={stats['n_line']})")

print(f"done -> {OUT}")
