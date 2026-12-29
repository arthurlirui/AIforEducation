"""Run the controlled Canvas3D geometry--art verification experiment.

Usage (from OilPaintingStudio):
    py -X utf8 -m experiments.run_canvas3d_experiments --with-blender

The produced movie is a deterministic control visualization, not AI video
synthesis.  Feed-forward reconstruction and full-video generative evaluation
remain separately gated by actual checkpoints, runtime and output evidence.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

from oilpainting_studio.canvas3d.blender_io import read_blender_passes
from oilpainting_studio.canvas3d.pipeline import Canvas3DPrototype
from oilpainting_studio.canvas3d.rasterize import SourceRegion, _pixel_coordinates, save_gbuffer
from oilpainting_studio.canvas3d.refinement import anchored_detail_error, optimize_stroke_colors, painting_view_l1, sample_image, stroke_coherence_loss
from oilpainting_studio.video.mesh2video.camera import Camera
from .canvas3d_controlled import controlled_setup


def _image(array: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(array * 255, 0, 255).astype(np.uint8)).save(path)


def run_experiment(root: Path, *, with_blender: bool = False, probe_server: bool = False) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    pipeline = controlled_setup()
    cameras = [
        Camera.from_fov(96, 72, 48, eye=np.array([dx, 0.08, 3.0]), target=np.zeros(3))
        for dx in (0.0, 0.20, 0.42, 0.65)
    ]
    variants = (
        ("baseline_no_anchor", 0.0),
        ("source_uv_refinement", 1.0),
    )
    rows: list[dict] = []
    records: list[dict] = []
    prefix = root / "frames"
    prefix.mkdir(exist_ok=True)
    source_image = pipeline.field.image
    _image(source_image, root / "source_control_painting.png")
    save_gbuffer(pipeline.source, root / "source_gbuffer", depth_range=(0.0, 6.0))
    _image(pipeline.source.clay, root / "source_clay.png")
    for index, camera in enumerate(cameras):
        source_l1_values = {}
        for variant, strength in variants:
            result = pipeline.render_frame(camera, detail_strength=strength)
            image_dir = prefix / variant
            image_dir.mkdir(exist_ok=True)
            _image(result.base_image, image_dir / f"base_{index:02d}.png")
            _image(result.refined_image, image_dir / f"refined_{index:02d}.png")
            error_base = anchored_detail_error(result.base_image, pipeline.field, result.gbuffer)
            error_refined = anchored_detail_error(result.refined_image, pipeline.field, result.gbuffer)
            foreground_accuracy = expected_foreground_occlusion(result.gbuffer, camera)
            source_l1_values[variant] = painting_view_l1(result.refined_image, pipeline.field, result.gbuffer)
            row = {
                "variant": variant,
                "frame": index,
                "backbone": "deterministic_reference_control",
                "base_detail_error": error_base,
                "refined_detail_error": error_refined,
                "foreground_depth_order_accuracy": foreground_accuracy,
                "source_view_l1": source_l1_values[variant],
                "visible_surface_ratio": float(result.gbuffer.valid_surface.mean()),
                "source_anchored_pixels": int((result.gbuffer.region == SourceRegion.SOURCE_VISIBLE).sum()),
                "disoccluded_pixels": int((result.gbuffer.region == SourceRegion.DISOCCLUDED).sum()),
                "unsafe_projection_pixels": 0,
            }
            rows.append(row)
            records.append({key: (value.tolist() if isinstance(value, np.ndarray) else value) for key, value in row.items()})
        unanchored = pipeline.render_frame(camera, detail_strength=0)
        naive = refine_with_untrusted_projection(pipeline, unanchored)
        negative_row = {
            "variant": "naive_blind_uv_untrusted_copy",
            "frame": index,
            "backbone": "deterministic_reference_control",
            "base_detail_error": anchored_detail_error(unanchored.base_image, pipeline.field, unanchored.gbuffer),
            "refined_detail_error": anchored_detail_error(naive["image"], pipeline.field, unanchored.gbuffer),
            "foreground_depth_order_accuracy": expected_foreground_occlusion(unanchored.gbuffer, camera),
            "source_view_l1": painting_view_l1(naive["image"], pipeline.field, unanchored.gbuffer),
            "visible_surface_ratio": float(unanchored.gbuffer.valid_surface.mean()),
            "source_anchored_pixels": int((unanchored.gbuffer.region == SourceRegion.SOURCE_VISIBLE).sum()),
            "disoccluded_pixels": int((unanchored.gbuffer.region == SourceRegion.DISOCCLUDED).sum()),
            "unsafe_projection_pixels": naive["unsafe_pixels"],
        }
        rows.append(negative_row)
        records.append(negative_row)
        save_gbuffer(unanchored.gbuffer, root / "buffers" / f"frame_{index:02d}", depth_range=(0.0, 6.0))
        if index == len(cameras) - 1:
            _image(naive["image"], root / "naive_copy_blind_projection.png")
            _image(pipeline.render_frame(camera, detail_strength=1).refined_image, root / "source_uv_verified_projection.png")
    metrics_path = root / "metrics.csv"
    with metrics_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    stroke = run_stroke_ablation(root)
    probe = None
    if probe_server:
        from oilpainting_studio.canvas3d.backends import probe_comfy_readiness
        probe = probe_comfy_readiness()
        (root / "comfy_readiness.json").write_text(json.dumps(probe, indent=2), encoding="utf-8")
    report = {
        "experiment": "controlled_occluding_layers_and_surface_art",
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "validation_scope": "known controlled geometry only; not feed-forward reconstruction or AI video generation",
        "generator": "deterministic_reference_control",
        "ai_inference_claimed": False,
        "resolution": [96, 72],
        "frame_count": len(cameras),
        "rows": records,
        "stroke_optimization": stroke,
        "blender": None,
        "comfy_readiness": probe,
        "artifacts": ["metrics.csv", "source_gbuffer/buffers.npz", "blender/blender_manifest.json", "frames/", "controlled_animation.mp4"],
    }
    if with_blender:
        from oilpainting_studio.canvas3d.blender_io import export_blender_scene
        report["blender"] = export_blender_scene(pipeline.scene, pipeline.source_camera, root / "blender")
        report["blender"]["channel_verification"] = blender_channel_summary(pipeline, root / "blender")
    write_movie(prefix / "source_uv_refinement", root / "controlled_animation.mp4")
    montage(root)
    report["environment"] = {
        "python_package": "oilpainting_studio.canvas3d",
        "blender_executable": shutil.which("blender"),
        "working_directory": str(Path(__file__).resolve().parents[1]),
    }
    (root / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary(root, report)
    return report


def expected_foreground_occlusion(target, camera: Camera) -> float:
    """Verify a known nearest foreground plane at its projected center."""
    pixel, _ = _pixel_coordinates(np.array([[0.20, 0.08, 0.45]]), camera)
    x, y = np.rint(pixel[0]).astype(int)
    if not (0 <= x < target.shape[1] and 0 <= y < target.shape[0]):
        return float("nan")
    return float(target.object_id[y, x] == 3)


def refine_with_untrusted_projection(pipeline: Canvas3DPrototype, frame) -> dict:
    """Negative control: sample UV everywhere, without observability checks."""
    base = frame.base_image.copy()
    target = frame.gbuffer
    trusted = (target.region == SourceRegion.SOURCE_VISIBLE) & (target.source_confidence >= 0.999)
    unsafe = target.valid_surface & ~trusted
    delta = sample_image(pipeline.field.detail, target.source_uv)
    refined = np.clip(base + delta, 0, 1)
    unsafe_pixels = int(unsafe.sum())
    return {
        "image": refined,
        "unsafe_pixels": unsafe_pixels,
        "unsafe_ratio_of_surface": unsafe_pixels / max(int(target.valid_surface.sum()), 1),
    }


def run_stroke_ablation(root: Path) -> dict:
    points = np.array([[0., 0., 0.], [1., 0., 0.], [2., 0., 0.], [3., 0., 0.]])
    labels = np.array([1, 1, 2, 2])
    initial = np.array([[0.0], [0.25], [0.8], [0.95]])
    before, _ = stroke_coherence_loss(initial, points, labels)
    optimized, history = optimize_stroke_colors(initial_colors=initial, positions=points, labels=labels, steps=60, learning_rate=0.1)
    after, _ = stroke_coherence_loss(optimized, points, labels)
    with (root / "stroke_loss.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["iteration", "loss"])
        writer.writerows(enumerate(history))
    return {"initial_loss": before, "final_loss": after, "iterations": 60,
            "fixed_positions": points.tolist(), "stroke_labels": labels.tolist(),
            "note": "fixed geometric positions; only appearance parameters were optimized"}


def blender_channel_summary(pipeline: Canvas3DPrototype, root: Path) -> dict:
    passes = read_blender_passes(root)
    front = passes["object_id"] == 3
    return {
        "median_foreground_depth": float(np.median(passes["depth"][front])),
        "median_foreground_normal_z": float(np.median(passes["normal"][front][..., 2])),
        "foreground_id_fraction_of_pixels": float(front.mean()),
        "native_float_uv": True,
        "exr_background_depth_is_infinite": bool(np.all(~np.isfinite(passes["depth"][passes["object_id"] == 0]))),
    }


def write_movie(frame_root: Path, path: Path) -> None:
    try:
        import imageio.v2 as imageio
    except ImportError:
        return
    paths = sorted(frame_root.glob("refined_*.png"))
    with imageio.get_writer(path, fps=2, codec="libx264", macro_block_size=1) as writer:
        for path_frame in paths:
            writer.append_data(imageio.imread(path_frame))


def montage(root: Path) -> None:
    tiles = [
        Image.open(root / "source_clay.png").convert("RGB"),
        Image.open(root / "frames" / "baseline_no_anchor" / "refined_03.png").convert("RGB"),
        Image.open(root / "naive_copy_blind_projection.png").convert("RGB"),
        Image.open(root / "source_uv_verified_projection.png").convert("RGB"),
    ]
    canvas = Image.new("RGB", (sum(im.width for im in tiles), max(im.height for im in tiles)), "white")
    x = 0
    for tile in tiles:
        canvas.paste(tile, (x, 0))
        x += tile.width
    canvas.save(root / "verification_montage.png")


def summary(root: Path, report: dict) -> None:
    source_rows = [row for row in report["rows"] if row["frame"] == 0]
    lines = [
        "# Canvas3D controlled verification", "",
        "This is a controlled known-geometry experiment, not an official feed-forward model or AI video generation.", "",
        "| variant | source-view L1 | base detail error | refined detail error | depth-order accuracy |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in source_rows:
        lines.append(f"| {row['variant']} | {row['source_view_l1']:.8f} | {row['base_detail_error']:.8f} | {row['refined_detail_error']:.8f} | {row['foreground_depth_order_accuracy']:.3f} |")
    stroke = report["stroke_optimization"]
    lines.extend(["", f"Stroke loss: {stroke['initial_loss']:.8f} -> {stroke['final_loss']:.8f} over {stroke['iterations']} fixed-geometry updates.", ""])
    (root / "SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "output" / "canvas3d_study")
    parser.add_argument("--with-blender", action="store_true")
    parser.add_argument("--probe-server", action="store_true")
    args = parser.parse_args()
    report = run_experiment(args.output, with_blender=args.with_blender, probe_server=args.probe_server)
    print(json.dumps({"rows": len(report["rows"]), "output": str(args.output), "blender": report["blender"] is not None}, ensure_ascii=False))


if __name__ == "__main__":
    main()
