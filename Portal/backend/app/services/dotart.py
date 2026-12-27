"""波点生成任务服务: DotArtKit 懒加载、能力探测、图片校验与同步生成落盘。

与图生视频的 video_jobs 同一套约定: 每个任务一个 JSON + 输入图 + 成品 PNG,
全部落在 config.dotart_out_dir(), 服务重启后历史仍可列出。
区别在于生成是同步的 (纯 numpy 流派秒级, kusama_depth 分钟级), 路由层用
asyncio.to_thread 包住本模块, 事件循环不被阻塞。

DotArtKit 是仓库根下的兄弟目录, 平台启动不依赖它 —— 只有第一次调用
/api/dotart/* 时才尝试 import (缺依赖时以清晰 reason 优雅降级, 对齐
AlgoHub adapters/dotartkit.py 的懒加载策略)。
"""
from __future__ import annotations

import base64
import binascii
import importlib
import importlib.util
import io
import json
import logging
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .. import config
from ..schemas import DotArtGenerateRequest

logger = logging.getLogger(__name__)

_JOB_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_DATA_URL_RE = re.compile(
    r"^data:image/(png|jpeg|jpg|webp);base64,(.+)$", re.IGNORECASE | re.DOTALL
)
_MAX_IMAGE_BYTES = 30 * 1024 * 1024
_MAX_LONG_EDGE = 2048  # 输入图长边上限 (保护 CPU 流派的耗时与内存)

# 草间双色板 (与 DotArtKit ops/color.KUSAMA_PALETTES 键一致, 稳定契约)
PALETTES = (
    "black_red", "yellow_black", "white_red", "red_white",
    "magenta_black", "yellow_red", "magenta_cyan", "red_yellow",
)

#: 各模式可透传参数白名单: 键 -> 规格 (越界截断, 未知键 400)
_MODE_OPTIONS: dict[str, dict] = {
    "seurat": {
        "dot_spacing": ("int", 2, 24),
        "dot_ratio": ("float", 0.2, 0.95),
        "seed": ("int", 0, 2**31 - 1),
    },
    "benday": {
        "spacing": ("int", 4, 40),
        "angle_deg": ("float", 0.0, 90.0),
        "seed": ("int", 0, 2**31 - 1),
    },
    "warp": {
        "spacing": ("int", 6, 40),
        "bulge_strength": ("float", 0.2, 2.0),
        "seed": ("int", 0, 2**31 - 1),
    },
    "stipple": {
        "n_dots": ("int", 500, 20000),
        "density_gamma": ("float", 0.5, 4.0),
        "invert": ("bool",),
        "seed": ("int", 0, 2**31 - 1),
    },
    "vogel": {
        "n_dots": ("int", 200, 8000),
        "radius_power": ("float", 0.3, 0.7),
        "seed": ("int", 0, 2**31 - 1),
    },
    "kusama_basic": {
        "palette": ("palette",),
        "n_points": ("int", 1000, 60000),
        "r_max": ("float", 2.0, 20.0),
        "gamma": ("float", 0.5, 3.0),
        "seed": ("int", 0, 2**31 - 1),
    },
    "kusama_depth": {
        "palette": ("palette",),
        "n_points": ("int", 2000, 40000),
        "r_max": ("float", 4.0, 30.0),
        "alpha": ("float", 0.5, 3.0),
        "sigma": ("float", 0.05, 0.5),
        "semantic_aware": ("bool",),
    },
}


class DotArtError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ---------------------------------------------------------------------------
# DotArtKit 懒加载 (测试可 monkeypatch _import_dotartkit / _decode_image)
# ---------------------------------------------------------------------------

_dotartkit: object | None = None
_import_error: str = ""


def _import_dotartkit():
    """import dotartkit (兄弟目录); 失败抛 DotArtError, 结果缓存。"""
    global _dotartkit, _import_error
    if _dotartkit is not None:
        return _dotartkit
    if _import_error:
        raise DotArtError(_import_error, 503)

    root = config.dotartkit_dir()
    if not (root / "dotartkit").is_dir():
        _import_error = f"DotArtKit not found at {root} (set PORTAL_DOTARTKIT_PATH)"
        raise DotArtError(_import_error, 503)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        _dotartkit = importlib.import_module("dotartkit")
    except Exception as e:  # 缺 numpy/PIL/cv2 等
        _import_error = f"DotArtKit import failed: {e.__class__.__name__}: {e}"
        raise DotArtError(_import_error, 503)
    return _dotartkit


def _depth_ready() -> tuple[bool, str]:
    """kusama_depth 可用性: ultralytics 可 import + 两份 YOLO26 权重在位。"""
    if importlib.util.find_spec("ultralytics") is None:
        return False, "ultralytics not installed (conda activate polkadot-art)"
    root = config.dotartkit_dir()
    missing = [
        n for n in ("models/yolo26x-depth.pt", "models/yolo26x-sem.pt")
        if not (root / n).is_file()
    ]
    if missing:
        return False, "missing YOLO26 weights: " + ", ".join(missing)
    return True, ""


def _dotart_api():
    """dotartkit.api 视图 (经由懒加载; 测试可 monkeypatch 本函数)。"""
    _import_dotartkit()
    return importlib.import_module("dotartkit.api")


def status() -> dict:
    """能力探测: 包可用性 + 各模式可用性 + 双色板列表。"""
    try:
        api = _dotart_api()
    except DotArtError as e:
        return {"available": False, "reason": e.message, "modes": [],
                "palettes": list(PALETTES)}
    depth_ok, depth_reason = _depth_ready()
    modes = []
    for mode in ("seurat", "benday", "warp", "stipple", "vogel",
                 "kusama_basic", "kusama_depth"):
        info = api.mode_info(mode)
        if mode == "kusama_depth":
            ok, reason = depth_ok, depth_reason
        else:
            ok, reason = True, ""
        modes.append({
            "id": mode,
            "name": info.get("desc", mode).split(":")[0],
            "desc": info.get("desc", ""),
            "deps": info.get("deps", []),
            "available": ok,
            "reason": reason,
        })
    return {"available": True, "reason": "", "modes": modes,
            "palettes": list(PALETTES)}


# ---------------------------------------------------------------------------
# 输入解析与参数白名单
# ---------------------------------------------------------------------------

def _decode_image(data_url: str):
    """解析 data URL → PIL RGB Image (长边截断到 2048)。测试可替换。"""
    if not isinstance(data_url, str):
        raise DotArtError("Image must be a data URL.")
    match = _DATA_URL_RE.match(data_url.strip())
    if not match:
        raise DotArtError(
            "Image must be a PNG, JPEG or WebP data URL (data:image/...;base64,...).")
    b64 = re.sub(r"\s+", "", match.group(2))
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise DotArtError("Image data is not valid base64.")
    if not raw:
        raise DotArtError("Image data is empty.")
    if len(raw) > _MAX_IMAGE_BYTES:
        raise DotArtError("Image is larger than 30 MB.", 413)
    try:
        from PIL import Image
    except ImportError as e:
        raise DotArtError(f"Pillow not installed: {e}", 503)
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        raise DotArtError("Could not read that image.")
    w, h = img.size
    edge = max(w, h)
    if edge > _MAX_LONG_EDGE:
        scale = _MAX_LONG_EDGE / edge
        img = img.resize((max(1, round(w * scale)), max(1, round(h * scale))))
    return img


def _parse_options(mode: str, options: dict) -> dict:
    """按白名单把 options 转成 generate kwargs (越界截断, 未知键拒绝)。"""
    if mode not in _MODE_OPTIONS:
        raise DotArtError(f"Unknown mode {mode!r}.")
    if not isinstance(options, dict):
        raise DotArtError("options must be an object.")
    spec_table = _MODE_OPTIONS[mode]
    unknown = [k for k in options if k not in spec_table]
    if unknown:
        raise DotArtError(
            f"Unknown option(s) for {mode}: {', '.join(sorted(unknown))}; "
            f"allowed: {', '.join(spec_table)}")
    kwargs: dict = {}
    for key, raw in options.items():
        spec = spec_table[key]
        kind = spec[0]
        if kind == "palette":
            if raw not in PALETTES:
                raise DotArtError(f"Unknown palette {raw!r}.")
            kwargs[key] = raw
        elif kind == "bool":
            kwargs[key] = bool(raw)
        elif kind == "int":
            try:
                v = int(raw)
            except (TypeError, ValueError):
                raise DotArtError(f"{key} must be an integer.")
            kwargs[key] = min(max(v, spec[1]), spec[2])
        else:  # float
            try:
                v = float(raw)
            except (TypeError, ValueError):
                raise DotArtError(f"{key} must be a number.")
            kwargs[key] = min(max(v, spec[1]), spec[2])
    return kwargs


# ---------------------------------------------------------------------------
# 任务持久化 (与 video_jobs 同构)
# ---------------------------------------------------------------------------

def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _out_dir() -> Path:
    directory = config.dotart_out_dir()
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


def _public(job: dict) -> dict:
    """落盘 JSON → API 视图 (补 URL, 剔除内部路径)。"""
    out = {k: v for k, v in job.items() if not k.startswith("_")}
    jid = job["id"]
    if job.get("status") == "succeeded":
        out["image_url"] = f"/api/dotart/jobs/{jid}/image"
        out["input_url"] = f"/api/dotart/jobs/{jid}/input"
    else:
        out["image_url"] = None
        out["input_url"] = None
    return out


def list_jobs(limit: int = 12) -> list[dict]:
    """最近生成记录 (按创建时间倒序, 跳过损坏文件)。"""
    jobs = []
    for path in _out_dir().glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and _JOB_ID_RE.match(str(data.get("id", ""))):
            jobs.append(data)
    jobs.sort(key=lambda j: str(j.get("created_at", "")), reverse=True)
    return [_public(j) for j in jobs[:max(1, min(limit, 60))]]


def get_job(job_id: str) -> dict | None:
    job = _read_job(job_id)
    return _public(job) if job else None


def image_path(job_id: str, kind: str = "image") -> Path | None:
    """成品/输入图路径 (仅 succeeded 任务且文件存在)。"""
    job = _read_job(job_id)
    if job is None or job.get("status") != "succeeded":
        return None
    name = job.get(f"_{kind}_file")
    path = _out_dir() / name if isinstance(name, str) else None
    if path is None or ".." in name or not path.is_file():
        return None
    return path


# ---------------------------------------------------------------------------
# 同步生成 (路由层 to_thread 调用)
# ---------------------------------------------------------------------------

def create_job(req: DotArtGenerateRequest) -> dict:
    """解码 → 白名单参数 → generate → 落盘, 返回 API 任务视图。"""
    jid = uuid.uuid4().hex
    options = dict(req.options or {})
    job: dict = {
        "id": jid,
        "mode": req.mode,
        "options": options,
        "status": "succeeded",
        "error": None,
        "elapsed_ms": None,
        "created_at": _now(),
    }
    started = time.perf_counter()
    try:
        image = _decode_image(req.image)
        kwargs = _parse_options(req.mode, options)
        if req.mode == "kusama_depth":
            root = config.dotartkit_dir()
            kwargs.setdefault("depth_model_path", str(root / "models/yolo26x-depth.pt"))
            kwargs.setdefault("sem_model_path", str(root / "models/yolo26x-sem.pt"))
            kwargs.setdefault("device", config.dotart_device())
        api = _dotart_api()
        result = api.generate(req.mode, image, **kwargs)

        out_file = f"{jid}.png"
        in_file = f"{jid}_input.png"
        result.save(str(_out_dir() / out_file), format="PNG")
        image.save(str(_out_dir() / in_file), format="PNG")
        job["_image_file"] = out_file
        job["_input_file"] = in_file
        job["elapsed_ms"] = int((time.perf_counter() - started) * 1000)
        _write_job(job)
        return _public(job)
    except DotArtError as e:
        job.update(status="failed", error=e.message)
        _write_job(job)
        raise
    except Exception as e:  # 流派内部错误 (坏图/依赖缺失/OOM…)
        job.update(
            status="failed",
            error=f"{e.__class__.__name__}: {e}",
            elapsed_ms=int((time.perf_counter() - started) * 1000),
        )
        _write_job(job)
        logger.exception("dotart generate failed (job %s)", jid)
        raise DotArtError(job["error"], 500) from e
