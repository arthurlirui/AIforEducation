"""Run real-oil-painting Canvas3D checks along authored Blender camera frames."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import numpy as np
from PIL import Image

from oilpainting_studio.canvas3d.blender_io import export_blender_scene, read_blender_passes
from oilpainting_studio.canvas3d.rasterize import SourceRegion, save_gbuffer
from oilpainting_studio.canvas3d.refinement import anchored_detail_error, optimize_stroke_colors, painting_view_l1, sample_image
from .real_painting_data import file_sha256, load_starry_context
from .real_stroke_probe import sample_real_strokes


def _save_rgb(image: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(image * 255, 0, 255).astype(np.uint8)).save(path)


def run_experiment(project: Path, root: Path, *, with_blender: bool = True) -> dict:
    """The dataset is a real oil painting, not a synthetic stand-in image."""
    image_path = project / "images" / "Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg"
    spec_path = root / "assets" / "scene_spec.json"
    curated_path = project.parent / "Portal" / "frontend" / "public" / "artilus" / "curated.json"
    blend_path = project.parent / "Portal" / "assets" / "artilus" / "starry-world.blend"
    if not spec_path.exists():
        raise FileNotFoundError("prepare_real_painting_assets.py must export the authored scene first")
    pipeline, metadata = load_starry_context(image_path, spec_path, curated_path, blend_path=blend_path)
    started = time.perf_counter()
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for variant, strength in (("without_source_uv", 0.0), ("source_uv", 1.0), ("naive_blind_uv", None)):
        for view_index, camera in enumerate(pipeline.camera_trajectory):
            before = time.perf_counter()
            if variant == "naive_blind_uv":
                result = pipeline.render_frame(camera, detail_strength=0.0)
                refined = np.clip(result.base_image + sample_image(pipeline.field.detail, result.gbuffer.source_uv), 0, 1)
            else:
                result = pipeline.render_frame(camera, detail_strength=strength)
                refined = result.refined_image
            visible_mask = result.gbuffer.valid_surface
            trusted = (result.gbuffer.region == SourceRegion.SOURCE_VISIBLE) & (result.gbuffer.source_confidence >= 0.999)
            frame = metadata["camera_frames"][view_index]
            row = {
                "sample_id": metadata["sample_id"],
                "variant": variant,
                "view_index": view_index,
                "frame": frame,
                "input_image_sha256": metadata["source_image_sha256"],
                "geometry_provenance": metadata["geometry_provenance"],
                "base_detail_error": anchored_detail_error(result.base_image, pipeline.field, result.gbuffer),
                "refined_detail_error": anchored_detail_error(refined, pipeline.field, result.gbuffer),
                "source_view_l1": painting_view_l1(refined, pipeline.field, result.gbuffer) if frame == 1 else None,
                "source_visible_pixels": int(trusted.sum()),
                "visible_surface_pixels": int(visible_mask.sum()),
                "source_visible_fraction_of_surface": float(trusted.sum() / max(int(visible_mask.sum()), 1)),
                "disoccluded_surface_pixels": int(((result.gbuffer.region == SourceRegion.DISOCCLUDED) & visible_mask).sum()),
                "unobserved_surface_pixels": int(((result.gbuffer.region == SourceRegion.UNOBSERVED) & visible_mask).sum()),
                "naive_unsafe_pixels": int((visible_mask & ~trusted).sum()) if variant == "naive_blind_uv" else 0,
                "runtime_ms": (time.perf_counter() - before) * 1000,
            }
            rows.append(row)
            _save_rgb(result.base_image, root / "frames" / variant / f"base_{frame:03d}.png")
            _save_rgb(refined, root / "frames" / variant / f"refined_{frame:03d}.png")
            if variant == "source_uv":
                save_gbuffer(result.gbuffer, root / "buffers" / f"frame_{frame:03d}", depth_range=(0, 60))
    with (root / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    stroke_result = sample_real_strokes(pipeline)
    (root / "stroke_optimization.json").write_text(json.dumps(stroke_result, indent=2), encoding="utf-8")
    _save_rgb(pipeline.source.clay, root / "clay.png")
    _save_rgb(pipeline.field.orientation / np.pi, root / "brush_orientation.png")
    _save_rgb(pipeline.field.relief_proxy, root / "apparent_relief.png")
    blender_results = []
    if with_blender:
        for index, camera in enumerate(pipeline.camera_trajectory):
            frame = metadata["camera_frames"][index]
            target = root / "blender" / f"frame_{frame:03d}"
            manifest = export_blender_scene(pipeline.scene, camera, target)
            channels = read_blender_passes(target)
            manifest["frame"] = frame
            manifest["channel_validation"] = {
                "object_ids_present": sorted(int(value) for value in np.unique(channels["object_id"])),
                "finite_foreground_depth_pixels": int(np.isfinite(channels["depth"][channels["object_id"] > 0]).sum()),
                "object_id_min": int(channels["object_id"].min()),
                "object_id_max": int(channels["object_id"].max()),
                "image_size": list(channels["depth"].shape),
            }
            blender_results.append(manifest)
    report = {
        "schema_version": 2,
        "experiment": "real_starry_night_surface_art_multiview",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "actual oil painting and authored Blender recreation over three original camera poses; not neural reconstruction or AI video",
        "provenance": metadata,
        "geometry_sha256": file_sha256(blend_path),
        "generation_backend": "deterministic_reference_control",
        "rows": rows,
        "stroke_optimization": stroke_result,
        "blender": blender_results,
        "elapsed_seconds": time.perf_counter() - started,
    }
    (root / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (root / "provenance.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    project = Path(__file__).resolve().parents[1]
    parser.add_argument("--output", type=Path, default=project / "output" / "real_painting_trajectory")
    parser.add_argument("--skip-blender", action="store_true")
    args = parser.parse_args()
    report = run_experiment(project, args.output, with_blender=not args.skip_blender)
    print(json.dumps({
        "rows": len(report["rows"]),
        "camera_frames": report["provenance"]["camera_frames"],
        "blender_cameras": len(report["blender"]),
        "output": str(args.output),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
