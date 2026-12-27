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


# ---------------------------------------------------------------------------
# 安全加固 (2026-12-26): 上传类型白名单 / 魔数一致性 / 回发白名单
#
# 背景: 旧实现照单全收客户端 Content-Type 并按其回发, 伪造 text/html
# 可在同源下执行脚本并打穿 confirm 审批门禁. 收口分三层:
#   1. UPLOAD_ALLOWED_MEDIA — 上传侧服务端白名单 (白名单外 415);
#   2. check_media_magic — 声明类型与内容魔数一致性校验 (伪造 415);
#   3. INLINE_SAFE_MEDIA — 回发侧白名单, 白名单外强制 octet-stream +
#      Content-Disposition: attachment, 配合 nosniff 杜绝按存储类型执行.
# ---------------------------------------------------------------------------

#: 上传允许的 MIME 类型: 与 EXT_TO_MEDIA (类型宇宙的单一事实来源) 对齐,
#: 另加 octet-stream 作为未知二进制的通用回落 (如 npz/模型文件) —
#: 实际消费方: cv 技能吃图片, echo/executor 产 text/json/octet-stream,
#: ffmpeg/cli 步可用 mp4/csv/yaml/pdf
UPLOAD_ALLOWED_MEDIA = frozenset(set(EXT_TO_MEDIA.values())
                                 | {"application/octet-stream"})

#: 浏览器可安全内联回发的类型: 图片/视频/纯文本类 (nosniff 下按原类型
#: 渲染, 不会被嗅探成 HTML). pdf 可携带脚本动作, octet-stream 语义不明,
#: 均不内联 → 强制 attachment 下载
INLINE_SAFE_MEDIA = frozenset({
    "image/png", "image/jpeg", "image/webp", "image/bmp", "image/gif",
    "video/mp4", "text/plain", "text/csv", "application/json",
    "application/yaml",
})

#: 二进制类型的魔数表 (offset, 候选魔数); 文本类与 octet-stream 无魔数
_MEDIA_MAGICS: dict[str, tuple[int, tuple[bytes, ...]]] = {
    "image/png": (0, (b"\x89PNG\r\n\x1a\n",)),
    "image/jpeg": (0, (b"\xff\xd8\xff",)),
    "image/gif": (0, (b"GIF87a", b"GIF89a")),
    "image/bmp": (0, (b"BM",)),
    "application/pdf": (0, (b"%PDF-",)),
    # webp: RIFF 容器头 + 偏移 8 处的 WEBP 标识
    "image/webp": (8, (b"WEBP",)),
    # mp4: 偏移 4 处的 ftyp box 标识
    "video/mp4": (4, (b"ftyp",)),
}


def check_media_magic(media_type: str, data: bytes) -> str | None:
    """声明类型 ↔ 内容魔数一致性校验; 不一致返回错误消息, 一致返回 None.

    无魔数的类型 (文本类 / octet-stream) 不校验, 直接放行 —
    文本类即使藏有 HTML, 回发侧有 nosniff + 白名单兜底.
    """
    entry = _MEDIA_MAGICS.get(media_type)
    if entry is None:
        return None
    offset, magics = entry
    if len(data) < offset + len(magics[0]):
        return f"文件过短, 不像声明的 {media_type}"
    head = data[offset:offset + len(magics[0])]
    if head not in magics:
        return (f"文件内容魔数与声明的 {media_type} 不符 "
                f"(疑似伪造 Content-Type)")
    return None
