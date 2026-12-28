"""Build the true-vector Artilus oil-painted logo family.

Run with OpenCV and NumPy from the repository root:
    python Artilus/brand/build_oil_svg.py

Sources are the archived raster originals in this directory; SVGs are rebuilt
as real paths rather than embedding a PNG/JPEG inside an <svg> element.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

BRAND = Path(__file__).resolve().parent
REPO = BRAND.parents[1]
PUBLIC = REPO / "Portal" / "frontend" / "public" / "artilus"


def trace_mark(path: Path, colors=10) -> str:
    image = np.array(Image.open(path).convert("RGBA"))
    rgb, alpha = image[..., :3], image[..., 3]
    # Smooth the painted image before clustering to remove JPEG/brush speckle,
    # but retain the asymmetric nautilus silhouette and gold/cream chamber rims.
    soft = cv2.bilateralFilter(rgb, 9, 55, 55)
    soft = cv2.medianBlur(soft, 7)
    soft = cv2.resize(soft, (512, 512), interpolation=cv2.INTER_AREA)
    soft = cv2.GaussianBlur(soft, (0, 0), 1.8)
    small_alpha = cv2.resize(alpha, (512, 512), interpolation=cv2.INTER_AREA)
    opaque = small_alpha > 110
    pixels = soft[opaque].astype(np.float32)
    _, _, centers = cv2.kmeans(
        pixels, colors, None,
        (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 1.0),
        10, cv2.KMEANS_PP_CENTERS,
    )
    flat = soft.reshape(-1, 3).astype(np.float32)
    distances = ((flat[:, None, :] - centers[None, :, :]) ** 2).sum(2)
    labels = distances.argmin(1).reshape(512, 512)
    luminance = centers @ np.array([.299, .587, .114])
    ordered = np.argsort(luminance)
    paths = []
    for cluster in ordered[::-1]:
        mask = ((labels == cluster) & opaque).astype(np.uint8) * 255
        mask = cv2.medianBlur(mask, 5)
        mask = cv2.morphologyEx(
            mask, cv2.MORPH_CLOSE,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
        )
        mask = cv2.morphologyEx(
            mask, cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)),
        )
        count, components, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        for index in range(1, count):
            if stats[index, cv2.CC_STAT_AREA] < 140:
                mask[components == index] = 0
        contours, _ = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        chunks = []
        for contour in contours:
            if cv2.contourArea(contour) < 30:
                continue
            polygon = cv2.approxPolyDP(contour, 1.05, True).reshape(-1, 2)
            if len(polygon) < 3:
                continue
            chunks.append([(int(x * 2), int(y * 2)) for x, y in polygon])
        if not chunks:
            continue
        fill = "#%02x%02x%02x" % tuple(int(c) for c in centers[cluster])
        data = "".join(
            "M" + " ".join(f"{x},{y}" for x, y in points) + "Z"
            for points in chunks
        )
        paths.append(
            f'<path fill="{fill}" stroke="{fill}" stroke-width="1.2" '
            f'fill-rule="evenodd" d="{data}"/>'
        )
    return "\n    ".join(paths)


def trace_wordmark(path: Path) -> str:
    image = np.array(Image.open(path).convert("RGBA"))
    alpha = image[..., 3].astype(np.float32) / 255.0
    alpha = cv2.GaussianBlur(alpha, (0, 0), 1.0)
    mask = (alpha > .42).astype(np.uint8) * 255
    mask = cv2.morphologyEx(
        mask, cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)),
    )
    contours, _ = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    chunks = []
    for contour in contours:
        if cv2.contourArea(contour) < 180:
            continue
        polygon = cv2.approxPolyDP(contour, 1.4, True).reshape(-1, 2)
        if len(polygon) < 3:
            continue
        chunks.append([(int(x), int(y)) for x, y in polygon])
    return "".join(
        "M" + " ".join(f"{x},{y}" for x, y in points) + "Z"
        for points in chunks
    )


def svg_header(width, height, title, description):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{width}" height="{height}" viewBox="0 0 {width} {height}"
     role="img" aria-labelledby="title desc" data-format="vector-redesign">
  <title id="title">{title}</title>
  <desc id="desc">{description}</desc>'''


INK = '''<linearGradient id="oil-ink" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0E3159"/>
      <stop offset=".55" stop-color="#123A66"/>
      <stop offset="1" stop-color="#0A2547"/>
    </linearGradient>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    cv2.setRNGSeed(20261224)
    mark_paths = trace_mark(BRAND / "artilus-oil-mark.png")
    word_data = trace_wordmark(BRAND / "artilus-oil-wordmark.png")
    # Shared definitions keep lockup and individual files visually identical.
    mark_definition = f'<g id="oil-mark">{mark_paths}</g>'
    word_definition = (
        f'<path id="oil-wordmark" fill-rule="evenodd" stroke="none" '
        f'd="{word_data}"/>'
    )
    mark_svg = "\n".join([
        svg_header(1024, 1024, "Artilus · 油画鹦鹉螺图形", "基于 artilus-oil-mark.png 重建的纯路径矢量标志；不包含嵌入位图。"),
        f"  <defs>\n    {mark_definition}\n  </defs>",
        '  <use href="#oil-mark"/>', "</svg>", "",
    ])
    wordmark_svg = "\n".join([
        svg_header(953, 393, "Artilus · 油画手写纯文字标志", "基于 artilus-oil-wordmark.png 的手写轮廓重建；真实 SVG 路径，不含位图或字体依赖。"),
        f"  <defs>\n    {INK}\n  </defs>",
        f'  <path fill="url(#oil-ink)" fill-rule="evenodd" stroke="#0B294B" '
        f'stroke-width="1.2" stroke-linejoin="round" d="{word_data}"/>', "</svg>", "",
    ])
    outputs = {
        BRAND / "artilus-oil-lockup.svg": "Artilus · 油画鹦鹉螺完整标志",
        BRAND / "artilus-oil-lockup-reversed.svg": "Artilus · 深色底油画完整标志",
    }
    for output, title in outputs.items():
        reversed_logo = "reversed" in output.name
        background = "#173E46" if reversed_logo else "#FCFBF8"
        ink = "#F8F1E4" if reversed_logo else "url(#oil-ink)"
        lockup_svg = "\n".join([
            svg_header(1486, 1062, title, "由当前油画鹦鹉螺图形与 Artilus 手写文字版组合而成的纯矢量 SVG。"),
            "  <defs>",
            f"    {mark_definition}", f"    {word_definition}", f"    {INK}",
            "  </defs>",
            f'  <rect width="1486" height="1062" rx="14" fill="{background}"/>',
            '  <use href="#oil-mark" transform="translate(4 2) scale(.995)"/>',
            f'  <use href="#oil-wordmark" fill="{ink}" transform="translate(442 524)"/>',
            "</svg>", "",
        ])
        output.write_text(lockup_svg, encoding="utf-8", newline="\n")
    # The web navigation uses a deliberately horizontal lockup: at 44 px high,
    # the original portrait composition would make the handwritten text tiny.
    for filename, reversed_logo in (
        ("artilus-oil-word.svg", False),
        ("artilus-oil-word-reversed.svg", True),
    ):
        title = "Artilus · 油画鹦鹉螺完整标志"
        background = "#173E46" if reversed_logo else "#FCFBF8"
        ink = "#F8F1E4" if reversed_logo else "url(#oil-ink)"
        horizontal_svg = "\n".join([
            svg_header(1430, 430, title, "导航横版：左侧油画鹦鹉螺图形与右侧 Artilus 手写文字版，均为真实矢量路径。"),
            "  <defs>",
            f"    {mark_definition}", f"    {word_definition}", f"    {INK}",
            "  </defs>",
            f'  <rect width="1430" height="430" rx="14" fill="{background}"/>',
            '  <use href="#oil-mark" transform="scale(.42)"/>',
            f'  <use href="#oil-wordmark" fill="{ink}" transform="translate(420 18)"/>',
            "</svg>", "",
        ])
        for target_dir in (BRAND, PUBLIC):
            (target_dir / filename).write_text(horizontal_svg, encoding="utf-8", newline="\n")
    (BRAND / "artilus-oil-mark.svg").write_text(mark_svg, encoding="utf-8", newline="\n")
    (BRAND / "artilus-oil-wordmark.svg").write_text(wordmark_svg, encoding="utf-8", newline="\n")
    (PUBLIC / "artilus-oil-mark.svg").write_text(mark_svg, encoding="utf-8", newline="\n")
    (PUBLIC / "artilus-oil-wordmark.svg").write_text(wordmark_svg, encoding="utf-8", newline="\n")
    for output in [
        BRAND / "artilus-oil-mark.svg", BRAND / "artilus-oil-wordmark.svg",
        BRAND / "artilus-oil-lockup.svg", BRAND / "artilus-oil-lockup-reversed.svg",
        PUBLIC / "artilus-oil-mark.svg", PUBLIC / "artilus-oil-wordmark.svg",
        PUBLIC / "artilus-oil-word.svg", PUBLIC / "artilus-oil-word-reversed.svg",
        BRAND / "artilus-oil-word.svg", BRAND / "artilus-oil-word-reversed.svg",
    ]:
        assert "<image" not in output.read_text(encoding="utf-8"), output
        print(f"{output}: {output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
