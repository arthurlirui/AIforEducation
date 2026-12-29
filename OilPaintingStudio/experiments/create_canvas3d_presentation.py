"""Create editable Canvas3D diagrams from the verified real-painting experiment."""
from __future__ import annotations

import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt


FONT = "Microsoft YaHei"
BG = RGBColor(0xF6, 0xF9, 0xFB)
PRIMARY = RGBColor(0x1E, 0x56, 0x66)
ACCENT = RGBColor(0xC5, 0x57, 0x46)
TEXT = RGBColor(0x16, 0x2B, 0x3D)
MUTED = RGBColor(0x5D, 0x73, 0x83)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xC7, 0xDC, 0xE3)
SOFT = RGBColor(0xDF, 0xEC, 0xF1)
PALE = RGBColor(0xED, 0xF3, 0xF6)
W, H, M = 13.333, 7.5, 0.5


def inch(value):
    return Inches(float(value))


def text(slide, content, x, y, w, h, size=16, color=TEXT, bold=False, align=PP_ALIGN.LEFT):
    shape = slide.shapes.add_textbox(inch(x), inch(y), inch(w), inch(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, line in enumerate(str(content).split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.alignment = align
        paragraph.space_after = Pt(0)
        paragraph.line_spacing = 1.05
        run = paragraph.add_run()
        run.text = line
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return shape


def box(slide, x, y, w, h, fill=WHITE, border=LINE, rounded=False):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, inch(x), inch(y), inch(w), inch(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = border
    shape.line.width = Pt(0.8)
    shape.shadow.inherit = False
    return shape


def arrow(slide, x1, y1, x2, y2, color=PRIMARY, width=1.5, dash=False):
    shape = rule(slide, x1, y1, x2, y2, color, width)
    end = OxmlElement("a:tailEnd")
    end.set("type", "triangle")
    shape.line._get_or_add_ln().append(end)
    if dash:
        shape.line.dash_style = MSO_LINE.DASH
    return shape


def rule(slide, x1, y1, x2, y2, color=LINE, width=0.8):
    shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, inch(x1), inch(y1), inch(x2), inch(y2))
    shape.line.color.rgb = color
    shape.line.width = Pt(width)
    return shape


def top(slide, title, subtitle, number, statement=False):
    text(slide, title, M, 0.30, 10.65, 0.59, 34, PRIMARY, True)
    text(slide, subtitle, M, 1.00, 12.15, 0.36, 15, TEXT)
    text(slide, f"{number:02d} / Canvas3D", 11.20, 0.42, 1.62, 0.25, 12, PRIMARY, True, PP_ALIGN.RIGHT)
    if statement:
        text(slide, "GEOMETRY × ARTISTRY / 同一表面索引", M, 1.39, 8.5, 0.31, 16, ACCENT, True)


def footer(slide, left="Source: output/real_painting_trajectory/report.json", right="本地单例验证；非完整神经生成基准"):
    text(slide, left, M, 7.08, 7.4, 0.22, 12, MUTED)
    text(slide, right, 8.25, 7.08, 4.58, 0.22, 12, MUTED, align=PP_ALIGN.RIGHT)


def picture(slide, path, x, y, w, h, border=LINE):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    box(slide, x, y, w, h, WHITE, border)
    with Image.open(path) as source:
        iw, ih = source.size
        ratio = min((w - 0.04) / iw, (h - 0.04) / ih)
        width, height = iw * ratio, ih * ratio
        image = source.convert("RGB").resize((round(iw * ratio * 160), round(ih * ratio * 160)), Image.Resampling.LANCZOS)
    stream = BytesIO()
    image.save(stream, format="PNG")
    stream.seek(0)
    slide.shapes.add_picture(stream, inch(x + (w - width) / 2), inch(y + (h - height) / 2), inch(width), inch(height))


def card(slide, x, y, w, h, title, body, accent=False, title_size=17, body_size=14, fill=WHITE):
    box(slide, x, y, w, h, fill)
    text(slide, title, x + 0.16, y + 0.10, w - 0.32, 0.3, title_size, PRIMARY if not accent else ACCENT, True)
    text(slide, body, x + 0.16, y + 0.50, w - 0.32, h - 0.59, body_size, TEXT)


def new_slide(prs, title, subtitle, number, statement=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = BG
    top(slide, title, subtitle, number, statement)
    return slide


def triangle(slide, points, fill=PRIMARY, border=PRIMARY):
    points = [(inch(x), inch(y)) for x, y in points]
    builder = slide.shapes.build_freeform(*points[0])
    builder.add_line_segments(points[1:], close=True)
    shape = builder.convert_to_shape()
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = border
    shape.line.width = Pt(1.5)
    return shape


def metrics(report):
    assert report["experiment"] == "real_starry_night_surface_art_multiview"
    assert report["provenance"]["is_real_historical_painting"]
    assert report["provenance"]["camera_frames"] == [1, 48, 96]
    rows = report["rows"]
    assert len(rows) == 9 and report["generation_backend"] == "deterministic_reference_control"
    with Path(report["provenance"]["source_image"]).open("rb") as source:
        assert hashlib.file_digest(source, "sha256").hexdigest() == report["provenance"]["source_image_sha256"]
    groups = {}
    for row in rows:
        groups.setdefault(row["variant"], []).append(row)
    uv = {row["frame"]: row for row in groups["source_uv"]}
    base = float(np.mean([row["base_detail_error"] for row in groups["without_source_uv"]]))
    final = float(np.mean([row["refined_detail_error"] for row in groups["source_uv"]]))
    return {
        "base": base,
        "final": final,
        "gain": (1 - final / base) * 100,
        "visible": [(frame, uv[frame]["source_visible_fraction_of_surface"]) for frame in [1, 48, 96]],
        "unsafe": sum(row["naive_unsafe_pixels"] for row in groups["naive_blind_uv"]),
        "source_l1_base": groups["without_source_uv"][0]["source_view_l1"],
        "source_l1_final": groups["source_uv"][0]["source_view_l1"],
        "stroke_initial": report["stroke_optimization"]["initial_loss"],
        "stroke_final": report["stroke_optimization"]["final_loss"],
    }


def build_overview(prs, study, report):
    slide = new_slide(prs, "Canvas3D：几何与艺术的双表示", "从真实油画到可编辑场景，再到不越过证据边界的表面精修", 1, True)
    text(slide, "输入与可编辑场景", M, 1.82, 4.5, 0.35, 18, PRIMARY, True)
    picture(slide, report["provenance"]["source_image"], M, 2.24, 2.50, 2.12)
    text(slide, "真实油画 P · 1920 × 1520", 0.62, 4.45, 2.43, 0.45, 13, TEXT)
    arrow(slide, 3.10, 3.2, 3.24, 3.2)
    card(slide, 3.32, 2.24, 1.75, 2.12, "几何场景", "328 网格\n65,504 三角面\n原始镜头轨迹", False, 16, 14, PALE)
    text(slide, "作者场景重建\n不是自动前馈重建", 3.32, 4.45, 1.75, 0.50, 12, MUTED)
    card(slide, M, 5.06, 4.56, 0.78, "几何场  Sᵍ", "对象 · 布局 · 遮挡 · 接触 · 相机轨迹", False, 16, 13)
    card(slide, M, 5.96, 4.56, 0.78, "艺术场  Sᵃ", "Source-UV · 置信度 · 笔触 · 色彩 · 残差", False, 16, 13)

    text(slide, "条件底色 + 表面精修", 5.50, 1.82, 3.8, 0.35, 18, PRIMARY, True)
    steps = [
        ("01  提取艺术场", "颜色 / 方向 / 尺度 / 边缘 / apparent relief"),
        ("02  生成原生 G-buffer", "linear depth · normal · ID · UV · confidence"),
        ("03  划分源可见区域", "Source-visible / disoccluded / never-observed"),
        ("04  在允许区域复制残差", "Yₜ = clip(Bₜ + αₜ Wₜ R(P)(Uₜ))"),
    ]
    for index, (head, body) in enumerate(steps):
        y = 2.24 + index * 1.13
        box(slide, 5.50, y, 3.73, 0.95, SOFT)
        text(slide, head, 5.70, y + 0.10, 3.33, 0.29, 16, PRIMARY, True)
        text(slide, body, 5.70, y + 0.48, 3.33, 0.39, 13, TEXT)
        if index < len(steps) - 1:
            arrow(slide, 7.365, y + 0.95, 7.365, y + 1.08)
    arrow(slide, 9.40, 3.19, 9.70, 3.19)
    text(slide, "同一 Source-UV 索引贯穿", 5.50, 6.83, 7.32, 0.23, 12, ACCENT, True)

    text(slide, "参考底色 Bₜ", 9.77, 1.82, 3.06, 0.35, 18, PRIMARY, True)
    picture(slide, study / "clay.png", 9.77, 2.24, 3.06, 1.65)
    text(slide, "CPU 参考 clay / 原始 frame 1", 9.77, 3.93, 3.06, 0.28, 12, MUTED)
    rule(slide, 9.77, 4.35, 12.83, 4.35)
    text(slide, "Source-UV 精修 Yₜ", 9.77, 4.58, 3.06, 0.35, 18, PRIMARY, True)
    picture(slide, study / "frames" / "source_uv" / "refined_001.png", 9.77, 5.00, 3.06, 1.30)
    text(slide, "只复制源可见细节；未知面不盲贴", 9.77, 6.36, 3.06, 0.43, 12, MUTED)
    footer(slide, "真实油画 + 作者 Blender + 真实缓冲；Bₜ = 确定性参考控制器", "外部生成可以接入；Wan/LTX 未验证为已完成")


def build_uv(prs, study, region_preview):
    slide = new_slide(prs, "Source-UV：像素投影不等于证据可见", "同一顶点可保留投影坐标，但只有源 ID、源深度与身份一致才允许复制纹理", 2)
    text(slide, "1  表面点投影回原画", M, 1.65, 6.14, 0.35, 19, PRIMARY, True)
    box(slide, M, 2.08, 6.10, 2.25, PALE)
    picture(slide, study / "buffers" / "frame_001" / "normal.png", 0.74, 2.31, 2.42, 1.89)
    triangle(slide, [(4.66, 3.88), (4.14, 2.59), (5.65, 2.64)], WHITE, PRIMARY)
    for x, y, name in [(4.07, 2.44, "v₁"), (4.34, 3.80, "v₂"), (5.70, 2.47, "v₃")]:
        text(slide, name, x, y, 0.40, 0.25, 14, PRIMARY, True)
    text(slide, "uᵢ(v) = π(K₀ T₀ v)", 3.67, 4.44, 2.72, 0.33, 18, PRIMARY, True)
    text(slide, "可保留的区域坐标 ≠ 可复制的源纹理", 0.70, 4.83, 5.69, 0.28, 13, TEXT)
    box(slide, M, 5.27, 6.10, 1.50, SOFT)
    text(slide, "2  源 ID + 源深度联合校验", 0.73, 5.47, 5.59, 0.30, 18, PRIMARY, True)
    text(slide, "qᵢ(v) = 1  ⇔  I₀(u′) = i  且  |z₀(u′) − zᵢ(v)| ≤ δ_z", 0.73, 5.89, 5.59, 0.33, 16, TEXT)
    text(slide, "藏在背面的顶点可以保持坐标，却仍标记 q=0", 0.73, 6.34, 5.59, 0.28, 13, PRIMARY, True)

    text(slide, "真实三分区 · frame 1", 7.00, 1.65, 5.82, 0.35, 19, PRIMARY, True)
    picture(slide, region_preview, 7.00, 2.08, 2.64, 2.09)
    regions = [
        ("来源可见", "允许回写原画笔触", RGBColor(45, 128, 114)),
        ("遮挡暴露", "独立补全，不借邻近纹理", RGBColor(218, 163, 77)),
        ("从未观察", "默认不复制各自纹理", RGBColor(104, 114, 123)),
    ]
    for index, (head, body, color) in enumerate(regions):
        y = 2.08 + index * 0.70
        box(slide, 9.96, y + 0.04, 0.15, 0.15, color, color)
        text(slide, head, 10.25, y - 0.02, 2.54, 0.31, 16, color, True)
        text(slide, body, 10.25, y + 0.30, 2.54, 0.28, 12, TEXT)
    card(slide, 7.00, 4.67, 5.82, 1.14, "默认行为：隔离没有证据的残差复制", "未观察区不是可复用纹理；未知内容必须诉诸独立补全或人工编辑", False, 16, 13, PALE)
    text(slide, "按原始 region 标签重着色：来源于真实表面 object ID > 0；深灰背景不参与统计", 7.00, 6.11, 5.82, 0.47, 12, MUTED)
    footer(slide, "code: bind_source_coordinates / mark_source_regions", "核心不是图集投影，而是可观察性约束")


def build_art(prs, study, m):
    slide = new_slide(prs, "艺术细节必须附着在表面上", "固定几何，只在证据允许的本地表面邻域调整艺术参数；不是把 RGB 样本随机连线", 3)
    text(slide, "从原画提取可区分字段", M, 1.63, 3.55, 0.35, 19, PRIMARY, True)
    fields = [
        ("低频色彩", "本地 palette / Lab 外观"),
        ("方向与尺度", "structure tensor / θ + π/2"),
        ("边缘与各项异性", "局部邻域，无跨帧随机配对"),
        ("表观 relief", "高频亮度线索，不是物理厚度"),
        ("残差 R(P)", "P − Gσ(P)，按可信 UV 回写"),
    ]
    for index, (head, body) in enumerate(fields):
        y = 2.08 + index * 0.88
        text(slide, head, 0.70, y, 3.14, 0.31, 17, ACCENT if index == 4 else PRIMARY, True)
        text(slide, body, 0.70, y + 0.34, 3.22, 0.40, 13, TEXT)
        if index < len(fields) - 1:
            rule(slide, 0.70, y + 0.80, 3.89, y + 0.80)
    picture(slide, study / "brush_orientation.png", 0.70, 6.38, 3.25, 0.46)

    text(slide, "固定 xᵢ：笔触一致而几何不变", 4.55, 1.63, 8.26, 0.35, 19, PRIMARY, True)
    box(slide, 4.55, 2.08, 8.27, 2.02, SOFT)
    text(slide, "空间 kNN", 4.82, 2.32, 1.60, 0.37, 19, PRIMARY, True)
    text(slide, "同笔触平滑", 4.82, 2.78, 1.60, 0.30, 14, TEXT)
    text(slide, "异笔触边界 hinge", 4.82, 3.24, 1.84, 0.53, 14, PRIMARY, True)
    arrow(slide, 6.71, 3.20, 7.69, 3.20, MUTED)
    text(slide, "L_PV", 7.78, 2.32, 1.18, 0.37, 19, PRIMARY, True)
    text(slide, "锚定原画视角", 7.78, 2.78, 1.96, 0.30, 14, TEXT)
    text(slide, "只在可见性强约束下比对", 7.78, 3.24, 1.91, 0.53, 13, PRIMARY, True)
    arrow(slide, 9.94, 3.20, 10.43, 3.20, MUTED)
    text(slide, "源可见回写", 10.54, 2.32, 2.02, 0.37, 19, PRIMARY, True)
    text(slide, "保留位置与身份\n只优化局部 RGB 外观", 10.54, 2.78, 2.02, 0.70, 14, TEXT)
    text(slide, "真实油画表面 64 个有效样本", 4.55, 4.55, 8.27, 0.35, 19, PRIMARY, True)
    text(slide, "初始 loss", 4.67, 5.21, 1.21, 0.29, 14, MUTED)
    text(slide, f"{m['stroke_initial']:.6f}", 4.67, 5.63, 2.13, 0.56, 32, TEXT, True)
    arrow(slide, 6.96, 5.82, 7.92, 5.82)
    text(slide, "固定几何优化 · 60 次", 6.82, 5.09, 1.28, 0.49, 13, PRIMARY, True, PP_ALIGN.CENTER)
    text(slide, "最终 loss", 8.48, 5.21, 1.21, 0.29, 14, MUTED)
    text(slide, f"{m['stroke_final']:.6f}", 8.48, 5.63, 2.13, 0.56, 32, PRIMARY, True)
    text(slide, "下降 ≠ 更好的生成画质\n仅验证局部一致性的代价函数", 10.82, 5.46, 1.95, 0.70, 13, ACCENT, True)
    box(slide, 4.55, 6.48, 8.27, 0.39, PALE)
    text(slide, "初始颜色 → 位置 xᵢ → 标签；绑定同一 observable surface 样本", 4.74, 6.56, 7.88, 0.25, 13, TEXT)
    footer(slide, "code: ArtField / refinement.py / fixed-geometry stroke optimization", "不宣称表观 relief 已恢复真实颜料厚度")


def build_evidence(prs, study, m, report):
    slide = new_slide(prs, "真实油画：有效性与不可信区域同时呈现", "数据来自同一真实油画的 3 个作者相机位置；没有外推为大样本或神经生成基准", 4)
    text(slide, "细节残差 · 三镜头均值", M, 1.61, 5.40, 0.36, 19, PRIMARY, True)
    text(slide, "无 Source-UV", 0.69, 2.18, 2.55, 0.30, 14, MUTED, True)
    text(slide, f"{m['base']:.6f}", 0.55, 2.59, 2.85, 0.72, 40, TEXT, True)
    arrow(slide, 3.55, 2.98, 4.30, 2.98)
    text(slide, "Source-UV 精修", 4.63, 2.18, 2.55, 0.30, 14, PRIMARY, True)
    text(slide, f"{m['final']:.6f}", 4.55, 2.59, 2.85, 0.72, 40, PRIMARY, True)
    text(slide, f"{'↓' if m['gain'] > 0 else '↑'} {m['gain']:.1f}%", 3.47, 2.52, 1.15, 0.37, 17, ACCENT, True, PP_ALIGN.CENTER)
    rule(slide, M, 3.54, 7.97, 3.54)
    text(slide, f"原画视角 PV-L1（frame 1）：{m['source_l1_base']:.6f} → {m['source_l1_final']:.6f}", M, 3.76, 7.45, 0.37, 14, TEXT)
    text(slide, "只是针对这一真实输入的可行性验证", M, 4.23, 7.45, 0.33, 13, MUTED)

    text(slide, "可信源覆盖面随视角增大而下降", 8.18, 1.61, 4.65, 0.36, 18, PRIMARY, True)
    baseline = 4.25
    for index, (frame, value) in enumerate(m["visible"]):
        y = 2.08 + index * 0.77
        text(slide, f"frame {frame}", 8.18, y, 1.15, 0.29, 13, TEXT)
        box(slide, 9.42, y + 0.05, 2.54, 0.22, SOFT, SOFT)
        box(slide, 9.42, y + 0.05, 2.54 * value / 0.2, 0.22, PRIMARY, PRIMARY)
        text(slide, f"{value * 100:.1f}%", 12.00, y - 0.02, 0.81, 0.29, 14, PRIMARY, True, PP_ALIGN.RIGHT)
    rule(slide, 9.42, baseline, 11.96, baseline)
    text(slide, "0%", 9.42, 4.34, 0.50, 0.26, 12, MUTED)
    text(slide, "20%", 11.47, 4.34, 0.50, 0.26, 12, MUTED, align=PP_ALIGN.RIGHT)
    text(slide, "未知区域在结果里如实保留，不用较低平均误差掩盖", 8.18, 4.79, 4.65, 0.57, 13, PRIMARY, True)

    images = [("原画", report["provenance"]["source_image"]), ("参考底色 Bₜ", study / "clay.png"), ("Source-UV · 1", study / "frames" / "source_uv" / "refined_001.png"), ("Source-UV · 96", study / "frames" / "source_uv" / "refined_096.png")]
    for index, (label, path) in enumerate(images):
        x = M + index * 1.58
        picture(slide, path, x, 4.86, 1.44, 1.14)
        text(slide, label, x, 6.05, 1.44, 0.28, 12, TEXT, align=PP_ALIGN.CENTER)
    text(slide, "实际相机帧 / 原生缓冲接口", 0.57, 6.46, 6.12, 0.32, 12, MUTED)
    card(slide, 7.03, 5.49, 5.79, 1.33, "294,099 个错误复制像素 · 盲目 UV 负控", "盲目投影会纳入没有源证据的表面；平均残差更低也不能证明其几何安全性。当前基图来自确定性参考控制器，数字复制授权 pending。", True, 18, 14, PALE)
    footer(slide, "input: The Starry Night · verified SHA-256 · 3 authored camera poses", "328 meshes · 65,504 triangles；不是自动重建成果")


def export_region_preview(study, destination, report):
    with np.load(study / "buffers" / "frame_001" / "buffers.npz") as buffers:
        labels = buffers["region"]
        surface = buffers["object_id"] > 0
        assert set(np.unique(labels)).issubset({0, 1, 2})
        observed = {int(value): int(((labels == value) & surface).sum()) for value in (0, 1, 2)}
        palette = np.array([[230, 235, 238], [45, 128, 114], [218, 163, 77]], dtype=np.uint8)
        rgb = palette[labels]
        rgb[~surface] = [54, 62, 68]
        Image.fromarray(rgb).save(destination)
    row = next(item for item in report["rows"] if item["variant"] == "source_uv" and item["frame"] == 1)
    assert observed[1] == row["source_visible_pixels"]
    assert observed[2] == row["disoccluded_surface_pixels"]
    assert observed[0] == row["unobserved_surface_pixels"]
    return destination


def validate_deck(path, report):
    deck = Presentation(path)
    assert len(deck.slides) == 4
    assert deck.slide_width == inch(W) and deck.slide_height == inch(H)
    assert all(frame.paragraphs[0].runs[0].font.name == FONT for slide in deck.slides for shape in slide.shapes if shape.has_text_frame and shape.text_frame.text for frame in [shape.text_frame])
    references = 0
    for number, slide in enumerate(deck.slides, start=1):
        for shape in slide.shapes:
            assert shape.left >= 0 and shape.top >= 0
            assert shape.left + shape.width <= deck.slide_width, (number, shape.shape_id, "width")
            assert shape.top + shape.height <= deck.slide_height, (number, shape.shape_id, "height")
            if shape.has_text_frame and shape.text_frame.text:
                assert "_x000D_" not in shape.text and "\\r" not in shape.text
                assert not any(token in shape.text for token in ["lorem", "TODO", "[insert"])
                assert shape.text_frame.text, (number, shape.shape_id, "empty text")
        for rel in slide.part.rels.values():
            if not rel.is_external and "slideLayout" not in rel.reltype and not rel.reltype.endswith("/notesSlide"):
                assert rel.target_part.blob, (number, rel.reltype, "dangling media part")
            if rel.reltype.endswith("/image"):
                references += 1
        xml = slide._element.xml
        assert xml.count("tailEnd") == xml.count('type="triangle"')
        assert "_x000D_" not in xml
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        slides = [name for name in archive.namelist() if name.startswith("ppt/slides/slide") and name.endswith(".xml")]
        assert len(slides) == 4, slides
        assert "ppt/media/image1.png" in archive.namelist()
    assert len(deck.slides) == 4 and references >= 10
    assert len(report["geometry_sha256"]) == 64
    return {"slides": len(deck.slides), "images": references, "shapes": sum(len(slide.shapes) for slide in deck.slides), "bounds_checks": "passed", "package_media": "valid"}


def build(root: Path, destination: Path | None = None) -> Path:
    study = root / "output" / "real_painting_trajectory"
    report = json.loads((study / "report.json").read_text(encoding="utf-8"))
    m = metrics(report)
    prs = Presentation()
    prs.slide_width = inch(W)
    prs.slide_height = inch(H)
    prs.core_properties.title = "Canvas3D · 几何—艺术双表示与 Source-UV"
    prs.core_properties.subject = "面向 ICME2027 的技术框架与真实油画多视角验证"
    prs.core_properties.author = "AI for Art and Education"
    prs.core_properties.comments = "Editable vector figures with verified local experiment inputs; deterministic controller, not neural-video validation."
    destination = root / "paper" / "ICME2027" / "figures" / "generated" / "Canvas3D_Technical_Framework.pptx" if destination is None else Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    region_preview = export_region_preview(study, destination.parent / "Canvas3D_Source_Regions.png", report)
    build_overview(prs, study, report)
    build_uv(prs, study, region_preview)
    build_art(prs, study, m)
    build_evidence(prs, study, m, report)
    prs.save(destination)
    prs.save(destination)
    inspection = validate_deck(destination, report)
    print(json.dumps({"output": str(destination), "vector_editable": True, "validation": inspection}, ensure_ascii=False))
    return destination


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
