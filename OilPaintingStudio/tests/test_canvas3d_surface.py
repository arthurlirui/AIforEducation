"""Tests for the Canvas3D geometry--art reference implementation.

These tests validate controlled geometry, not feed-forward reconstruction or
video diffusion.  External neural backends have separate integration tests.
"""
from __future__ import annotations

import numpy as np
import pytest

from experiments.canvas3d_controlled import controlled_setup, known_scene, quad
from oilpainting_studio.canvas3d import (
    GeometrySource,
    SceneSpec,
    SourceRegion,
    TriangleMesh,
    extract_art_field,
    mark_source_regions,
    pinhole_height_depth,
    render_gbuffer,
    save_gbuffer,
)
from oilpainting_studio.canvas3d.refinement import (
    optimize_stroke_colors,
    stroke_coherence_loss,
)
from oilpainting_studio.video.mesh2video.camera import Camera


def target_camera(width=96, height=72):
    return Camera.from_fov(width, height, 48, eye=np.array([0.65, 0.1, 3.0]), target=np.zeros(3))


def test_feed_forward_provenance_requires_real_model_name():
    with pytest.raises(ValueError, match="model/version"):
        TriangleMesh(1, "reconstructed", np.zeros((3, 3)), np.array([[0, 1, 2]]), GeometrySource.FEED_FORWARD)


def test_geometry_validation_and_pinhole_scale():
    assert pinhole_height_depth(100, 20, 2) == pytest.approx(0.4)
    mesh = quad(3, "foreground")
    assert mesh.metric_scale(2.0) == pytest.approx(2.0 / mesh.canonical_height)
    with pytest.raises(ValueError, match="face index"):
        TriangleMesh(1, "bad", np.zeros((3, 3)), np.array([[0, 1, 7]]))


def test_orientation_is_axial_and_sensitive_to_stroke_direction():
    x, y = np.meshgrid(np.linspace(0, 1, 64), np.linspace(0, 1, 64))
    vertical = np.repeat((0.5 + 0.45 * np.sin(x * 2 * np.pi))[..., None], 3, axis=2)
    horizontal = np.repeat((0.5 + 0.45 * np.sin(y * 2 * np.pi))[..., None], 3, axis=2)
    tv = extract_art_field(vertical).orientation
    th = extract_art_field(horizontal).orientation
    assert np.median(tv) > 1.2
    assert np.median(th) < 0.3
    a = extract_art_field(horizontal).orientation
    b = extract_art_field(np.flipud(horizontal)).orientation
    diff = np.abs((a - b + np.pi / 2) % np.pi - np.pi / 2)
    assert np.nanmedian(diff) < 0.05


def test_semantic_segment_boundaries_are_not_merged():
    image = np.zeros((48, 48, 3), dtype=np.float32)
    image[:, :16] = 0.8
    semantic = np.zeros((48, 48), dtype=np.int32)
    semantic[:, 16:32] = 1
    field = extract_art_field(image, semantic_mask=semantic, stroke_cell_size=4)
    assert set(field.stroke_id[:, 10]) != set(field.stroke_id[:, 40])


def test_z_buffer_selects_front_object_and_linear_depth():
    pipeline = controlled_setup()
    target = render_gbuffer(pipeline.scene, pipeline.source_camera)
    h, w = target.shape
    center = target.object_id[h // 2, w // 2]
    assert center == 3
    assert np.isfinite(target.depth[target.object_id > 0]).all()
    # A single projected plane gives a linear world-depth interval in the middle.
    inside = target.object_id == 3
    assert 3.0 - 0.45 - 0.02 <= float(np.median(target.depth[inside])) <= 3.0 - 0.45 + 0.02


def test_source_visibility_checks_occluder_not_only_projection():
    pipeline = controlled_setup()
    hidden = next(obj for obj in pipeline.scene.objects if obj.label == "hidden_sign")
    foreground = next(obj for obj in pipeline.scene.objects if obj.label == "foreground")
    assert np.all(foreground.source_confidence == 1)
    assert np.any(hidden.source_confidence == 0), "occluded vertices must not inherit trusted texture"
    assert np.all((hidden.source_uv >= 0) & (hidden.source_uv <= 1)), "hidden UV is kept only for regional inference"


def test_source_regions_distinguish_observed_disoccluded_and_unseen():
    pipeline = controlled_setup()
    target = mark_source_regions(render_gbuffer(pipeline.scene, target_camera()), pipeline.source)
    assert (target.region == SourceRegion.SOURCE_VISIBLE).any()
    assert (target.source_object_id != target.object_id)[target.valid_surface].any()
    assert (target.source_confidence == 0).any()
    assert target.source_object_id.shape == target.object_id.shape


def test_source_view_reconstruction_is_improved_by_surface_details():
    pipeline = controlled_setup()
    before = pipeline.source_view_l1(refined=False)
    after = pipeline.source_view_l1(refined=True)
    assert np.isfinite(before) and before > 0
    assert np.isfinite(after)
    assert after < min(1e-3, before)


def test_detail_never_writes_into_untrusted_regions():
    pipeline = controlled_setup()
    buffer = pipeline.source
    base = np.full((*buffer.shape, 3), 0.4, dtype=np.float32)
    refined = pipeline.render_frame(pipeline.source_camera, base_frame=base, detail_strength=1)
    weight = np.zeros(buffer.shape, dtype=np.float32)
    weight[(buffer.region == SourceRegion.SOURCE_VISIBLE) & (buffer.source_confidence >= 0.999)] = 1
    outside = weight == 0
    assert np.array_equal(refined.base_image[outside], refined.refined_image[outside])
    assert refined.gbuffer.region[outside].max() <= SourceRegion.DISOCCLUDED


def test_sequence_accepts_external_frames_without_claiming_neural_inference():
    pipeline = controlled_setup()
    cameras = [pipeline.source_camera, target_camera()]
    base_marker = np.full((72, 96, 3), 0.3, dtype=np.float32)
    frames = pipeline.render_sequence(cameras, base_stylizer=lambda buf, field, t: base_marker)
    assert len(frames) == 2
    assert all(frame.base_stylizer == "external_generated_frame" for frame in frames)
    assert not pipeline.manifest()["generative_inference_verified"]
    with pytest.raises(ValueError, match="dimensions"):
        pipeline.render_frame(target_camera(), base_frame=base_marker[:12])


def test_anchored_detail_error_improves_on_multi_frame_control():
    pipeline = controlled_setup()
    cameras = [
        Camera.from_fov(96, 72, 48, eye=np.array([dx, 0.1, 3]), target=np.zeros(3))
        for dx in (0.15, 0.35, 0.55)
    ]
    frames = pipeline.render_sequence(cameras)
    baseline = [frame.metrics(pipeline.field)["anchored_detail_error_base"] for frame in frames]
    refined = [frame.metrics(pipeline.field)["anchored_detail_error_refined"] for frame in frames]
    assert np.isfinite(refined).all()
    assert np.mean(refined) < np.mean(baseline)
    assert sum(frame.metrics(pipeline.field)["disoccluded_pixels"] for frame in frames) > 0


def test_spatial_stroke_loss_and_analytic_gradient():
    points = np.array([[0., 0., 0.], [1., 0., 0.]])
    labels = np.array([1, 1])
    colors = np.array([[0.0], [0.3]])
    loss, gradient = stroke_coherence_loss(colors, points, labels)
    assert loss == pytest.approx(0.05 * 0.09)
    numeric = np.zeros_like(colors)
    epsilon = 1e-6
    for i in range(2):
        plus, minus = colors.copy(), colors.copy()
        plus[i, 0] += epsilon
        minus[i, 0] -= epsilon
        lp, _ = stroke_coherence_loss(plus, points, labels)
        lm, _ = stroke_coherence_loss(minus, points, labels)
        numeric[i, 0] = (lp - lm) / (2 * epsilon)
    assert np.allclose(gradient, numeric, atol=1e-5)


def test_inter_stroke_hinge_has_correct_direction():
    points = np.array([[0., 0., 0.], [1., 0., 0.]])
    colors = np.array([[0.0], [0.1]])
    loss, gradient = stroke_coherence_loss(colors, points, np.array([1, 2]), margin=0.05)
    assert loss > 0
    assert gradient[0, 0] > 0
    assert gradient[1, 0] < 0
    plus, minus = colors.copy(), colors.copy()
    plus[0, 0] += 1e-4
    minus[0, 0] -= 1e-4
    lp, _ = stroke_coherence_loss(plus, points, np.array([1, 2]), margin=0.05)
    lm, _ = stroke_coherence_loss(minus, points, np.array([1, 2]), margin=0.05)
    assert (lp - lm) / (2 * 1e-4) > 0


def test_color_optimization_preserves_positions_and_reduces_loss():
    points = np.array([[0., 0., 0.], [1., 0., 0.], [2., 0., 0.], [3., 0., 0.]])
    labels = np.array([1, 1, 2, 2])
    initial = np.array([[0.0], [0.25], [0.8], [0.95]])
    before = initial.copy()
    before_points = points.copy()
    before_loss, _ = stroke_coherence_loss(initial, points, labels, margin=0.0)
    optimized, history = optimize_stroke_colors(initial_colors=initial, positions=points, labels=labels, steps=60, learning_rate=0.2)
    after_loss, _ = stroke_coherence_loss(optimized, points, labels, margin=0.0)
    assert after_loss < before_loss
    assert history[-1] < history[0]
    assert np.array_equal(points, before_points)


def test_old_coordinate_first_optimizer_call_fails_closed():
    points = np.array([[0., 0., 0.], [1., 0., 0.]])
    labels = np.array([1, 1])
    colors = np.array([[0.0], [0.3]])
    with pytest.raises(ValueError, match="colors"):
        optimize_stroke_colors(points, labels, colors, steps=0)


def test_float_gbuffer_round_trip(tmp_path):
    pipeline = controlled_setup()
    path = save_gbuffer(pipeline.source, tmp_path, depth_range=(0, 8))
    data = np.load(path)
    assert data["depth"].dtype == np.float32
    assert np.array_equal(data["source_uv"], pipeline.source.source_uv)
    assert data["object_id"].dtype == np.int32
    assert (tmp_path / "depth.png").exists()
    assert "visualization only" in str(data["metadata"])


def test_same_camera_sequence_is_repeatable():
    pipeline = controlled_setup()
    a = pipeline.render_frame(pipeline.source_camera)
    b = pipeline.render_frame(pipeline.source_camera)
    assert np.array_equal(a.refined_image, b.refined_image)
    assert np.array_equal(a.gbuffer.depth, b.gbuffer.depth)
