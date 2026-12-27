"""render_mod_wave_demo.py — 新算法要素 (2026-12) 真实图片渲染验证.

用桌面编辑器文档管线 (luminance 伪深度后端, 无需 GPU/权重) 渲染
新增算法要素的组合示例, 保存到 outputs/mod_wave_demo/:

    01_mod_wave_depth.png       mod_wave 映射 × depth 特征 (余数波纹)
    02_depth_modulo_power.png   power 映射 × depth_modulo 特征 (等深相位带)
    03_axis_extrema_power.png   power 映射 × axis_extrema 特征 (方向包络)
    04_mod_wave_modulo.png      mod_wave × depth_modulo (双重余数复合)

用法 (在 DotArtKit/ 下):
    py -X utf8 scripts/render_mod_wave_demo.py [图片路径]
"""

import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PIL import Image  # noqa: E402

from dotartkit.gui.polka_document import PolkaDocument  # noqa: E402

IMG = sys.argv[1] if len(sys.argv) > 1 else "inputs/pumpkin.jpg"
OUT_DIR = os.path.join("outputs", "mod_wave_demo")
os.makedirs(OUT_DIR, exist_ok=True)

CASES = [
    ("01_mod_wave_depth.png", "mod_wave", "depth", 0.125),
    ("02_depth_modulo_power.png", "power", "depth_modulo", 0.125),
    ("03_axis_extrema_power.png", "power", "axis_extrema", 0.125),
    ("04_mod_wave_modulo.png", "mod_wave", "depth_modulo", 0.2),
]

doc = PolkaDocument()
doc.load_image(IMG)
doc.ensure_depth("luminance")
print(f"image: {IMG}  size={doc.size}")

for fname, activation, feature, mod_period in CASES:
    t0 = time.time()
    stats = doc.generate(n_points=12000, r_max=14.0, alpha=1.5,
                         activation=activation, feature=feature,
                         mod_period=mod_period,
                         prune="overlap", prune_gap=1.5,
                         edge_dots=True, bg_fill=True, seed=42)
    out = doc.render("black_red")
    path = os.path.join(OUT_DIR, fname)
    Image.fromarray(out).save(path)
    print(f"  {fname}: {activation}×{feature} (m={mod_period}) — "
          f"{stats['n_dots']} dots, r {stats['r_min']:.1f}-{stats['r_max']:.1f}px, "
          f"{time.time()-t0:.1f}s")
print(f"done -> {OUT_DIR}")

# --- 结构驱动流水线 (2026-12: 纹理走向定位 + 局部极值定大小) ---
# 05: 流线布点 (位置随纹理走向) + 大小随局部极大极小
# 06: 纯局部极值大小 (无流线, 对照)
STRUCT_CASES = [
    ("05_flow_extrema.png", "power", "local_extrema", True),
    ("06_extrema_only.png", "power", "local_extrema", False),
]
for fname, activation, feature, with_flow in STRUCT_CASES:
    t0 = time.time()
    stats = doc.generate(n_points=8000, r_max=14.0, alpha=1.5,
                         activation=activation, feature=feature,
                         extrema_window=15,
                         flow_dots=with_flow, flow_spacing=7.0,
                         flow_min_coherence=0.25,
                         prune="overlap", prune_gap=1.5,
                         edge_dots=True, bg_fill=True, seed=42)
    out = doc.render("black_red")
    path = os.path.join(OUT_DIR, fname)
    Image.fromarray(out).save(path)
    print(f"  {fname}: {activation}×{feature} flow={with_flow} — "
          f"{stats['n_dots']} dots (flow={stats['n_flow']}), "
          f"{time.time()-t0:.1f}s")
print(f"done -> {OUT_DIR}")
