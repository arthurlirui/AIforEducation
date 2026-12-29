"""Audit real-input lineage and match the generated paper tables to it."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import json

import numpy as np

from .real_painting_data import file_sha256


def verify(project: Path) -> dict:
    root = project / "output" / "real_painting_trajectory"
    report = json.loads((root / "report.json").read_text(encoding="utf-8"))
    assert report["experiment"] == "real_starry_night_surface_art_multiview"
    metadata = report["provenance"]
    assert metadata["is_real_historical_painting"]
    assert file_sha256(Path(metadata["source_image"])) == metadata["source_image_sha256"]
    assert metadata["source_image_original_resolution"] == [1920, 1520]
    assert metadata["geometry_provenance"] == "artist_authored_curated_recreation_not_automatic_reconstruction"
    assert metadata["geometry_objects"] == 328 and metadata["geometry_triangles"] == 65504
    assert metadata["camera_frames"] == [1, 48, 96]
    assert not report["generation_backend"] or report["generation_backend"] == "deterministic_reference_control"
    assert file_sha256(Path(metadata["geometry_source"])) == report["geometry_sha256"]
    assert metadata["rights_status"] == "original_public_domain_digital_source_pending"
    groups = defaultdict(list)
    for row in report["rows"]:
        groups[row["variant"]].append(row)
    assert len(report["rows"]) == 9
    assert set(groups) == {"without_source_uv", "source_uv", "naive_blind_uv"}
    variants_by_frame = {(row["variant"], row["frame"]) for row in report["rows"]}
    for variant in groups:
        for frame in metadata["camera_frames"]:
            assert (variant, frame) in variants_by_frame
    assert all(0 <= row["source_visible_fraction_of_surface"] <= 1 for row in report["rows"])
    assert all(row["source_view_l1"] is None for row in report["rows"] if row["frame"] != 1)
    for name, rows in groups.items():
        assert all(np.isfinite(row["refined_detail_error"]) for row in rows)
    stroke = report["stroke_optimization"]
    assert stroke["sample_count"] == 64
    assert stroke["final_loss"] < stroke["initial_loss"]
    assert stroke["geometry_positions_preserved"]
    for row in report["rows"]:
        if row["variant"] in {"without_source_uv", "source_uv"}:
            assert row["naive_unsafe_pixels"] == 0
    for frame in metadata["camera_frames"]:
        directory = root / "blender" / f"frame_{frame:03d}"
        assert (directory / "scene.blend").is_file()
        assert (directory / "scene.glb").is_file()
        assert (directory / "depth.exr").is_file()
        assert (directory / "normal.exr").is_file()
        assert (directory / "source_uv.exr").is_file()
        assert (directory / "object_id.exr").is_file()
    table_root = project / "paper" / "ICME2027" / "figures" / "generated"
    main_table = (table_root / "real_starry_validation.tex").read_text(encoding="utf-8")
    figures_table = (table_root / "real_stroke_optimization.tex").read_text(encoding="utf-8")
    raw_stroke = json.loads((root / "stroke_optimization.json").read_text(encoding="utf-8"))
    assert raw_stroke["initial_loss"] == stroke["initial_loss"]
    assert raw_stroke["final_loss"] == stroke["final_loss"]
    assert f"{stroke['initial_loss']:.8f}" in figures_table
    assert f"{stroke['final_loss']:.8f}" in figures_table
    no_anchor = np.mean([row["base_detail_error"] for row in groups["without_source_uv"]])
    refined = np.mean([row["refined_detail_error"] for row in groups["source_uv"]])
    assert f"{no_anchor:.6f}" in main_table
    assert f"{refined:.6f}" in main_table
    unsafe = sum(row["naive_unsafe_pixels"] for row in groups["naive_blind_uv"])
    assert str(unsafe) in main_table
    documents = [project / "paper" / "ICME2027" / "main.tex", project / "paper" / "ICME2027" / "sec" / "intro.tex", project / "paper" / "ICME2027" / "sec" / "experiment.tex", project / "paper" / "ICME2027" / "sec" / "conclusion.tex"]
    for document in documents:
        body = document.read_text(encoding="utf-8")
        assert f"{no_anchor:.6f}" in body, f"missing real baseline in {document.name}"
        assert f"{refined:.6f}" in body, f"missing real refinement in {document.name}"
    assert all(rule.rstrip().endswith("\\\\") for line in main_table.splitlines() if "Source-UV refinement" in line for rule in [line])
    print(f"verified real painting: {metadata['title']}; 9 rows over frames {metadata['camera_frames']}")
    print(f"mean error: {no_anchor:.6f} -> {refined:.6f}; unsafe naive pixels: {unsafe}")
    print(f"stroke loss: {stroke['initial_loss']:.8f} -> {stroke['final_loss']:.8f}")
    return {"real_input_verified": True, "rows": len(report["rows"]), "blender_cameras": len(report["blender"])}


if __name__ == "__main__":
    manifest = verify(Path(__file__).resolve().parents[1])
    print(json.dumps(manifest))
