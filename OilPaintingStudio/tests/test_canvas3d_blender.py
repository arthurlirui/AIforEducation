"""The actual Blender G-buffer integration test, not a mocked external call."""
from __future__ import annotations

import shutil

import numpy as np
import pytest

from experiments.canvas3d_controlled import controlled_setup
from oilpainting_studio.canvas3d.blender_io import export_blender_scene, read_blender_passes


@pytest.mark.slow
def test_real_blender_export_and_float_channels(tmp_path):
    if shutil.which("blender") is None:
        pytest.skip("blender is not installed")
    pipeline = controlled_setup()
    manifest = export_blender_scene(pipeline.scene, pipeline.source_camera, tmp_path / "blender")
    assert manifest["artificial_intelligence_inferred_video"] is False
    assert manifest["backend"] == "blender_cycles_cpu"
    assert (tmp_path / "blender" / "scene.blend").is_file()
    assert (tmp_path / "blender" / "scene.glb").is_file()
    passes = read_blender_passes(tmp_path / "blender")
    for name in ("depth", "normal", "source_uv", "source_confidence", "object_id"):
        assert passes[name].shape[:2] == pipeline.source.shape
    ids = set(np.unique(passes["object_id"]))
    assert 1 in ids and 3 in ids
    assert (passes["object_id"][pipeline.source.object_id == 3] == 3).mean() > 0.95
    foreground = passes["object_id"] == 3
    assert np.median(passes["depth"][foreground]) == pytest.approx(3.0 - 0.45, abs=0.02)
    assert np.max(np.abs(passes["source_uv"][foreground] - pipeline.source.source_uv[foreground])) < 0.03
    assert np.median(passes["source_confidence"][foreground]) == pytest.approx(1.0)
    assert np.median(passes["normal"][foreground][:, 2]) > 0.9
    assert np.median(passes["depth"][foreground] - pipeline.source.depth[foreground]) == pytest.approx(0, abs=0.02)
