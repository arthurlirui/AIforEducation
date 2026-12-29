"""Build paper tables/panels only from the completed real-painting report."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from .export_paper_assets import _panels
from .real_painting_data import file_sha256


def export_real_assets(project: Path) -> list[Path]:
    study = project / "output" / "real_painting_trajectory"
    report = json.loads((study / "report.json").read_text(encoding="utf-8"))
    if report.get("experiment") != "real_starry_night_surface_art_multiview":
        raise ValueError("the selected artifact is not the verified real-painting multiview dataset")
    if not report["provenance"]["is_real_historical_painting"]:
        raise ValueError("synthetic inputs cannot be relabelled as real paintings")
    destination = project / "paper" / "ICME2027" / "figures" / "generated"
    destination.mkdir(parents=True, exist_ok=True)
    groups = {}
    for row in report["rows"]:
        groups.setdefault(row["variant"], []).append(row)
    lines = [
        "\\begin{table}[t]", "\\centering", "\\footnotesize",
        "\\caption{Results on one actual historical oil painting (The Starry Night, 1889), evaluated under the author's Blender camera frames 1, 48 and 96. Values are means across those three viewpoints. This is a real-input feasibility check, not an automatic-reconstruction or neural-video benchmark.}", "\\label{tab:real_painting_validation}",
        "\\begin{tabular*}{\\columnwidth}{@{\\extracolsep{\\fill}}lccr@{}}", "\\toprule",
        "Variant & Base detail & Final detail & Unsafe UV \\\\",
        "\\midrule",
    ]
    labels = {
        "without_source_uv": "Without Source-UV",
        "source_uv": "Source-UV refinement",
        "naive_blind_uv": "Naive UV (negative control)",
    }
    unsafe_totals = {}
    for name, rows in groups.items():
        base = float(np.mean([row["base_detail_error"] for row in rows]))
        final = float(np.mean([row["refined_detail_error"] for row in rows]))
        unsafe = sum(row["naive_unsafe_pixels"] for row in rows)
        unsafe_totals[name] = unsafe
        lines.append(f"{labels[name]} & {base:.6f} & {final:.6f} & {unsafe} " + "\\\\")
    lines.extend(["\\bottomrule", "\\end{tabular*}", "\\end{table}", ""])
    (destination / "real_starry_validation.tex").write_text("\n".join(lines), encoding="utf-8")
    frames = [1, 48, 96]
    with (destination / "real_starry_camera_validation.tex").open("w", encoding="utf-8") as handle:
        handle.write("\n".join([
            "\\begin{table}[t]", "\\centering", "\\footnotesize",
            "\\caption{Geometric observability on the real-painting case. Confidence falls under large relative viewpoint changes; unsupported surfaces are not automatically interpreted as painterly truth.}", "\\label{tab:real_camera_validation}",
            "\\scriptsize",
            "\\begin{tabular*}{\\columnwidth}{@{\\extracolsep{\\fill}}lcccc@{}}", "\\toprule",
            "Authored frame & Visible source \\% & Disoccluded & Unobserved \\\\",
            "\\midrule",
        ]))
        for index in frames:
            row = next(row for row in report["rows"] if row["variant"] == "source_uv" and row["frame"] == index)
            handle.write(f"{index} & {row['source_visible_fraction_of_surface'] * 100:.1f} & {row['disoccluded_surface_pixels']} & {row['unobserved_surface_pixels']} " + "\\\\\n")
        handle.write("\n".join(["\\bottomrule", "\\end{tabular*}", "\\end{table}", ""]))
    stroke = report["stroke_optimization"]
    (destination / "real_stroke_optimization.tex").write_text("\n".join([
        "\\begin{table}[t]", "\\centering", "\\footnotesize",
        "\\caption{Stroke optimization over 64 actual source-visible surface samples. Positions remain fixed; only RGB appearance parameters are optimized.}",
        "\\label{tab:real_stroke_optimization}", "\\begin{tabular}{@{}lcc@{}}", "\\toprule",
        "Iterations & Initial loss & Final loss \\\\", "\\midrule",
        f"60 & {stroke['initial_loss']:.8f} & {stroke['final_loss']:.8f} \\\\",
        "\\bottomrule", "\\end{tabular}", "\\end{table}", "",
    ]), encoding="utf-8")
    _panels([
        ("Author clay, frame 1", Image.open(study / "blender" / "frame_001" / "clay.png").convert("RGB")),
        ("Source-UV, frame 1", Image.open(study / "frames" / "source_uv" / "refined_001.png").convert("RGB")),
        ("Source-UV, frame 48", Image.open(study / "frames" / "source_uv" / "refined_048.png").convert("RGB")),
        ("Source-UV, frame 96", Image.open(study / "frames" / "source_uv" / "refined_096.png").convert("RGB")),
    ], destination / "real_starry_multiview.png")
    manifest = {
        "report_sha256": hashlib.sha256((study / "report.json").read_bytes()).hexdigest(),
        "input_image_sha256": file_sha256(Path(report["provenance"]["source_image"])),
        "geometry_sha256": report["geometry_sha256"],
        "controlled_only": False,
        "real_historical_oil_painting": True,
        "geometry_type": "artist_authored_recreation",
        "video_inference": False,
        "camera_frames": [1, 48, 96],
        "rights_status": report["provenance"]["rights_status"],
        "distribution_scope": report["provenance"]["distribution_scope"],
        "aggregate": {
            "base_error_without_uv": float(np.mean([row["base_detail_error"] for row in groups["without_source_uv"]])),
            "error_with_source_uv": float(np.mean([row["refined_detail_error"] for row in groups["source_uv"]])),
            "naive_unsafe_pixels": unsafe_totals["naive_blind_uv"],
        },
    }
    storage = destination / "real_painting_asset_manifest.json"
    storage.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return [destination / "real_starry_validation.tex", destination / "real_starry_camera_validation.tex", destination / "real_stroke_optimization.tex", destination / "real_starry_multiview.png", storage]


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    paths = export_real_assets(project)
    print(json.dumps({"assets": [str(path) for path in paths]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
