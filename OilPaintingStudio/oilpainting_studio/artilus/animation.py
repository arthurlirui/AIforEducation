"""Opt-in, curated Artilus mesh animation routes using mesh2video."""
from __future__ import annotations

import asyncio
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import numpy as np

from ..common.comfy.client import ComfyClient
from ..common.comfy.workflows import load_template
from ..common.config import PROJECT_ROOT, Settings
from .blender import output_root
from .errors import ArtilusConfigurationError, ArtilusProviderError
from .planner import CURATED_PAINTINGS
from .schemas import AnimationRequest

_ALLOWED_COMFY_HOSTS = {"127.0.0.1", "localhost", "::1"}
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnimationResult:
    path: Path
    route: str
    detail: str


def _curated_mesh(settings: Settings) -> Path:
    configured = settings.artilus_curated_gltf.strip()
    if not configured:
        raise ArtilusConfigurationError(
            "Artilus animation is not configured; set ARTILUS_CURATED_GLTF to an existing local GLB/GLTF"
        )
    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path = path.resolve()
    if path.suffix.lower() not in {".glb", ".gltf"} or not path.is_file():
        raise ArtilusConfigurationError("ARTILUS_CURATED_GLTF must identify an existing .glb or .gltf file")
    if path.stat().st_size > 256 * 1024 * 1024:
        raise ArtilusConfigurationError("ARTILUS_CURATED_GLTF exceeds the 256 MiB local asset limit")
    return path


def _validate_comfy_target(settings: Settings) -> None:
    if settings.comfy_host.strip() not in _ALLOWED_COMFY_HOSTS:
        raise ArtilusConfigurationError("Artilus animation only supports a loopback ComfyUI host")
    if not 1 <= settings.comfy_port <= 65535:
        raise ArtilusConfigurationError("COMFY_PORT is invalid")


async def _available_strings(value) -> set[str]:
    strings: set[str] = set()

    def walk(item) -> None:
        if isinstance(item, str):
            strings.add(item)
        elif isinstance(item, dict):
            for child in item.values():
                walk(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                walk(child)

    walk(value)
    return strings


async def verify_comfy_prerequisites(pipeline) -> None:
    """Verify loopback health, required node classes, and declared model names."""
    client = ComfyClient(pipeline.cfg.base_url, concurrency=1)
    try:
        healthy, _ = await client.health()
        if not healthy:
            raise ArtilusConfigurationError("configured loopback ComfyUI is not reachable")
        cfg = pipeline.cfg
        workflows_dir = Path(cfg.workflows_dir) if cfg.workflows_dir else None
        workflow = load_template(cfg.workflow_name(), workflows_dir)
        node_classes = {
            node.get("class_type")
            for key, node in workflow.items()
            if not key.startswith("_") and isinstance(node, dict)
        }
        object_info = await client.object_info()
        missing_nodes = sorted(name for name in node_classes if name and name not in object_info)
        if missing_nodes:
            raise ArtilusConfigurationError(
                "ComfyUI is missing required node classes: " + ", ".join(missing_nodes)
            )
        model_fields = {"model_name", "ckpt_name", "clip_name", "vae_name", "lora_name"}
        requirements = sorted({
            str(value)
            for node in workflow.values()
            if isinstance(node, dict)
            for field, value in node.get("inputs", {}).items()
            if field in model_fields and isinstance(value, str) and value
        })
        strings = await _available_strings(object_info)
        missing_models = [name for name in requirements if name not in strings]
        if missing_models:
            raise ArtilusConfigurationError(
                "ComfyUI is missing required model files: " + ", ".join(missing_models)
            )
    finally:
        await client.aclose()


def _load_normalized_mesh(path: Path):
    try:
        import trimesh
    except ImportError as exc:
        raise ArtilusConfigurationError(
            "Artilus animation requires the existing mesh2video dependencies (trimesh, imageio)"
        ) from exc
    mesh = trimesh.load(str(path), force="mesh")
    if not hasattr(mesh, "vertices") or not len(mesh.vertices):
        raise ArtilusConfigurationError("ARTILUS_CURATED_GLTF does not contain a usable mesh")
    vertices = np.asarray(mesh.vertices)
    vertices = vertices - vertices.mean(axis=0)
    radius = np.linalg.norm(vertices, axis=1).max()
    if radius > 1e-6:
        mesh.vertices = vertices / radius
    return mesh


def _pipeline_config(settings: Settings, route: str, job: Path):
    from ..video.mesh2video.pipeline import Mesh2VideoConfig

    guide_only = route == "render-only"
    return Mesh2VideoConfig(
        comfy_host=settings.comfy_host,
        comfy_port=settings.comfy_port,
        concurrency=1,
        backend="wan" if route == "wan" else "ltx",
        workflows_dir=str(settings.workflows_dir),
        num_frames=9 if guide_only else 49,
        width=256 if guide_only else 832,
        height=192 if guide_only else 480,
        fps=12 if guide_only else 24,
        seed=42,
        style_image=str(CURATED_PAINTINGS["starry-night"]),
        positive_prompt="oil painting, swirling impasto sky, a quiet village, cinematic depth",
        work_dir=str(job),
        output_filename_prefix=f"artilus_{route}",
    )


def _write_render_only_guide(pipeline, driver, cameras, job: Path) -> Path:
    from ..video.mesh2video.renderer import RenderPass, WhiteMeshRenderer

    renderer = WhiteMeshRenderer(width=pipeline.cfg.width, height=pipeline.cfg.height)
    rendered = renderer.render_sequence(driver.frames(), cameras, passes=(RenderPass.CLAY,))
    frames = rendered[RenderPass.CLAY]
    guide = job / "guide.mp4"
    pipeline._write_mp4(frames, guide, pipeline.cfg.fps)
    return guide


def _check_mp4(path: Path) -> None:
    try:
        with path.open("rb") as handle:
            header = handle.read(16)
    except OSError as exc:
        raise ArtilusProviderError("animation did not produce a readable video") from exc
    if len(header) < 12 or header[4:8] != b"ftyp":
        raise ArtilusProviderError("animation did not produce a valid MP4 container")


def _run_animation_sync(request: AnimationRequest, settings: Settings, gpu_lock, job: Path) -> AnimationResult:
    from ..video.mesh2video.animation import StaticDriver
    from ..video.mesh2video.camera import orbit_camera
    from ..video.mesh2video.pipeline import Mesh2VideoPipeline

    with gpu_lock:
        route = request.route
        mesh_path = _curated_mesh(settings)
        mesh = _load_normalized_mesh(mesh_path)
        cfg = _pipeline_config(settings, route, job)
        cameras = orbit_camera(
            target=np.zeros(3),
            radius=2.5,
            num_frames=cfg.num_frames,
            width=cfg.width,
            height=cfg.height,
            height_offset=0.5,
            num_turns=0.35,
        )
        driver = StaticDriver(mesh=mesh, num_frames=cfg.num_frames)
        pipeline = Mesh2VideoPipeline(cfg)
        try:
            if route == "render-only":
                guide = _write_render_only_guide(pipeline, driver, cameras, job)
                _check_mp4(guide)
                return AnimationResult(
                    path=guide,
                    route=route,
                    detail="render-only guide video; no ComfyUI or AI stylization was used",
                )

            _validate_comfy_target(settings)
            asyncio.run(verify_comfy_prerequisites(pipeline))
            result = asyncio.run(pipeline.run(driver, cameras))
            relative_output = (job / "out").resolve()
            produced = Path(result["video"]).resolve()
            if not produced.is_relative_to(relative_output) or produced.suffix.lower() != ".mp4":
                raise ArtilusProviderError("ComfyUI did not produce an MP4 inside the local job")
            animation = job / "animation.mp4"
            shutil.copyfile(produced, animation)
            _check_mp4(animation)
            return AnimationResult(
                path=animation,
                route=route,
                detail=f"genuine ComfyUI-generated video using the selected {route} mesh2video route",
            )
        except (ArtilusConfigurationError, ArtilusProviderError):
            raise
        except Exception as exc:
            logger.exception("Artilus %s animation route failed", route)
            raise ArtilusProviderError(f"selected {route} animation route failed") from exc
        finally:
            # Upload/render failures may happen before pipeline.run's own cleanup.
            try:
                asyncio.run(pipeline._client.aclose())
            except Exception:
                pass


async def generate_animation(request: AnimationRequest, settings: Settings, gpu_lock) -> AnimationResult:
    if not settings.artilus_allow_video:
        raise ArtilusConfigurationError(
            "Artilus animation is disabled; explicitly set ARTILUS_ALLOW_VIDEO=1 after prerequisite review"
        )
    _curated_mesh(settings)
    if request.route != "render-only":
        _validate_comfy_target(settings)
    root = output_root(settings)
    job_id = str(uuid4())
    job = root / job_id
    try:
        job.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        raise ArtilusProviderError("could not create the local animation job directory") from exc
    return await asyncio.to_thread(_run_animation_sync, request, settings, gpu_lock, job)
