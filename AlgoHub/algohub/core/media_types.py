"""media_types — 扩展名 ↔ MIME 类型映射 (单一事实来源).

L2 清理 (2026-12-04): 该映射此前在 runner.py 与 uploads.py 各有一份
且互不一致 (uploads 多 .pdf, runner 的反向表少了若干项) — 沙箱按
media_type 物化输入文件扩展名, 上传按扩展名猜 media_type, 两表漂移
会造成"上传识别为 X, 物化时写成 Y"的错位.
"""

from __future__ import annotations

#: 扩展名 (含点, 小写) → MIME 类型
EXT_TO_MEDIA = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".gif": "image/gif",
    ".mp4": "video/mp4",
    ".json": "application/json",
    ".txt": "text/plain",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".csv": "text/csv",
    ".pdf": "application/pdf",
}

#: MIME → 首选扩展名 (物化 in/<name>.<ext> 时使用);
#: 未列出的 MIME 回落 ".bin"
_MEDIA_PREFERRED_EXT = {
    "image/jpeg": ".jpg",
    "application/yaml": ".yaml",
}


def ext_for_media(media_type: str) -> str:
    """MIME 类型 → 物化文件扩展名; 未知类型回落 '.bin'."""
    if media_type in _MEDIA_PREFERRED_EXT:
        return _MEDIA_PREFERRED_EXT[media_type]
    for ext, media in EXT_TO_MEDIA.items():
        if media == media_type:
            return ext
    return ".bin"


def media_for_ext(ext: str) -> str:
    """扩展名 → MIME 类型; 未知扩展名回落 octet-stream."""
    return EXT_TO_MEDIA.get(ext.lower(), "application/octet-stream")
