#!/usr/bin/env python3
"""Archive the oil-painted Artilus assets without modifying their sources.

Requires Python and Pillow. Run from any working directory, for example:
    py -X utf8 Artilus/brand/archive_oil_logo.py --build
    py -X utf8 Artilus/brand/archive_oil_logo.py --verify
    py -X utf8 Artilus/brand/archive_oil_logo.py --inspect

The JPEG lockup and transparent mark are byte-for-byte copies. The wordmark is
extracted from the original lockup with a hand-drawn spatial mask and white-to-
alpha conversion; no font is rendered. Its SVG embeds that extracted raster PNG
and is explicitly identified as a raster-embedded SVG, not vector tracing.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image, ImageDraw


BRAND_DIR = Path(__file__).resolve().parent
REPO_ROOT = BRAND_DIR.parents[1]
SOURCES = {
    "lockup": REPO_ROOT
    / "OilPaintingStudio/gui/public/brand/artilus/artilus-lockup.jpg",
    "mark": REPO_ROOT
    / "OilPaintingStudio/gui/public/brand/artilus/artilus-mark.png",
    "wordless_reference": REPO_ROOT
    / "OilPaintingStudio/assets/brand/artilus-wordless/reference.jpg",
}
OUTPUTS = {
    "lockup": BRAND_DIR / "artilus-oil-lockup.jpg",
    "mark": BRAND_DIR / "artilus-oil-mark.png",
    "wordmark": BRAND_DIR / "artilus-oil-wordmark.png",
    "svg": BRAND_DIR / "artilus-oil-wordmark.svg",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_hashes() -> dict[str, str]:
    return {name: sha256(path) for name, path in SOURCES.items()}


def inspect_sources() -> None:
    for name, path in SOURCES.items():
        with Image.open(path) as image:
            image.load()
            alpha = image.getchannel("A") if "A" in image.getbands() else None
            print(
                f"{name}: {path}\n"
                f"  format={image.format} mode={image.mode} size={image.size} "
                f"alpha={alpha.getextrema() if alpha else 'none'} "
                f"sha256={sha256(path)}"
            )


def extract_wordmark() -> tuple[int, int]:
    """Extract the handwritten letters while excluding the surrounding shell.

    Coordinates refer to the 1486 x 1062 source. Two spatial polygons isolate
    the capital A and the remaining letters; they deliberately do not trace or
    invent individual glyph contours. The source pixels and dry-brush edges are
    retained through a background-removal operation.
    """
    crop_box = (440, 520, 1410, 920)
    with Image.open(SOURCES["lockup"]) as source:
        crop = source.convert("RGB").crop(crop_box)

    def local(points: list[tuple[int, int]]) -> list[tuple[int, int]]:
        return [(x - crop_box[0], y - crop_box[1]) for x, y in points]

    mask = Image.new("L", crop.size, 0)
    draw = ImageDraw.Draw(mask)
    # Capital A, including its crossbar and the long descending right stroke.
    draw.polygon(
        local(
            [
                (450, 738), (495, 711), (562, 630), (591, 581),
                (607, 568), (622, 568), (636, 575), (650, 606),
                (661, 637), (690, 699), (700, 720), (716, 780),
                (727, 830), (741, 866), (764, 905), (725, 900),
                (691, 876), (669, 848), (658, 826), (540, 833),
                (520, 842), (479, 840), (464, 830), (472, 805),
                (480, 779), (461, 766), (454, 751),
            ]
        ),
        fill=255,
    )
    # Handwritten "rtilus", with a top envelope that avoids shell fragments.
    draw.polygon(
        local(
            [
                (700, 648), (736, 648), (759, 657), (820, 657),
                (840, 593), (873, 585), (883, 645), (934, 645),
                (937, 590), (965, 584), (993, 586), (1002, 529),
                (1044, 527), (1066, 548), (1071, 643), (1090, 650),
                (1240, 650), (1256, 640), (1368, 641), (1391, 651),
                (1389, 756), (1395, 810), (1370, 839), (1294, 864),
                (1182, 891), (1100, 873), (1080, 848), (1030, 847),
                (893, 842), (836, 838), (708, 841),
            ]
        ),
        fill=255,
    )

    # Estimate the warm-white paper color from a clean area of the same image.
    with Image.open(SOURCES["lockup"]) as source:
        paper = source.convert("RGB").crop((1110, 450, 1390, 500))
    paper_bytes = paper.tobytes()
    pixel_count = paper.width * paper.height
    background = tuple(
        sorted(paper_bytes[channel::3])[pixel_count // 2]
        for channel in range(3)
    )

    result = Image.new("RGBA", crop.size, (0, 0, 0, 0))
    output = result.load()
    source_pixels = crop.load()
    mask_pixels = mask.load()
    for y in range(crop.height):
        for x in range(crop.width):
            if mask_pixels[x, y] == 0:
                continue
            red, green, blue = source_pixels[x, y]
            # Colour-to-alpha against the locally sampled paper. Unlike a flat
            # luminance threshold, this preserves semi-transparent brush edges.
            alpha = max(
                0.0,
                (background[0] - red) / background[0],
                (background[1] - green) / background[1],
                (background[2] - blue) / background[2],
            )
            if alpha <= 0.045:
                continue
            foreground = []
            for channel, paper_channel in zip((red, green, blue), background):
                value = (channel - (1.0 - alpha) * paper_channel) / alpha
                foreground.append(max(0, min(255, round(value))))
            output[x, y] = (
                foreground[0], foreground[1], foreground[2],
                255 if alpha >= 0.90 else max(1, round(alpha * 255)),
            )

    alpha = result.getchannel("A")
    visible = alpha.point(lambda value: 255 if value >= 8 else 0)
    bbox = visible.getbbox()
    if bbox is None:
        raise RuntimeError("wordmark extraction produced no visible pixels")
    padding = 12
    padded = (
        max(0, bbox[0] - padding), max(0, bbox[1] - padding),
        min(result.width, bbox[2] + padding),
        min(result.height, bbox[3] + padding),
    )
    result = result.crop(padded)
    result.save(OUTPUTS["wordmark"], optimize=True)
    return result.size


def write_raster_embedded_svg() -> None:
    """Wrap the actual extracted PNG; do not claim this is traced vector art."""
    png_bytes = OUTPUTS["wordmark"].read_bytes()
    with Image.open(OUTPUTS["wordmark"]) as image:
        width, height = image.size
    encoded = base64.b64encode(png_bytes).decode("ascii")
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     width="{width}" height="{height}" viewBox="0 0 {width} {height}"
     role="img" aria-labelledby="title description"
     data-format="raster-embedded-svg">
  <title id="title">Artilus oil-painted handwritten wordmark</title>
  <desc id="description">Raster-embedded SVG. Contains the transparent PNG extracted from artilus-lockup.jpg; this is not vector-traced artwork and uses no font.</desc>
  <image width="{width}" height="{height}"
         href="data:image/png;base64,{encoded}"/>
</svg>
'''
    OUTPUTS["svg"].write_text(svg, encoding="utf-8", newline="\n")


def build_assets() -> None:
    before = source_hashes()
    # Byte-for-byte copies preserve the actual JPEG and the original alpha PNG.
    OUTPUTS["lockup"].write_bytes(SOURCES["lockup"].read_bytes())
    OUTPUTS["mark"].write_bytes(SOURCES["mark"].read_bytes())
    size = extract_wordmark()
    write_raster_embedded_svg()
    after = source_hashes()
    if before != after:
        raise RuntimeError("a read-only source changed while assets were generated")
    print(f"Extracted handwritten wordmark: {size[0]} x {size[1]} px")
    verify_assets()


def image_report(name: str, path: Path) -> None:
    with Image.open(path) as image:
        image.load()
        alpha = image.getchannel("A") if "A" in image.getbands() else None
        alpha_range = alpha.getextrema() if alpha else None
        histogram = alpha.histogram() if alpha else None
        visible_pixels = sum(histogram[1:]) if histogram else None
        opaque_pixels = histogram[255] if histogram else None
        bbox = alpha.point(lambda value: 255 if value else 0).getbbox() if alpha else None
        if alpha and (visible_pixels == 0 or bbox is None):
            raise RuntimeError(f"{name} has no non-transparent pixels")
        channel_extrema = image.getextrema()
        if all(low == high for low, high in channel_extrema):
            raise RuntimeError(f"{name} appears to be a single-colour blank image")
        print(
            f"PASS {name}: format={image.format} mode={image.mode} "
            f"size={image.size} channel_extrema={channel_extrema} "
            f"alpha={alpha_range or 'none'} "
            f"visible_pixels={visible_pixels if visible_pixels is not None else image.width * image.height} "
            f"opaque_pixels={opaque_pixels if opaque_pixels is not None else 'n/a'} "
            f"visible_bbox={bbox or f'(0, 0, {image.width}, {image.height})'} "
            f"sha256={sha256(path)}"
        )


class PreviewImageParser(HTMLParser):
    """Collect local preview image sources without executing page content."""

    def __init__(self) -> None:
        super().__init__()
        self.sources: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "img":
            source = dict(attrs).get("src")
            if source:
                self.sources.append(source)


def verify_assets() -> None:
    for name in ("lockup", "mark", "wordmark", "svg"):
        if not OUTPUTS[name].is_file():
            raise RuntimeError(f"missing output: {OUTPUTS[name]}")
    image_report("artilus-oil-lockup.jpg", OUTPUTS["lockup"])
    image_report("artilus-oil-mark.png", OUTPUTS["mark"])
    image_report("artilus-oil-wordmark.png", OUTPUTS["wordmark"])

    with Image.open(OUTPUTS["wordmark"]) as wordmark:
        if wordmark.mode != "RGBA":
            raise RuntimeError("wordmark must be RGBA")
        alpha = wordmark.getchannel("A")
        if alpha.getextrema()[0] != 0 or alpha.getextrema()[1] == 0:
            raise RuntimeError("wordmark needs both transparent and visible pixels")

    for name in ("lockup", "mark"):
        if sha256(SOURCES[name]) != sha256(OUTPUTS[name]):
            raise RuntimeError(f"{name} archive is not byte-identical to its source")
        print(f"PASS artilus-oil-{name} source byte identity")

    tree = ET.parse(OUTPUTS["svg"])
    root = tree.getroot()
    if root.attrib.get("data-format") != "raster-embedded-svg":
        raise RuntimeError("SVG is not labelled raster-embedded-svg")
    image_nodes = root.findall("{http://www.w3.org/2000/svg}image")
    if len(image_nodes) != 1:
        raise RuntimeError("SVG must contain exactly one embedded raster image")
    encoded = image_nodes[0].attrib["href"].removeprefix("data:image/png;base64,")
    if base64.b64decode(encoded) != OUTPUTS["wordmark"].read_bytes():
        raise RuntimeError("SVG raster payload differs from wordmark PNG")
    print(
        f"PASS artilus-oil-wordmark.svg: readable XML, raster-embedded label, "
        f"embedded PNG matches {OUTPUTS['wordmark'].name}"
    )
    for name, path in SOURCES.items():
        with Image.open(path) as source_image:
            source_image.load()
            print(f"PASS read-only source {name} decodes successfully: {source_image.size}")

    preview_path = BRAND_DIR / "artilus-preview.html"
    parser = PreviewImageParser()
    parser.feed(preview_path.read_text(encoding="utf-8"))
    missing = [src for src in parser.sources if not (BRAND_DIR / src).is_file()]
    if missing:
        raise RuntimeError(f"preview has missing image files: {missing}")
    oil_references = {path.name for path in OUTPUTS.values() if path.suffix != ".svg"}
    if not oil_references.issubset(set(parser.sources)):
        raise RuntimeError("preview does not reference every archived raster image")
    print(f"PASS artilus-preview.html: all {len(parser.sources)} local image references resolve")
    print("PASS all source files remain readable and source outputs match originals")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--inspect", action="store_true", help="inspect read-only sources")
    actions.add_argument("--build", action="store_true", help="generate all archived assets")
    actions.add_argument("--verify", action="store_true", help="verify generated assets")
    args = parser.parse_args()
    if args.inspect:
        inspect_sources()
    elif args.build:
        build_assets()
    else:
        verify_assets()


if __name__ == "__main__":
    main()
