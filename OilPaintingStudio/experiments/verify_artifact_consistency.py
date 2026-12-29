"""Fail when manuscript metrics drift from their measured report artifacts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from .run_canvas3d_experiments import run_stroke_ablation


def main() -> None:
    project = Path(__file__).resolve().parents[1]
    study = project / "output" / "canvas3d_study"
    report = json.loads((study / "report.json").read_text(encoding="utf-8"))
    assert not report["ai_inference_claimed"]
    rows = report["rows"]
    assert len(rows) == 12
    grouped = {}
    for row in rows:
        grouped.setdefault(row["variant"], []).append(row)
    base_detail = float(np.mean([row["base_detail_error"] for row in grouped["baseline_no_anchor"]]))
    final_detail = float(np.mean([row["refined_detail_error"] for row in grouped["source_uv_refinement"]]))
    source_l1 = next(row for row in grouped["baseline_no_anchor"] if row["frame"] == 0)["source_view_l1"]
    unsafe = sum(row["unsafe_projection_pixels"] for row in grouped["naive_blind_uv_untrusted_copy"])
    print(f"Mean residual baseline/final: {base_detail:.6f} / {final_detail:.6f}")
    print(f"Source anchor L1: {source_l1:.6f}; untrusted projected pixels: {unsafe}")
    check_strokes = project / "output" / "artifact_recompute"
    check_strokes.mkdir(exist_ok=True)
    recomputed = run_stroke_ablation(check_strokes)
    actual = report["stroke_optimization"]
    initial, final = recomputed["initial_loss"], recomputed["final_loss"]
    print(f"Current deterministic stroke loss: {initial:.10f} -> {final:.10f}")
    assert np.isclose(initial, actual["initial_loss"], rtol=0, atol=1e-12)
    assert np.isclose(final, actual["final_loss"], rtol=0, atol=1e-12)
    reduction = (1 - final / initial) * 100
    print(f"Reduction: {reduction:.6f}%")
    tex = project / "paper" / "ICME2027"
    manifest = json.loads((tex / "figures" / "generated" / "asset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_report_sha256"] == hashlib.sha256((study / "report.json").read_bytes()).hexdigest()
    table = (tex / "figures" / "generated" / "controlled_verification.tex").read_text(encoding="utf-8")
    for value in (f"{base_detail:.6f}", f"{final_detail:.6f}", f"{source_l1:.6f}", f"{unsafe}"):
        assert value in table, f"table drift from report: {value}"
    stroke_table = (tex / "figures" / "generated" / "stroke_verification.tex").read_text(encoding="utf-8")
    for value in (f"{initial:.7f}", f"{final:.7f}"):
        assert value in stroke_table, f"stroke table drift: {value}"
    documents = [tex / "main.tex", tex / "sec" / "intro.tex", tex / "sec" / "experiment.tex", tex / "sec" / "conclusion.tex"]
    for document in documents:
        text = document.read_text(encoding="utf-8")
        if document.name == "conclusion.tex":
            assert f"{actual['initial_loss']:.7f}" not in text, f"stale absolute preset in {document.name}"
        if document.name == "intro.tex":
            assert f"{actual['initial_loss']:.7f}" in text, f"stroke initial evidence missing: {document.name}"
            assert f"{actual['final_loss']:.7f}" in text, f"stroke final evidence missing: {document.name}"
        assert f"{base_detail:.6f}" in text, f"baseline detail mismatch: {document.name}"
        assert f"{final_detail:.6f}" in text, f"refined detail mismatch: {document.name}"
        assert f"{unsafe}" in text or document.name in {"main.tex", "intro.tex"}
        if document.name in {"main.tex", "conclusion.tex"}:
            assert f"{reduction:.1f}\\%" in text, f"stroke reduction mismatch in {document.name}"
    print("Report/table/manuscript consistency: PASS")
    print("Verified controlled evidence only; no real neural video generation claim added.")


if __name__ == "__main__":
    main()
