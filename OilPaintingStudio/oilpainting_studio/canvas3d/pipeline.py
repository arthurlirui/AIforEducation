"""Executable geometry--art prototype with an explicit generative backend boundary."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

from .fields import ArtField
from .model import SceneSpec
from .rasterize import GBuffer, bind_source_coordinates, mark_source_regions, render_gbuffer
from .refinement import RefinementResult, anchored_detail_error, painting_view_l1, refine_surface_details, sample_image
from ..video.mesh2video.camera import Camera


@dataclass(frozen=True)
class FrameResult:
    gbuffer: GBuffer
    base_image: np.ndarray
    refined_image: np.ndarray
    base_stylizer: str

    def metrics(self, field: ArtField) -> dict[str, float | int]:
        visible = self.gbuffer.valid_surface & np.isfinite(self.gbuffer.depth)
        return {
            "anchored_detail_error_base": anchored_detail_error(self.base_image, field, self.gbuffer),
            "anchored_detail_error_refined": anchored_detail_error(self.refined_image, field, self.gbuffer),
            "source_visible_pixels": int((self.gbuffer.region == 1).sum()),
            "disoccluded_pixels": int((self.gbuffer.region == 2).sum()),
            "unobserved_pixels": int((self.gbuffer.region == 0).sum()),
            "valid_surface_pixels": int(visible.sum()),
            "finite_depth_fraction": float(np.isfinite(self.gbuffer.depth).mean()),
        }


class Canvas3DPrototype:
    """Hold geometry fixed while renderer/style/appearance stages are exercised.

    ``render_sequence`` accepts real generated frames through ``base_stylizer``.
    Its absence selects an explicitly labelled deterministic control backend;
    no Wan/LTX/VACE/TripoSplat inference is claimed by this prototype.
    """

    def __init__(self, scene: SceneSpec, field: ArtField, source_camera: Camera):
        self.field = field
        self.source_camera = source_camera
        self.scene, self.source = bind_source_coordinates(scene, source_camera)
        self.source = mark_source_regions(render_gbuffer(self.scene, source_camera), self.source)

    def _deterministic_base(self, gbuffer: GBuffer) -> np.ndarray:
        """Non-generative control stylizer for unit and ablation experiments."""
        valid = gbuffer.valid_surface & (gbuffer.source_confidence >= 0.999)
        image = sample_image(self.field.low_frequency, gbuffer.source_uv)
        mean_color = self.field.image.mean(axis=(0, 1))
        for object_id in np.unique(gbuffer.object_id):
            if object_id <= 0:
                continue
            if (self.source.object_id == object_id).any():
                color = self.field.image[self.source.object_id == object_id].mean(axis=0)
            else:
                color = mean_color
            missing = (gbuffer.object_id == object_id) & ~valid
            shading = 0.65 + 0.35 * np.clip(gbuffer.normal[..., 2], 0, 1)
            image[missing] = color * shading[missing, None]
        return np.clip(image, 0, 1)

    def render_frame(
        self,
        camera: Camera,
        *,
        base_frame: np.ndarray | None = None,
        detail_strength: float = 1.0,
        disocclusion_strength: float = 0.0,
        base_stylizer: str | None = None,
    ) -> FrameResult:
        buffer = render_gbuffer(self.scene, camera)
        buffer = mark_source_regions(buffer, self.source)
        if base_frame is None:
            base = self._deterministic_base(buffer)
            name = base_stylizer or "deterministic_reference_control"
        else:
            base = np.asarray(base_frame, dtype=np.float32)
            if base.shape != (*buffer.shape, 3):
                raise ValueError("generated base frame and camera image dimensions differ")
            if not np.isfinite(base).all() or base.min() < 0 or base.max() > 1:
                raise ValueError("base frame must be finite RGB in [0, 1]")
            name = base_stylizer or "external_generated_frame"
        refined = refine_surface_details(
            base,
            self.field,
            buffer,
            strength=detail_strength,
            disocclusion_strength=disocclusion_strength,
        )
        return FrameResult(buffer, base, refined.image, name)

    def render_sequence(
        self,
        cameras: list[Camera],
        *,
        base_stylizer: Callable[[GBuffer, ArtField, int], np.ndarray] | None = None,
        detail_strength: float = 1.0,
        disocclusion_strength: float = 0.0,
    ) -> list[FrameResult]:
        frames = []
        for index, camera in enumerate(cameras):
            generated = None if base_stylizer is None else base_stylizer(
                render_gbuffer(self.scene, camera), self.field, index,
            )
            frames.append(self.render_frame(
                camera,
                base_frame=generated,
                detail_strength=detail_strength,
                disocclusion_strength=disocclusion_strength,
            ))
        return frames

    def source_view_l1(self, *, refined: bool = True) -> float:
        frame = self.render_frame(self.source_camera, detail_strength=float(refined))
        image = frame.refined_image if refined else frame.base_image
        return painting_view_l1(image, self.field, frame.gbuffer)

    def manifest(self) -> dict:
        result = self.scene.manifest()
        result.update({
            "base_stylizer": "external_supplied_or_deterministic_reference_control",
            "generative_inference_verified": False,
            "relief_semantics": "apparent_relief_proxy_not_physical_thickness",
            "stroke_semantics": "deterministic_image_mark_superpixels_not_ground_truth_strokes",
        })
        return result
