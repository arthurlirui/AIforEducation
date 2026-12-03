"""artifacts — sha256 内容寻址工件库.

存储: <data_dir>/artifacts/<sha[:2]>/<sha> 原始字节 + <sha>.json sidecar.
工件 id 即 sha256; 图片入库时生成 JPEG 缩略图 (<sha>.thumb.jpg) 供画廊.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

from pydantic import BaseModel

from .store import Store


class ArtifactInfo(BaseModel):
    id: str
    media_type: str
    title: str
    size: int
    created_by_task: str | None = None


class ArtifactStore:
    """内容寻址工件库; 字节在磁盘, 元数据双写 sidecar 与 Store 索引."""

    def __init__(self, root: Path, store: Store):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._store = store

    # ------------------------------------------------------------------ 写入
    def save_bytes(self, data: bytes, media_type: str = "application/octet-stream",
                   title: str = "", task_id: str | None = None) -> ArtifactInfo:
        sha = hashlib.sha256(data).hexdigest()
        path = self._blob_path(sha)
        first_write = not path.exists()
        if first_write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        info = ArtifactInfo(id=sha, media_type=media_type,
                            title=title or sha[:12], size=len(data),
                            created_by_task=task_id)
        # M10 (2026-12-04): sidecar 只在首次写入时落盘 — 与 Store 的
        # INSERT OR IGNORE 同为"首个注册者胜", 消除旧实现的磁盘/DB
        # 元数据双源不一致 (同字节不同 media_type/title 重存时,
        # 磁盘最后写者胜而 DB 第一注册者胜)
        if first_write:
            self._write_sidecar(info)
        self._store.register_artifact(sha, media_type, info.title, len(data),
                                      task_id)
        return info

    def save_image(self, img, title: str = "", task_id: str | None = None,
                   fmt: str = "PNG") -> ArtifactInfo:
        """PIL.Image → 工件; Windows 中文路径规避: 全程内存编码."""
        buf = io.BytesIO()
        img.save(buf, format=fmt)
        media = f"image/{fmt.lower()}"
        media = "image/jpeg" if fmt.lower() in ("jpg", "jpeg") else media
        return self.save_bytes(buf.getvalue(), media, title, task_id)

    def save_text(self, text: str, title: str = "",
                  task_id: str | None = None) -> ArtifactInfo:
        return self.save_bytes(text.encode("utf-8"), "text/plain; charset=utf-8",
                               title, task_id)

    # ------------------------------------------------------------------ 读取
    def get(self, sha: str) -> ArtifactInfo | None:
        row = self._store.get_artifact(sha)
        if row is None:
            return None
        return ArtifactInfo(id=row["id"], media_type=row["media_type"],
                            title=row["title"], size=row["size"],
                            created_by_task=row["created_by_task"])

    def read_bytes(self, sha: str) -> bytes:
        path = self._blob_path(sha)
        if not path.exists():
            raise FileNotFoundError(f"artifact blob missing: {sha}")
        return path.read_bytes()

    def path(self, sha: str) -> Path:
        return self._blob_path(sha)

    def exists(self, sha: str) -> bool:
        return self._store.get_artifact(sha) is not None

    def list(self, limit: int = 100, offset: int = 0) -> list[ArtifactInfo]:
        rows = self._store.list_artifacts(limit, offset)
        return [ArtifactInfo(id=r["id"], media_type=r["media_type"],
                             title=r["title"], size=r["size"],
                             created_by_task=r["created_by_task"])
                for r in rows]

    def thumbnail(self, sha: str, size: int = 256) -> bytes:
        """图片缩略图 (JPEG); 非图片或解码失败抛 ValueError. 结果落盘缓存."""
        # L3: 尺寸夹紧 — 旧实现 size 无上限, size=100000 会生成巨图
        size = max(16, min(size, 1024))
        thumb = self._blob_path(sha).with_suffix(".thumb.jpg")
        if thumb.exists():
            return thumb.read_bytes()
        data = self.read_bytes(sha)
        try:
            from PIL import Image
        except ImportError as e:  # pragma: no cover
            raise ValueError("Pillow 未安装, 无法生成缩略图") from e
        try:
            with Image.open(io.BytesIO(data)) as im:
                im.thumbnail((size, size))
                if im.mode not in ("RGB", "L"):
                    im = im.convert("RGB")
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=85)
        except Exception as e:
            raise ValueError(f"非图片工件无法生成缩略图: {e}") from e
        thumb.write_bytes(buf.getvalue())
        return buf.getvalue()

    def lineage(self, sha: str) -> dict:
        """血缘: 工件 ← task ← plan ← 计划参数中引用的输入工件."""
        info = self.get(sha)
        if info is None:
            raise FileNotFoundError(sha)
        result: dict = {"artifact": info.model_dump()}
        task_id = info.created_by_task
        if not task_id:
            return result
        task = self._store.get_task(task_id)
        result["task"] = {"id": task_id,
                          "status": task["status"] if task else "unknown"}
        if not task:
            return result
        plan = self._store.get_plan(task["plan_id"])
        if not plan:
            return result
        spec = json.loads(plan["spec_json"])
        result["plan"] = {"id": plan["id"], "intent": spec.get("intent", "")}
        inputs: list[str] = []
        for step in spec.get("steps", []):
            for v in _walk_strings(step.get("params", {})):
                if v != sha and self.exists(v):
                    inputs.append(v)
        result["inputs"] = sorted(set(inputs))
        return result

    # ------------------------------------------------------------------ 内部
    def _blob_path(self, sha: str) -> Path:
        return self.root / "artifacts" / sha[:2] / sha

    def _write_sidecar(self, info: ArtifactInfo) -> None:
        sidecar = self._blob_path(info.id).with_suffix(".json")
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        sidecar.write_text(json.dumps(info.model_dump(), ensure_ascii=False,
                                      indent=2), encoding="utf-8")


def _walk_strings(obj):
    """递归产出 dict/list 中的所有字符串叶子."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_strings(v)
