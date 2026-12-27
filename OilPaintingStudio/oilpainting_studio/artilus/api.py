"""Artilus live-generation routes for desktop and normal GUI FastAPI apps."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..common.config import Settings, load_settings
from ..common.llm_client import LLMClient
from .animation import generate_animation
from .blender import output_root, validate_job_artifact
from .errors import ArtilusConfigurationError, ArtilusProviderError, ImageValidationError
from .planner import generate_scene_plan, require_llm_settings
from .schemas import AnimationRequest, ScenePlanRequest, ScenePlanResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/artilus", tags=["Artilus"])


def get_artilus_settings() -> Settings:
    """Load current env/settings on each request so opt-ins cannot go stale."""
    return load_settings()


def get_llm_client(settings: Settings = Depends(get_artilus_settings)) -> LLMClient:
    try:
        return require_llm_settings(settings)
    except ArtilusConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def get_gpu_lock():
    # Resolve lazily to avoid a server/artilus import cycle. Desktop and GUI share
    # this exact queue lock, so Artilus video jobs serialize with existing GPU jobs.
    from ..gui.server import task_queue

    return task_queue.gpu_lock


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ArtilusConfigurationError):
        return HTTPException(status_code=503, detail=str(exc))
    if isinstance(exc, ImageValidationError):
        return HTTPException(status_code=400, detail=str(exc))
    # Provider messages are deliberately generic and contain no raw model output,
    # upstream response body, endpoint, credentials, or base64 image data.
    return HTTPException(status_code=502, detail=str(exc))


@router.post("/scene-plans", response_model=ScenePlanResponse)
async def create_scene_plan(
    request: ScenePlanRequest,
    settings: Settings = Depends(get_artilus_settings),
    llm: LLMClient = Depends(get_llm_client),
):
    try:
        return await generate_scene_plan(request, settings, llm)
    except (ArtilusConfigurationError, ArtilusProviderError, ImageValidationError) as exc:
        raise _http_error(exc) from exc
    finally:
        close = getattr(llm, "aclose", None)
        if close is not None:
            await close()


@router.get("/artifacts/{job_id}/{filename}")
def download_artifact(job_id: str, filename: str, settings: Settings = Depends(get_artilus_settings)):
    try:
        path = validate_job_artifact(output_root(settings), job_id, filename)
    except (FileNotFoundError, OSError) as exc:
        raise HTTPException(status_code=404, detail="artifact not found") from exc
    media_type = "model/gltf-binary" if filename == "scene.glb" else "video/mp4"
    return FileResponse(path, media_type=media_type, filename=filename)


@router.post("/animations")
async def create_animation(
    request: AnimationRequest,
    settings: Settings = Depends(get_artilus_settings),
    gpu_lock=Depends(get_gpu_lock),
):
    try:
        result = await generate_animation(request, settings, gpu_lock)
        validated_path = validate_job_artifact(
            output_root(settings), result.path.parent.name, result.path.name
        )
    except (ArtilusConfigurationError, ArtilusProviderError) as exc:
        raise _http_error(exc) from exc
    except (FileNotFoundError, OSError) as exc:
        raise HTTPException(status_code=502, detail="animation output failed local artifact validation") from exc
    return FileResponse(
        validated_path,
        media_type="video/mp4",
        filename=result.path.name,
        headers={
            "X-Artilus-Route": result.route,
            "X-Artilus-Result": result.detail,
        },
    )
