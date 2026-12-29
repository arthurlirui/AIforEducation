"""Actual Blender export for Canvas3D; no online or model inference is involved."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess

import numpy as np

from .model import SceneSpec
from ..video.mesh2video.camera import Camera


def blender_path() -> str:
    executable = shutil.which("blender")
    if not executable:
        raise FileNotFoundError("Blender is required for the real G-buffer backend")
    return executable


def _camera_payload(camera: Camera) -> dict:
    return {
        "width": camera.width,
        "height": camera.height,
        "f_x": camera.f_x,
        "f_y": camera.f_y,
        "c_x": camera.c_x,
        "c_y": camera.c_y,
        "world_to_camera_rotation": camera.view_matrix()[:3, :3].tolist(),
        "eye": camera.eye.tolist(),
        "target": camera.target.tolist(),
        "up": camera.up.tolist(),
        "near": camera.near,
        "far": camera.far,
    }


def export_blender_scene(scene: SceneSpec, camera: Camera, output_directory: str | Path, *, executable: str | None = None, timeout: int = 180) -> dict:
    """Export a real .blend/.glb and three floating-point auxiliary passes.

    The Python executed by Blender is part of this package and consumes only
    the supplied SceneSpec JSON.  Console output is retained for provenance.
    """
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=True)
    payload = {
        "objects": [{
            "id": obj.object_id,
            "label": obj.label,
            "source": obj.source.value,
            "model_name": obj.model_name,
            "vertices": obj.vertices.tolist(),
            "faces": obj.faces.tolist(),
            "source_uv": obj.source_uv.tolist(),
            "source_confidence": obj.source_confidence.tolist(),
        } for obj in scene.objects],
        "camera": _camera_payload(camera),
        "units": scene.units,
        "coordinate_system": scene.coordinate_system,
        "output": str(output.resolve()),
    }
    payload_path = output / "scene_spec.json"
    payload_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    script = Path(__file__).with_name("_blender_export.py")
    command = [executable or blender_path(), "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--", str(payload_path)]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    (output / "blender_stdout.log").write_text(completed.stdout, encoding="utf-8")
    (output / "blender_stderr.log").write_text(completed.stderr, encoding="utf-8")
    if completed.returncode != 0:
        raise RuntimeError(f"Blender failed with exit code {completed.returncode}; see {output / 'blender_stderr.log'}")
    manifest_path = output / "blender_manifest.json"
    if not manifest_path.exists():
        raise RuntimeError("Blender did not produce its render manifest")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def read_blender_passes(output_directory: str | Path) -> dict[str, np.ndarray]:
    """Read Blender's native EXR channels, undoing PNG-only display encoding."""
    os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
    import cv2

    root = Path(output_directory)

    def read(name: str) -> np.ndarray:
        value = cv2.imread(str(root / name), cv2.IMREAD_UNCHANGED)
        if value is None:
            raise FileNotFoundError(f"cannot read Blender pass: {root / name}")
        return np.asarray(value[..., :3][..., ::-1], dtype=np.float32)

    anchor = read("source_uv.exr")
    linear_depth = read("depth.exr")[..., 0]
    return {
        "depth": np.where(linear_depth > 0, linear_depth, np.inf),
        "normal": read("normal.exr") * 2 - 1,
        "source_uv": anchor[..., :2],
        "source_confidence": anchor[..., 2],
        "object_id": np.rint(read("object_id.exr")[..., 0] * 255).astype(np.int32),
    }
