"""Canvas3D: editable geometry and surface-anchored painterly refinement."""
from .fields import ArtField, extract_art_field
from .model import GeometrySource, SceneSpec, TriangleMesh, pinhole_height_depth
from .pipeline import Canvas3DPrototype, FrameResult
from .backends import ConditionalBackend, probe_comfy_readiness, validate_condition_channels
from .blender_io import export_blender_scene, read_blender_passes
from .rasterize import (
    GBuffer,
    SourceRegion,
    bind_source_coordinates,
    mark_source_regions,
    render_gbuffer,
    save_gbuffer,
)
from .refinement import (
    RefinementResult,
    refine_surface_details,
    sample_image,
    stroke_coherence_loss,
    optimize_stroke_colors,
    painting_view_l1,
    anchored_detail_error,
)

__all__ = [
    "ArtField", "extract_art_field", "GeometrySource", "SceneSpec",
    "TriangleMesh", "pinhole_height_depth", "Canvas3DPrototype", "FrameResult",
    "GBuffer", "SourceRegion", "bind_source_coordinates", "mark_source_regions",
    "render_gbuffer", "save_gbuffer", "RefinementResult", "refine_surface_details",
    "sample_image", "stroke_coherence_loss", "optimize_stroke_colors",
    "painting_view_l1", "anchored_detail_error", "ConditionalBackend",
    "validate_condition_channels", "probe_comfy_readiness",
    "export_blender_scene", "read_blender_passes",
]
