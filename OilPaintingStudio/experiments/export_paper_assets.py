"""Export LaTeX tables and image panels from completed experiment artifacts."""
from __future__ import annotations

from collections import defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _fitted_font(text: str, max_width: int, start: int) -> ImageFont.ImageFont:
    font = _font(start)
    size = start
    while size > 7 and font.getbbox(text)[2] > max_width:
        size -= 1
        font = _font(size)
    if font.getbbox(text)[2] > max_width:
        raise ValueError(f"panel title cannot fit: {text}")
    return font


def _panels(items: list[tuple[str, Image.Image]], destination: Path, scale: int = 3) -> None:
    width, height = items[0][1].size
    header = 32 * scale
    canvas = Image.new("RGB", (width * len(items) * scale, (height * scale) + header), "white")
    draw = ImageDraw.Draw(canvas)
    for index, (title, panel) in enumerate(items):
        canvas.paste(panel.resize((width * scale, height * scale), Image.Resampling.NEAREST), (index * width * scale, header))
        draw.text((index * width * scale + 8, 5), title, fill="black", font=_fitted_font(title, width * scale - 16, 12 * scale))
    canvas.save(destination)


def _region_preview(region: np.ndarray) -> Image.Image:
    palette = np.array([[230, 235, 238], [45, 128, 114], [218, 163, 77]], dtype=np.uint8)
    return Image.fromarray(palette[np.clip(region, 0, 2)])


def export_paper_assets(study: Path, paper: Path) -> list[Path]:
    report = json.loads((study / "report.json").read_text(encoding="utf-8"))
    destination = paper / "figures" / "generated"
    destination.mkdir(parents=True, exist_ok=True)
    _panels([
        ("Source control image", Image.open(study / "source_control_painting.png").convert("RGB")),
        ("Clay, view 3", Image.open(study / "buffers" / "frame_03" / "clay.png").convert("RGB")),
        ("Naive UV projection", Image.open(study / "naive_copy_blind_projection.png").convert("RGB")),
        ("Verified Source-UV", Image.open(study / "source_uv_verified_projection.png").convert("RGB")),
    ], destination / "controlled_detail.png")
    source_buffers = np.load(study / "source_gbuffer" / "buffers.npz")
    uv_rgb = np.zeros((*source_buffers["source_uv"].shape[:2], 3), dtype=np.uint8)
    uv_rgb[..., :2] = np.clip(source_buffers["source_uv"] * 255, 0, 255).astype(np.uint8)
    uv_rgb[..., 2] = np.clip(source_buffers["source_confidence"] * 255, 0, 255).astype(np.uint8)
    _panels([
        ("Linear depth", Image.open(study / "source_gbuffer" / "depth.png").convert("RGB")),
        ("Camera normal", Image.open(study / "source_gbuffer" / "normal.png").convert("RGB")),
        ("Source-UV + confidence", Image.fromarray(uv_rgb)),
        ("Region classes", _region_preview(source_buffers["region"])),
    ], destination / "controlled_gbuffer.png")
    blender = destination / "blender_clay.png"
    if (study / "blender" / "clay.png").exists():
        blender.write_bytes((study / "blender" / "clay.png").read_bytes())
    grouped = defaultdict(list)
    for row in report["rows"]:
        grouped[row["variant"]].append(row)
    labels = {
        "baseline_no_anchor": "Without Source-UV",
        "source_uv_refinement": "\\textbf{Source-UV refinement}",
        "naive_blind_uv_untrusted_copy": "Naive UV (negative control)",
    }
    lines = [
        "\\begin{table}[t]",
        "\\centering",
        "\\scriptsize",
        "\\caption{Measured controlled-scene validation. $E_{\\rm detail}$ is the source-anchored high-frequency residual error (mean of four views); PV-$L_1$ is defined only at the source camera. Unsafe UV counts are shown for the negative control, not used by the proposed method.}",
        "\\label{tab:controlled_validation}",
        "\\setlength{\\tabcolsep}{2.2pt}",
        "\\begin{tabular*}{\\columnwidth}{@{\\extracolsep{\\fill}}lcccr@{}}",
        "\\toprule",
        "Variant & $E_{\\rm detail}^{\\rm base}$ & $E_{\\rm detail}^{\\rm final}$ & PV-$L_1$ (view 0) & Unsafe UV \\\\",
        "\\midrule",
    ]
    for name, rows in grouped.items():
        base = np.mean([row["base_detail_error"] for row in rows])
        final = np.mean([row["refined_detail_error"] for row in rows])
        source = next(row for row in rows if row["frame"] == 0)
        unsafe = sum(row["unsafe_projection_pixels"] for row in rows)
        lines.append(f"{labels[name]} & {base:.6f} & {final:.6f} & {source['source_view_l1']:.6f} & {unsafe} \\\\")
    lines.extend(["\\bottomrule", "\\end{tabular*}", "\\end{table}", ""])
    table = destination / "controlled_verification.tex"
    table.write_text("\n".join(lines), encoding="utf-8")
    stroke = report["stroke_optimization"]
    stroke_table = destination / "stroke_verification.tex"
    stroke_table.write_text("\n".join([
        "\\begin{table}[t]", "\\centering", "\\footnotesize",
        "\\caption{Fixed-geometry appearance optimization on the controlled stroke set. Positions and labels are unchanged; only colors are optimized.}", "\\label{tab:stroke_verification}",
        "\\begin{tabular}{@{}lcc@{}}", "\\toprule",
        "Iterations & Initial $L_{\\rm stroke}$ & Final $L_{\\rm stroke}$ \\\\", "\\midrule",
        f"60 & {stroke['initial_loss']:.7f} & {stroke['final_loss']:.7f} \\\\",
        "\\bottomrule", "\\end{tabular}", "\\end{table}", "",
    ]), encoding="utf-8")
    manifest = {
        "source_report": str(study / "report.json"),
        "source_report_sha256": hashlib.sha256((study / "report.json").read_bytes()).hexdigest(),
        "controlled_only": True,
        "ai_generation_claimed": False,
        "report_created_utc": report["created_utc"],
        "tables_and_images": sorted(str(path.relative_to(destination)) for path in destination.iterdir() if path.is_file() and path.suffix in {".png", ".tex"}),
    }
    (destination / "asset_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return list(destination.glob("*.png")) + [table, stroke_table]


def main() -> None:
    from argparse import ArgumentParser
    parser = ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--study", type=Path, default=root / "output" / "canvas3d_study")
    parser.add_argument("--paper", type=Path, default=root / "paper" / "ICME2027")
    args = parser.parse_args()
    paths = export_paper_assets(args.study, args.paper)
    print(json.dumps({"written": [str(path) for path in paths]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
