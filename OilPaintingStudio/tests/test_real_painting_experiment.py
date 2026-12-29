"""Real historical oil-painting inputs and their auditable experiment outputs."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from oilpainting_studio.canvas3d.blender_io import read_blender_passes
from oilpainting_studio.canvas3d.model import GeometrySource
from experiments.real_painting_data import file_sha256, load_starry_context
from experiments.real_stroke_probe import sample_real_strokes

PROJECT = Path(__file__).resolve().parents[1]
IMAGE = PROJECT / "images" / "Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg"
SPEC = PROJECT / "output" / "real_painting_trajectory" / "assets" / "scene_spec.json"
CURATED = PROJECT.parent / "Portal" / "frontend" / "public" / "artilus" / "curated.json"
OUTPUT = PROJECT / "output" / "real_painting_trajectory"


@pytest.fixture(scope="module")
def real_context():
    for path, label in ((IMAGE, "real oil-painting image"), (CURATED, "rights provenance"), (SPEC, "authored Blender spec")):
        if not path.is_file():
            pytest.skip(f"required real-data fixture is absent: {label}; run the Blender asset preparation command")
    return load_starry_context(IMAGE, SPEC, CURATED)


def test_real_image_hash_and_provenance(real_context):
    _, metadata = real_context
    assert file_sha256(IMAGE) == metadata["source_image_sha256"]
    assert metadata["is_real_historical_painting"]
    assert metadata["artist"] == "Vincent van Gogh"
    assert metadata["source_image_original_resolution"] == list(Image.open(IMAGE).size)
    assert metadata["distribution_scope"] == "local_demo_not_unverified_open_license"
    assert metadata["rights_status"] == "original_public_domain_digital_source_pending"
    assert not metadata["neural_reconstruction_or_video_verified"]


def test_authored_inventory_and_three_camera_frames(real_context):
    pipeline, metadata = real_context
    assert len(pipeline.scene.objects) == 328
    assert sum(len(obj.faces) for obj in pipeline.scene.objects) == 65504
    assert all(obj.source == GeometrySource.ARTIST_AUTHORED for obj in pipeline.scene.objects)
    assert metadata["camera_frames"] == [1, 48, 96]
    assert len(pipeline.camera_trajectory) == 3
    assert pipeline.camera_trajectory[0].f_x == pipeline.source_camera.f_x


def test_source_uv_refinement_on_real_oil_painting(real_context):
    pipeline, _ = real_context
    baseline = pipeline.render_frame(pipeline.source_camera, detail_strength=0)
    corrected = pipeline.render_frame(pipeline.source_camera, detail_strength=1)
    assert int((corrected.gbuffer.region == 1).sum()) > 0
    assert corrected.metrics(pipeline.field)["anchored_detail_error_refined"] < baseline.metrics(pipeline.field)["anchored_detail_error_refined"]


def test_real_stroke_optimizer_preserves_geometry(real_context):
    pipeline, _ = real_context
    result = sample_real_strokes(pipeline, max_points=16, iterations=4)
    assert result["sample_count"] == 16
    assert result["geometry_positions_preserved"]
    assert result["loss_decreased"]
    assert np.isfinite(result["initial_loss"]) and np.isfinite(result["final_loss"])


def test_synthetic_image_cannot_replace_real_hash(real_context):
    synthetic = PROJECT / "output" / "canvas3d_study" / "source_control_painting.png"
    if not synthetic.exists():
        pytest.skip("previous controlled synthetic fixture is not present")
    with pytest.raises(ValueError, match="hash"):
        load_starry_context(synthetic, SPEC, CURATED)


@pytest.mark.slow
def test_real_multiview_blender_output(real_context):
    pipeline, metadata = real_context
    if not OUTPUT.joinpath("report.json").exists():
        pytest.skip("run the real multiview experiment before inspecting its artifact")
    for frame in metadata["camera_frames"]:
        directory = OUTPUT / "blender" / f"frame_{frame:03d}"
        assert (directory / "scene.blend").is_file()
        assert (directory / "scene.glb").is_file()
        passes = read_blender_passes(directory)
        assert passes["depth"].shape == (304, 384)
        ids = set(np.unique(passes["object_id"])) - {0}
        expected_ids = {obj.object_id for obj in pipeline.scene.objects}
        assert ids and ids.issubset(expected_ids)
        assert np.isfinite(passes["depth"][passes["object_id"] > 0]).all()
        assert passes["source_uv"].shape == (304, 384, 2)


def test_generated_report_is_real_data_and_metrics_complete(real_context):
    if not OUTPUT.joinpath("report.json").exists():
        pytest.skip("a completed real multiview experiment is required")
    report = json.loads((OUTPUT / "report.json").read_text(encoding="utf-8"))
    assert report["provenance"]["is_real_historical_painting"]
    assert report["experiment"] == "real_starry_night_surface_art_multiview"
    assert len(report["rows"]) == 9
    assert report["generation_backend"] == "deterministic_reference_control"
    assert len(report["blender"]) == 3
    assert set(row["variant"] for row in report["rows"]) == {"without_source_uv", "source_uv", "naive_blind_uv"}
    assert {row["frame"] for row in report["rows"]} == {1, 48, 96}
    assert all("source_visible_fraction_of_surface" in row for row in report["rows"])
    optim = report["stroke_optimization"]
    assert optim["final_loss"] < optim["initial_loss"]


def test_editable_presentation_matches_real_evidence(tmp_path):
    if not OUTPUT.joinpath("report.json").exists():
        pytest.skip("a completed real multiview experiment is required")
    pptx = pytest.importorskip("pptx")
    from experiments.create_canvas3d_presentation import build, validate_deck
    presentation = build(PROJECT, destination=tmp_path / "Canvas3D_Technical_Framework.pptx")
    deck = pptx.Presentation(presentation)
    assert len(deck.slides) == 4
    texts = ["\n".join(shape.text for shape in slide.shapes if shape.has_text_frame) for slide in deck.slides]
    assert "Source-visible / disoccluded / never-observed" in texts[0]
    assert "几何与艺术的双表示" in texts[0]
    assert "0.033781" in texts[3] and "0.021006" in texts[3] and "294,099" in texts[3]
    assert sum(slide._element.xml.count('type="triangle"') for slide in deck.slides) >= 8
    report = json.loads((OUTPUT / "report.json").read_text(encoding="utf-8"))
    assert validate_deck(presentation, report)["package_media"] == "valid"
    assert (tmp_path / "Canvas3D_Source_Regions.png").is_file()
    assert not any(shape.left < 0 or shape.top < 0 or shape.left + shape.width > deck.slide_width or shape.top + shape.height > deck.slide_height for slide in deck.slides for shape in slide.shapes)

