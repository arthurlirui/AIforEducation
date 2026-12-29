"""End-to-end controlled experiment and auditable artifact test."""
from __future__ import annotations

import csv
import json

from experiments.run_canvas3d_experiments import run_experiment


def test_controlled_experiment_produces_auditable_results(tmp_path):
    report = run_experiment(tmp_path / "study", with_blender=False, probe_server=True)
    root = tmp_path / "study"
    assert report["experiment"].startswith("controlled_")
    assert report["generator"] == "deterministic_reference_control"
    assert report["ai_inference_claimed"] is False
    assert report["blender"] is None
    assert report["comfy_readiness"]["actual_generation_submitted"] is False
    loaded = json.loads((root / "report.json").read_text(encoding="utf-8"))
    assert len(loaded["rows"]) == 12
    assert loaded["stroke_optimization"]["final_loss"] < loaded["stroke_optimization"]["initial_loss"]
    fieldnames = list(csv.DictReader((root / "metrics.csv").open(encoding="utf-8")))[0].keys()
    assert {"variant", "base_detail_error", "refined_detail_error", "foreground_depth_order_accuracy"} <= set(fieldnames)
    baseline = next(row for row in report["rows"] if row["variant"] == "baseline_no_anchor" and row["frame"] == 0)
    anchored = next(row for row in report["rows"] if row["variant"] == "source_uv_refinement" and row["frame"] == 0)
    assert anchored["refined_detail_error"] < baseline["refined_detail_error"]
    assert anchored["source_view_l1"] < baseline["source_view_l1"]
    assert (root / "verification_montage.png").stat().st_size > 1000
    assert (root / "source_gbuffer" / "buffers.npz").is_file()
    negative = next(row for row in report["rows"] if row["variant"] == "naive_blind_uv_untrusted_copy")
    assert negative["unsafe_projection_pixels"] > 0

    import cv2
    capture = cv2.VideoCapture(str(root / "controlled_animation.mp4"))
    assert (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))) == (96, 72)
    assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) == 4
    capture.release()
