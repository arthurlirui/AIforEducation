"""Deterministic controlled scenes used by Canvas3D verification and examples.

This is deliberately not a painting reconstruction result.  It is a known
geometry oracle for testing rasterization, visibility and artistic refinement.
"""
from __future__ import annotations

import numpy as np

from oilpainting_studio.canvas3d.fields import extract_art_field
from oilpainting_studio.canvas3d.model import GeometrySource, SceneSpec, TriangleMesh
from oilpainting_studio.canvas3d.pipeline import Canvas3DPrototype
from oilpainting_studio.video.mesh2video.camera import Camera


def quad(object_id: int, label: str, *, center=(0.0, 0.0, 0.0), width=1.0, height=1.0) -> TriangleMesh:
    cx, cy, z = center
    vertices = np.array([
        [cx - width / 2, cy - height / 2, z],
        [cx + width / 2, cy - height / 2, z],
        [cx + width / 2, cy + height / 2, z],
        [cx - width / 2, cy + height / 2, z],
    ], dtype=np.float32)
    return TriangleMesh(object_id, label, vertices, np.array([[0, 1, 2], [0, 2, 3]]), GeometrySource.CONTROLLED_SYNTHETIC)


def known_scene() -> SceneSpec:
    return SceneSpec((
        quad(1, "background", center=(0, 0, -0.2), width=3.2, height=2.4),
        quad(2, "hidden_sign", center=(0.20, 0.08, 0.20), width=0.50, height=0.64),
        quad(3, "foreground", center=(0.20, 0.08, 0.45), width=0.66, height=0.76),
    ))


def controlled_painting(width: int = 96, height: int = 72) -> np.ndarray:
    x, y = np.meshgrid(np.linspace(0, 1, width), np.linspace(0, 1, height))
    diagonal = y - 0.65 * x
    marks = np.sin(diagonal * (2 * np.pi * 18))
    red = 0.22 + 0.58 * x + 0.08 * marks
    green = 0.15 + 0.45 * (1 - y) + 0.13 * np.sin(x * 2 * np.pi * 3)
    blue = 0.12 + 0.67 * y + 0.09 * np.cos((x + y) * 2 * np.pi * 8)
    return np.clip(np.stack([red, green, blue], axis=-1), 0, 1).astype(np.float32)


def controlled_setup(width: int = 96, height: int = 72, fov: float = 48) -> Canvas3DPrototype:
    camera = Camera.from_fov(width, height, fov, eye=np.array([0, 0, 3.0]), target=np.zeros(3))
    field = extract_art_field((controlled_painting(width, height) * 255).astype(np.uint8),
                             stroke_cell_size=max(3, min(width, height) // 12))
    return Canvas3DPrototype(known_scene(), field, camera)
