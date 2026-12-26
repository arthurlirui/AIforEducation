"""图生视频引擎适配: 本地 ComfyUI 与火山方舟 Seedance (Ark) 在线 API。

统一契约:
  provider.spec                                  能力声明 (模型/画幅/分辨率/时长)
  await provider.check_available() -> (ok, reason)
  await provider.submit(job_id, prompt, image, mime, params) -> provider_task_id
  await provider.poll(task_id) -> PollResult(running | succeeded + video bytes | failed)

两个引擎都是异步任务模型: submit 只负责上传/创建任务, poll 在每次前端轮询时被调用一次。
这里不做长轮询或休眠, 任务状态由 video_jobs 持久化, 进程重启后仍可继续查询。
"""
from __future__ import annotations

import base64
import json
import logging
import random
import re
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncIterator, Literal

import httpx

from .. import config

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent / "video_templates"
VIDEO_EXTS = (".mp4", ".webm", ".mov", ".gif")
_PLACEHOLDER_RE = re.compile(r"\{\{([A-Z_]+)\}\}")

# 内置 ComfyUI 工作流模板 (API 格式, 支持 {{IMAGE}}/{{PROMPT}} 等占位符)
_COMFY_MODELS: dict[str, tuple[str, str]] = {
    "ltx_i2v": ("ltx_i2v.json", "LTX-Video · local"),
    "wan_i2v": ("wan_i2v.json", "Wan 2.2 · local"),
}

# 常用画幅基准尺寸 (均为 16 的倍数; 480p 控显存, 720p 更清晰)
_RATIO_BASES: dict[str, dict[str, tuple[int, int]]] = {
    "480p": {
        "16:9": (832, 480),
        "9:16": (480, 832),
        "1:1": (512, 512),
        "4:3": (640, 480),
        "3:4": (480, 640),
    },
    "720p": {
        "16:9": (1280, 720),
        "9:16": (720, 1280),
        "1:1": (768, 768),
        "4:3": (960, 720),
        "3:4": (720, 960),
    },
}


class ProviderError(RuntimeError):
    """引擎返回的确定性失败 (会作为任务错误展示给用户)。"""


@dataclass(frozen=True)
class ProviderSpec:
    id: Literal["seedance", "comfyui"]
    kind: Literal["online", "local"]
    label: str
    models: list[dict[str, str]]
    default_model: str
    ratios: list[str]
    default_ratio: str
    resolutions: list[str]
    default_resolution: str
    durations: list[int]
    default_duration: int


@dataclass
class PollResult:
    status: Literal["running", "succeeded", "failed"]
    video: bytes | None = None
    video_ext: str = ".mp4"
    error: str | None = None


@asynccontextmanager
async def _http_client(
    client: httpx.AsyncClient | None, timeout: float, *, trust_env: bool = True
) -> AsyncIterator[httpx.AsyncClient]:
    """复用注入的测试客户端, 否则按次创建并关闭, 避免连接泄漏。

    trust_env=False 用于本地 ComfyUI, 避免系统代理拦截 127.0.0.1 请求。
    """
    if client is not None:
        yield client
    else:
        async with httpx.AsyncClient(timeout=timeout, trust_env=trust_env) as owned:
            yield owned


def _error_detail(resp: httpx.Response) -> str:
    """从供应商错误响应中提取可读信息。"""
    try:
        data = resp.json()
    except Exception:
        return resp.text.strip()[:500] or f"HTTP {resp.status_code}"
    err = data.get("error") if isinstance(data, dict) else None
    if isinstance(err, dict):
        code = str(err.get("code") or "")
        msg = str(err.get("message") or "")
        joined = f"{code}: {msg}".strip(": ")
        return joined or str(err)[:500]
    if isinstance(err, str) and err:
        return err[:500]
    if isinstance(data, dict) and data.get("message"):
        return str(data["message"])[:500]
    return resp.text.strip()[:500] or f"HTTP {resp.status_code}"


class VideoProvider:
    spec: ProviderSpec

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def check_available(self) -> tuple[bool, str]:
        return True, ""

    async def submit(
        self,
        job_id: str,
        prompt: str,
        image: bytes,
        mime: str,
        params: dict[str, Any],
    ) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    async def poll(self, task_id: str) -> PollResult:  # pragma: no cover - interface
        raise NotImplementedError

    async def info(self) -> dict[str, Any]:
        available, reason = await self.check_available()
        s = self.spec
        return {
            "id": s.id,
            "kind": s.kind,
            "label": s.label,
            "available": available,
            "reason": "" if available else reason,
            "models": s.models,
            "default_model": s.default_model,
            "ratios": s.ratios,
            "default_ratio": s.default_ratio,
            "resolutions": s.resolutions,
            "default_resolution": s.default_resolution,
            "durations": s.durations,
            "default_duration": s.default_duration,
        }


# ---------------------------------------------------------------------------
# Seedance (Volcengine Ark, online)
# ---------------------------------------------------------------------------

class SeedanceProvider(VideoProvider):
    """火山方舟 Seedance 视频生成异步任务 API。

    创建: POST {base}/contents/generations/tasks
    查询: GET  {base}/contents/generations/tasks/{id} -> content.video_url (24h 有效)
    图像以 data URL 传入 content[image_url].url, role=first_frame。
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        models: list[tuple[str, str]] | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(client)
        self._api_key = api_key if api_key is not None else config.seedance_api_key()
        self._base_url = (base_url or config.seedance_base_url()).rstrip("/")
        default_model = model or config.seedance_model()
        model_list = list(models) if models is not None else config.seedance_models()
        if all(mid != default_model for mid, _ in model_list):
            model_list.insert(0, (default_model, config.seedance_model_label(default_model)))
        self.spec = ProviderSpec(
            id="seedance",
            kind="online",
            label="Seedance · Volcengine Ark",
            models=[{"id": mid, "label": label} for mid, label in model_list],
            default_model=default_model,
            ratios=["adaptive", "16:9", "9:16", "1:1", "4:3", "3:4"],
            default_ratio="adaptive",
            resolutions=["480p", "720p", "1080p"],
            default_resolution="720p",
            durations=[4, 5, 6, 8, 10],
            default_duration=5,
        )

    async def check_available(self) -> tuple[bool, str]:
        if not self._api_key:
            return False, "Set PORTAL_SEEDANCE_API_KEY (or ARK_API_KEY) to enable Seedance."
        return True, ""

    @staticmethod
    def _effective_ratio(model: str, ratio: str) -> str:
        """Seedance 2.5/2.6 的首帧图生视频仅接受 adaptive 画幅。"""
        if re.search(r"seedance-2-(?:5|6)(?:-|$)", model):
            return "adaptive"
        return ratio

    async def submit(
        self,
        job_id: str,
        prompt: str,
        image: bytes,
        mime: str,
        params: dict[str, Any],
    ) -> str:
        if not self._api_key:
            raise ProviderError("Seedance API key is not configured.")
        model = str(params.get("model") or self.spec.default_model)
        ratio = self._effective_ratio(model, str(params.get("ratio") or self.spec.default_ratio))
        duration = int(params.get("duration") or self.spec.default_duration)
        resolution = str(params.get("resolution") or self.spec.default_resolution)

        content: list[dict[str, Any]] = []
        text = (prompt or "").strip()
        if text:
            content.append({"type": "text", "text": text})
        data_url = f"data:{mime};base64,{base64.b64encode(image).decode('ascii')}"
        content.append({
            "type": "image_url",
            "image_url": {"url": data_url},
            "role": "first_frame",
        })
        payload = {
            "model": model,
            "content": content,
            "ratio": ratio,
            "duration": duration,
            "resolution": resolution,
            "watermark": False,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        async with _http_client(self._client, 120.0) as client:
            r = await client.post(
                f"{self._base_url}/contents/generations/tasks",
                json=payload,
                headers=headers,
            )
            if r.status_code >= 400:
                raise ProviderError(f"Seedance request failed ({r.status_code}): {_error_detail(r)}")
            data = r.json()
        task_id = data.get("id") if isinstance(data, dict) else None
        if not task_id:
            raise ProviderError(f"Seedance returned no task id: {data}")
        return str(task_id)

    async def poll(self, task_id: str) -> PollResult:
        if not self._api_key:
            raise ProviderError("Seedance API key is not configured.")
        headers = {"Authorization": f"Bearer {self._api_key}"}
        async with _http_client(self._client, 60.0) as client:
            r = await client.get(
                f"{self._base_url}/contents/generations/tasks/{task_id}",
                headers=headers,
            )
            if r.status_code >= 400:
                raise ProviderError(f"Seedance task query failed ({r.status_code}): {_error_detail(r)}")
            data = r.json()
            status = str(data.get("status") or "").lower()
            if status in ("queued", "running", "pending"):
                return PollResult("running")
            if status == "succeeded":
                video_url = (data.get("content") or {}).get("video_url")
                if not video_url:
                    return PollResult("failed", error="Seedance succeeded without a video URL.")
                v = await client.get(video_url, follow_redirects=True, timeout=300.0)
                if v.status_code >= 400:
                    raise ProviderError(f"Downloading Seedance video failed ({v.status_code}).")
                ext = Path(str(video_url).split("?", 1)[0]).suffix.lower()
                return PollResult(
                    "succeeded",
                    video=v.content,
                    video_ext=ext if ext in VIDEO_EXTS else ".mp4",
                )
            err = data.get("error")
            if isinstance(err, dict):
                msg = err.get("message") or err.get("code") or str(err)
            else:
                msg = str(err) if err else ""
            return PollResult(
                "failed",
                error=f"Seedance task {status or 'failed'}: {msg or 'unknown error'}",
            )


# ---------------------------------------------------------------------------
# ComfyUI (local HTTP API)
# ---------------------------------------------------------------------------

def _dimensions(resolution: str, ratio: str) -> tuple[int, int]:
    table = _RATIO_BASES.get(resolution, _RATIO_BASES["480p"])
    width, height = table.get(ratio, table["16:9"])
    return width, height


def _render_workflow(obj: Any, values: dict[str, Any]) -> Any:
    """递归替换模板占位符; 剥离 `_comment` 等以下划线开头的注释键。

    整串是单个占位符时保留类型 (如整数 WIDTH/SEED/NUM_FRAMES),
    嵌在字符串中时按字符串替换。
    """
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for key, val in obj.items():
            if isinstance(key, str) and key.startswith("_"):
                continue
            out[key] = _render_workflow(val, values)
        return out
    if isinstance(obj, list):
        return [_render_workflow(v, values) for v in obj]
    if isinstance(obj, str):
        match = _PLACEHOLDER_RE.fullmatch(obj)
        if match and match.group(1) in values:
            return values[match.group(1)]

        def repl(m: re.Match[str]) -> str:
            k = m.group(1)
            return str(values[k]) if k in values else m.group(0)

        return _PLACEHOLDER_RE.sub(repl, obj)
    return obj


def _pick_video_output(outputs: dict[str, Any]) -> dict[str, Any] | None:
    """从 /history 的 outputs 中挑出视频产物 (优先 videos → gifs → 视频扩展名图片)。"""
    candidates: list[tuple[int, dict[str, Any]]] = []
    for node_out in outputs.values():
        if not isinstance(node_out, dict):
            continue
        for key, priority in (("videos", 0), ("gifs", 1), ("images", 2)):
            for item in node_out.get(key) or []:
                if not isinstance(item, dict) or not item.get("filename"):
                    continue
                ext = Path(str(item["filename"])).suffix.lower()
                if ext in VIDEO_EXTS:
                    candidates.append((priority, item))
    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0])
    return candidates[0][1]


def _comfy_error_message(status: dict[str, Any]) -> str:
    parts: list[str] = []
    for msg in status.get("messages") or []:
        if isinstance(msg, (list, tuple)) and len(msg) == 2 and msg[0] == "execution_error":
            detail = msg[1] if isinstance(msg[1], dict) else {}
            node = detail.get("node_type") or detail.get("node_id") or ""
            text = detail.get("exception_message") or detail.get("exception_type") or str(detail)
            parts.append(f"{node}: {text}".strip(": "))
        elif isinstance(msg, str):
            parts.append(msg)
    return "; ".join(parts)[:500] or "unknown error"


class ComfyuiProvider(VideoProvider):
    """本地 ComfyUI: /upload/image → /prompt → /history/{id} → /view。

    内置 ltx_i2v / wan_i2v 两个 API 格式模板; 也可用
    PORTAL_COMFYUI_WORKFLOW_FILE 指向自定义模板 (支持占位符, 见 README)。
    """

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        workflow_file: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(client)
        self._base_url = (base_url or config.comfyui_url()).rstrip("/")
        self._workflow_file = workflow_file if workflow_file is not None else config.comfyui_workflow_file()

        models = [
            {"id": mid, "label": label}
            for mid, (fname, label) in _COMFY_MODELS.items()
            if (TEMPLATES_DIR / fname).is_file()
        ]
        if self._workflow_file and Path(self._workflow_file).is_file():
            models.append({"id": "custom", "label": f"Custom · {Path(self._workflow_file).name}"})
        if not models:  # 模板缺失时仍声明内置项, 让 UI 有内容可展示并暴露明确错误
            models = [{"id": mid, "label": label} for mid, (_, label) in _COMFY_MODELS.items()]

        default_model = model or config.comfyui_model()
        if all(m["id"] != default_model for m in models):
            default_model = models[0]["id"]
        self.spec = ProviderSpec(
            id="comfyui",
            kind="local",
            label="ComfyUI · local",
            models=models,
            default_model=default_model,
            ratios=["16:9", "9:16", "1:1", "4:3", "3:4"],
            default_ratio="16:9",
            resolutions=["480p", "720p"],
            default_resolution="480p",
            durations=[2, 3, 4, 5],
            default_duration=3,
        )

    async def check_available(self) -> tuple[bool, str]:
        async with _http_client(self._client, 1.5, trust_env=False) as client:
            try:
                r = await client.get(f"{self._base_url}/system_stats", timeout=1.5)
            except Exception as e:
                return False, f"Cannot reach ComfyUI at {self._base_url} ({type(e).__name__})."
            if r.status_code != 200:
                return False, f"ComfyUI at {self._base_url} returned HTTP {r.status_code}."
        return True, ""

    def _load_template(self, model_id: str) -> dict[str, Any]:
        if model_id == "custom":
            path = Path(self._workflow_file) if self._workflow_file else None
            if path is None or not path.is_file():
                raise ProviderError("PORTAL_COMFYUI_WORKFLOW_FILE does not point to a readable file.")
        else:
            entry = _COMFY_MODELS.get(model_id)
            path = TEMPLATES_DIR / entry[0] if entry else None
            if path is None or not path.is_file():
                raise ProviderError(f"Unknown ComfyUI workflow template: {model_id}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            raise ProviderError(f"Invalid ComfyUI workflow JSON ({path.name}): {e}")
        if not isinstance(data, dict):
            raise ProviderError(f"ComfyUI workflow must be a JSON object: {path.name}")
        return data

    async def _upload_image(
        self, client: httpx.AsyncClient, job_id: str, image: bytes, mime: str
    ) -> str:
        ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}.get(mime, "png")
        filename = f"portal_{job_id}.{ext}"
        r = await client.post(
            f"{self._base_url}/upload/image",
            files={"image": (filename, image, mime)},
            data={"overwrite": "true"},
        )
        if r.status_code >= 400:
            raise ProviderError(f"ComfyUI image upload failed ({r.status_code}): {_error_detail(r)}")
        info = r.json() if r.content else {}
        name = str(info.get("name") or filename)
        subfolder = str(info.get("subfolder") or "").strip("/")
        return f"{subfolder}/{name}" if subfolder else name

    async def submit(
        self,
        job_id: str,
        prompt: str,
        image: bytes,
        mime: str,
        params: dict[str, Any],
    ) -> str:
        model_id = str(params.get("model") or self.spec.default_model)
        template = self._load_template(model_id)
        ratio = str(params.get("ratio") or self.spec.default_ratio)
        resolution = str(params.get("resolution") or self.spec.default_resolution)
        duration = int(params.get("duration") or self.spec.default_duration)
        width, height = _dimensions(resolution, ratio)
        fps = 24
        # duration * 24 + 1 同时满足 Wan 的 4n+1 与 LTX 的 8n+1 帧数约束
        num_frames = max(9, duration * fps + 1)

        async with _http_client(self._client, 120.0, trust_env=False) as client:
            uploaded = await self._upload_image(client, job_id, image, mime)
            values = {
                "IMAGE": uploaded,
                "PROMPT": (prompt or "").strip()
                or "subtle natural motion, cinematic lighting, preserve composition",
                "NEGATIVE_PROMPT": "static, no motion, distorted, lowres, watermark, text, blurry",
                "SEED": random.randint(0, 2**31 - 1),
                "WIDTH": width,
                "HEIGHT": height,
                "NUM_FRAMES": num_frames,
                "FPS": fps,
            }
            workflow = _render_workflow(template, values)
            r = await client.post(
                f"{self._base_url}/prompt",
                json={"prompt": workflow, "client_id": str(uuid.uuid4())},
            )
            if r.status_code >= 400:
                raise ProviderError(f"ComfyUI rejected workflow ({r.status_code}): {_error_detail(r)}")
            data = r.json()
            if data.get("error") or data.get("node_errors"):
                raise ProviderError(
                    f"ComfyUI rejected workflow: {data.get('error') or data.get('node_errors')}"
                )
            prompt_id = data.get("prompt_id")
            if not prompt_id:
                raise ProviderError(f"ComfyUI returned no prompt_id: {data}")
        return str(prompt_id)

    async def poll(self, task_id: str) -> PollResult:
        async with _http_client(self._client, 60.0, trust_env=False) as client:
            r = await client.get(f"{self._base_url}/history/{task_id}")
            if r.status_code >= 400:
                raise ProviderError(f"ComfyUI history query failed ({r.status_code}): {_error_detail(r)}")
            data = r.json()
            hist = data.get(task_id) if isinstance(data, dict) else None
            if hist is None:
                return PollResult("running")
            status = hist.get("status") or {}
            if status.get("status_str") == "error":
                return PollResult(
                    "failed",
                    error=f"ComfyUI execution error: {_comfy_error_message(status)}",
                )
            outputs = hist.get("outputs") or {}
            item = _pick_video_output(outputs)
            if item is None:
                if status.get("completed") is False:
                    return PollResult("running")
                return PollResult("failed", error="ComfyUI finished but produced no video output.")
            fname = str(item["filename"])
            ext = Path(fname).suffix.lower()
            v = await client.get(
                f"{self._base_url}/view",
                params={
                    "filename": fname,
                    "subfolder": str(item.get("subfolder") or ""),
                    "type": str(item.get("type") or "output"),
                },
                timeout=300.0,
            )
            if v.status_code >= 400:
                raise ProviderError(f"Downloading ComfyUI output failed ({v.status_code}): {_error_detail(v)}")
            return PollResult(
                "succeeded",
                video=v.content,
                video_ext=ext if ext in VIDEO_EXTS else ".mp4",
            )


def provider_for(provider_id: str) -> VideoProvider:
    """按 id 构造引擎适配器 (测试可 monkeypatch 此函数)。"""
    if provider_id == "seedance":
        return SeedanceProvider()
    if provider_id == "comfyui":
        return ComfyuiProvider()
    raise ProviderError(f"Unknown video provider: {provider_id}")
