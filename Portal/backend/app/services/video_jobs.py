"""图生视频任务编排: 输入图校验落盘、任务持久化、提交与轮询调度。

每个任务一个 JSON + 输入图 + 成品视频, 全部落在 config.video_out_dir()。
前端创建任务后轮询 GET /api/video/jobs/{id}; 该接口按需调用引擎 poll 一次并
在成功时把视频下载到本地, 因此服务重启/浏览器刷新都不会丢失进度。
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .. import config
from ..schemas import VideoGenerateRequest
from .video_providers import ProviderError, provider_for

logger = logging.getLogger(__name__)

_JOB_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_DATA_URL_RE = re.compile(
    r"^data:image/(png|jpeg|jpg|webp);base64,(.+)$", re.IGNORECASE | re.DOTALL
)
_MIME_BY_FMT = {
    "png": "image/png",
    "jpeg": "image/jpeg",
    "jpg": "image/jpeg",
    "webp": "image/webp",
}
_EXT_BY_FMT = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "webp": "webp"}
_INPUT_EXTS = (".png", ".jpg", ".jpeg", ".webp")
_VIDEO_EXTS = (".mp4", ".webm", ".mov", ".gif")
_MAX_IMAGE_BYTES = 30 * 1024 * 1024
_TERMINAL = ("succeeded", "failed")

# job_id -> (event loop, lock); 按事件循环隔离, 避免 TestClient 多实例跨 loop 复用
_locks: dict[str, tuple[asyncio.AbstractEventLoop, asyncio.Lock]] = {}


class VideoError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_ts(value: object) -> float:
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except Exception:
        return time.time()


def _elapsed(job: dict) -> float:
    return max(0.0, time.time() - _parse_ts(job.get("created_at")))


def _out_dir() -> Path:
    directory = config.video_out_dir()
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _job_path(job_id: str) -> Path | None:
    if not _JOB_ID_RE.match(job_id):
        return None
    return _out_dir() / f"{job_id}.json"


def _write_job(job: dict) -> None:
    path = _out_dir() / f"{job['id']}.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _read_job(job_id: str) -> dict | None:
    path = _job_path(job_id)
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _lock_for(job_id: str) -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    entry = _locks.get(job_id)
    if entry is None or entry[0] is not loop:
        entry = (loop, asyncio.Lock())
        _locks[job_id] = entry
    return entry[1]


def _decode_image(data_url: str) -> tuple[bytes, str, str]:
    """解析 data URL, 返回 (bytes, mime, ext)。仅接受 png/jpeg/webp。"""
    if not isinstance(data_url, str):
        raise VideoError("Image must be a data URL.")
    match = _DATA_URL_RE.match(data_url.strip())
    if not match:
        raise VideoError("Image must be a PNG, JPEG or WebP data URL (data:image/...;base64,...).")
    fmt = match.group(1).lower()
    b64 = re.sub(r"\s+", "", match.group(2))
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise VideoError("Image data is not valid base64.")
    if not raw:
        raise VideoError("Image data is empty.")
    if len(raw) > _MAX_IMAGE_BYTES:
        raise VideoError("Image is larger than 30 MB.")
    return raw, _MIME_BY_FMT[fmt], _EXT_BY_FMT[fmt]


async def list_providers() -> list[dict]:
    """并行探测两个引擎的可用性; 单个探测异常不影响另一个。"""
    ids = ("seedance", "comfyui")

    async def safe_info(pid: str) -> dict:
        try:
            return await provider_for(pid).info()
        except Exception as e:
            logger.warning("Provider info failed (%s): %s", pid, e)
            return _offline_info(pid, str(e))

    return list(await asyncio.gather(*(safe_info(pid) for pid in ids)))


def _offline_info(provider_id: str, reason: str = "") -> dict:
    """引擎构造失败时的最小信息 (与 VideoProviderInfo 字段一致)。"""
    if provider_id == "seedance":
        spec = {
            "id": "seedance",
            "kind": "online",
            "label": "Seedance · Volcengine Ark",
            "models": [{"id": mid, "label": label} for mid, label in config.seedance_models()],
            "default_model": config.seedance_model(),
            "ratios": ["adaptive", "16:9", "9:16", "1:1", "4:3", "3:4"],
            "default_ratio": "adaptive",
            "resolutions": ["480p", "720p", "1080p"],
            "default_resolution": "720p",
            "durations": [4, 5, 6, 8, 10],
            "default_duration": 5,
        }
    else:
        spec = {
            "id": "comfyui",
            "kind": "local",
            "label": "ComfyUI · local",
            "models": [{"id": config.comfyui_model(), "label": config.comfyui_model()}],
            "default_model": config.comfyui_model(),
            "ratios": ["16:9", "9:16", "1:1", "4:3", "3:4"],
            "default_ratio": "16:9",
            "resolutions": ["480p", "720p"],
            "default_resolution": "480p",
            "durations": [2, 3, 4, 5],
            "default_duration": 3,
        }
    return {"available": False, "reason": reason or "Engine is unavailable.", **spec}


async def create_job(req: VideoGenerateRequest) -> dict:
    """校验输入、落盘输入图、创建任务并提交给引擎。"""
    try:
        provider = provider_for(req.provider)
    except ProviderError as e:
        raise VideoError(str(e), 400)

    spec = provider.spec
    ok, reason = await provider.check_available()
    if not ok:
        raise VideoError(reason or f"{spec.label} is not available.", 503)

    image, mime, ext = _decode_image(req.image)
    prompt = (req.prompt or "").strip()
    if len(prompt) > 1000:
        raise VideoError("Prompt is too long (max 1000 characters).")

    model = (req.model or spec.default_model).strip()
    allowed_models = {m["id"] for m in spec.models}
    if model not in allowed_models:
        raise VideoError(
            f"Model '{model}' is not offered by {spec.label}. "
            f"Choose one of: {', '.join(sorted(allowed_models))}."
        )

    ratio = req.ratio or spec.default_ratio
    if ratio not in spec.ratios:
        raise VideoError(f"Ratio '{ratio}' is not supported by {spec.label}. Choose one of: {', '.join(spec.ratios)}.")

    resolution = req.resolution or spec.default_resolution
    if resolution not in spec.resolutions:
        raise VideoError(
            f"Resolution '{resolution}' is not supported by {spec.label}. "
            f"Choose one of: {', '.join(spec.resolutions)}."
        )

    duration = req.duration or spec.default_duration
    if duration not in spec.durations:
        raise VideoError(
            f"Duration '{duration}s' is not supported by {spec.label}. "
            f"Choose one of: {', '.join(str(d) for d in spec.durations)}."
        )

    job_id = uuid.uuid4().hex
    now = _now()
    job: dict = {
        "id": job_id,
        "provider": req.provider,
        "model": model,
        "prompt": prompt,
        "duration": int(duration),
        "ratio": ratio,
        "resolution": resolution,
        "status": "queued",
        "video_url": None,
        "input_url": f"/api/video/jobs/{job_id}/input",
        "error": None,
        "provider_task_id": None,
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
    }
    (_out_dir() / f"{job_id}.input.{ext}").write_bytes(image)
    _write_job(job)

    try:
        task_id = await provider.submit(
            job_id,
            prompt,
            image,
            mime,
            {"model": model, "ratio": ratio, "resolution": resolution, "duration": int(duration)},
        )
    except Exception as e:
        message = str(e) if isinstance(e, ProviderError) else f"Could not submit to {spec.label}: {e}"
        job.update(
            status="failed",
            error=message,
            updated_at=_now(),
            completed_at=_now(),
        )
        _write_job(job)
        logger.warning("video submit failed job=%s provider=%s: %s", job_id, req.provider, e)
        return job

    job.update(status="running", provider_task_id=str(task_id), updated_at=_now())
    _write_job(job)
    logger.info("video job submitted id=%s provider=%s task=%s", job_id, req.provider, task_id)
    return job


async def refresh_job(job_id: str) -> dict | None:
    """读取任务并按需向引擎轮询一次; 成功即下载视频落盘。"""
    if not _JOB_ID_RE.match(job_id):
        return None
    if not (_out_dir() / f"{job_id}.json").is_file():
        return None

    async with _lock_for(job_id):
        job = _read_job(job_id)
        if job is None:
            return None
        if job.get("status") in _TERMINAL:
            return job

        task_id = job.get("provider_task_id")
        if not task_id:
            # 进程在提交返回前退出: 没有远端 task 可查, 超时后明确标记失败
            if time.time() - _parse_ts(job.get("created_at")) > 120:
                job.update(
                    status="failed",
                    error="Submission was interrupted before a provider task was created.",
                    updated_at=_now(),
                    completed_at=_now(),
                )
                _write_job(job)
            return job

        try:
            provider = provider_for(str(job.get("provider")))
            result = await provider.poll(str(task_id))
        except ProviderError as e:
            # 引擎明确的拒绝/任务失效 (4xx 等) → 任务失败
            job.update(status="failed", error=str(e), updated_at=_now(), completed_at=_now())
            _write_job(job)
            return job
        except Exception as e:
            # 网络抖动等暂态错误: 保持 running, 超时后再判失败
            logger.warning("video poll transient error job=%s: %s", job_id, e)
            if _elapsed(job) > config.video_timeout():
                job.update(
                    status="failed",
                    error=f"Generation timed out after {int(config.video_timeout())}s.",
                    updated_at=_now(),
                    completed_at=_now(),
                )
                _write_job(job)
            return job

        if result.status == "running":
            if _elapsed(job) > config.video_timeout():
                job.update(
                    status="failed",
                    error=(
                        f"Generation timed out after {int(config.video_timeout())}s; "
                        "the engine may still be running."
                    ),
                    updated_at=_now(),
                    completed_at=_now(),
                )
                _write_job(job)
            return job

        if result.status == "failed":
            job.update(
                status="failed",
                error=result.error or "Generation failed.",
                updated_at=_now(),
                completed_at=_now(),
            )
            _write_job(job)
            return job

        if not result.video:
            job.update(
                status="failed",
                error="Engine reported success but returned no video.",
                updated_at=_now(),
                completed_at=_now(),
            )
            _write_job(job)
            return job

        video_ext = result.video_ext if result.video_ext in _VIDEO_EXTS else ".mp4"
        (_out_dir() / f"{job_id}{video_ext}").write_bytes(result.video)
        job.update(
            status="succeeded",
            video_url=f"/api/video/jobs/{job_id}/video",
            error=None,
            updated_at=_now(),
            completed_at=_now(),
        )
        _write_job(job)
        logger.info("video job succeeded id=%s bytes=%d", job_id, len(result.video))
        return job


def list_jobs(limit: int = 12) -> list[dict]:
    """最近任务列表 (按创建时间倒序), 不主动触发引擎轮询。"""
    out_dir = _out_dir()
    jobs: list[dict] = []
    for path in out_dir.glob("*.json"):
        if not _JOB_ID_RE.match(path.stem):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict):
            jobs.append(data)
    jobs.sort(key=lambda j: str(j.get("created_at") or ""), reverse=True)
    clamped = max(1, min(int(limit), 50))
    return jobs[:clamped]


def video_path(job_id: str) -> Path | None:
    if not _JOB_ID_RE.match(job_id):
        return None
    out_dir = _out_dir()
    for ext in _VIDEO_EXTS:
        path = out_dir / f"{job_id}{ext}"
        if path.is_file():
            return path
    return None


def input_path(job_id: str) -> Path | None:
    if not _JOB_ID_RE.match(job_id):
        return None
    out_dir = _out_dir()
    for ext in _INPUT_EXTS:
        path = out_dir / f"{job_id}.input{ext}"
        if path.is_file():
            return path
    return None


def media_type_for(path: Path) -> str:
    return {
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".gif": "image/gif",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "application/octet-stream")
