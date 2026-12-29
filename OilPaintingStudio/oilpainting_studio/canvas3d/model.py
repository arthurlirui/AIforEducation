"""Geometry and provenance for the Canvas3D geometry--art scene.

The module deliberately accepts externally reconstructed assets rather than
pretending that a particular feed-forward checkpoint is installed.  Meshes
are immutable-by-convention: refinement changes art attributes, not geometry.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

import numpy as np


class GeometrySource(StrEnum):
    FEED_FORWARD = "feed_forward"
    EDITED = "edited"
    ARTIST_AUTHORED = "artist_authored"
    CONTROLLED_SYNTHETIC = "controlled_synthetic"


@dataclass(frozen=True)
class TriangleMesh:
    """One object with optional per-vertex source-image correspondence."""

    object_id: int
    label: str
    vertices: np.ndarray
    faces: np.ndarray
    source: GeometrySource = GeometrySource.ARTIST_AUTHORED
    model_name: str = ""
    source_uv: np.ndarray | None = None
    source_confidence: np.ndarray | None = None

    def __post_init__(self) -> None:
        vertices = np.asarray(self.vertices, dtype=np.float32)
        faces = np.asarray(self.faces, dtype=np.int32)
        if self.object_id <= 0:
            raise ValueError("object_id must be positive; zero is reserved for background")
        if vertices.ndim != 2 or vertices.shape[1] != 3 or len(vertices) < 3:
            raise ValueError("vertices must have shape (N, 3), N >= 3")
        if faces.ndim != 2 or faces.shape[1] != 3:
            raise ValueError("faces must have shape (M, 3)")
        if faces.size and (faces.min() < 0 or faces.max() >= len(vertices)):
            raise ValueError("face index outside vertex array")
        if not np.isfinite(vertices).all():
            raise ValueError("non-finite mesh vertex")
        object.__setattr__(self, "vertices", vertices)
        object.__setattr__(self, "faces", faces)
        if self.source is GeometrySource.FEED_FORWARD and not self.model_name:
            raise ValueError("a real reconstruction model/version must be recorded")
        n = len(vertices)
        uv = np.full((n, 2), -1.0, dtype=np.float32)
        if self.source_uv is not None:
            supplied = np.asarray(self.source_uv, dtype=np.float32)
            if supplied.shape != (n, 2) or not np.isfinite(supplied).all():
                raise ValueError("source_uv must have shape (N, 2)")
            uv = supplied
        confidence = np.zeros(n, dtype=np.float32)
        if self.source_confidence is not None:
            supplied = np.asarray(self.source_confidence, dtype=np.float32)
            if supplied.shape != (n,) or not np.isfinite(supplied).all():
                raise ValueError("source_confidence must have shape (N,)")
            if np.any((supplied < 0) | (supplied > 1)):
                raise ValueError("source confidence must be in [0, 1]")
            confidence = supplied
        object.__setattr__(self, "source_uv", uv)
        object.__setattr__(self, "source_confidence", confidence)

    def with_source_coordinates(self, uv: np.ndarray, confidence: np.ndarray) -> "TriangleMesh":
        return replace(self, source_uv=uv, source_confidence=confidence)

    @property
    def canonical_height(self) -> float:
        return float(np.ptp(self.vertices[:, 1]))

    def metric_scale(self, scene_height: float) -> float:
        """Scale canonical units into scene units; zero-size assets are rejected."""
        canonical = self.canonical_height
        if canonical <= 1e-8 or scene_height <= 0:
            raise ValueError("metric scale requires positive canonical and scene heights")
        return float(scene_height / canonical)


@dataclass(frozen=True)
class SceneSpec:
    """Shared editable geometry consumed by software and Blender renderers."""

    objects: tuple[TriangleMesh, ...]
    units: str = "scene_units"
    coordinate_system: str = "right_handed_world_camera_minus_z"

    def __post_init__(self) -> None:
        if not self.objects:
            raise ValueError("a scene needs at least one object")
        ids = [obj.object_id for obj in self.objects]
        if len(ids) != len(set(ids)):
            raise ValueError("object ids must be unique")

    def replace_object(self, obj: TriangleMesh) -> "SceneSpec":
        return SceneSpec(
            tuple(obj if old.object_id == obj.object_id else old for old in self.objects),
            self.units,
            self.coordinate_system,
        )

    def manifest(self) -> dict:
        return {
            "units": self.units,
            "coordinate_system": self.coordinate_system,
            "objects": [
                {
                    "id": obj.object_id,
                    "label": obj.label,
                    "source": obj.source.value,
                    "model_name": obj.model_name,
                    "vertices": len(obj.vertices),
                    "triangles": len(obj.faces),
                    "anchored_vertices": int((obj.source_confidence >= 0.999).sum()),
                }
                for obj in self.objects
            ],
        }


def pinhole_height_depth(focal_px: float, height_px: float, metric_depth: float) -> float:
    """Recover height under an explicitly calibrated pinhole camera."""
    if focal_px <= 0 or metric_depth <= 0:
        raise ValueError("focal length and metric depth must be positive")
    return float(metric_depth * height_px / focal_px)
