"""媒体清单探测: 只返回磁盘上真实存在的文件, 前端按 id 渲染、缺即隐藏。

所有路径相对仓库根 (config.repo_root(), env PORTAL_REPO_ROOT 可覆盖)。
"""
from __future__ import annotations

from pathlib import Path

from .. import config

# 固定探测清单: (id, kind, project, 相对路径, 附加元数据)
_IMAGE_PROBES: list[tuple[str, str, str, str]] = [
    # DotArtKit 八流派渲染 (本地 outputs, gitignore)
    ("dotart-cat-seurat", "dotartkit", "DotArtKit/outputs/demo/cat_seurat.png"),
    ("dotart-cat-stipple", "dotartkit", "DotArtKit/outputs/demo/cat_stipple.png"),
    ("dotart-cat-vogel", "dotartkit", "DotArtKit/outputs/demo/cat_vogel.png"),
    ("dotart-pumpkin-warp", "dotartkit", "DotArtKit/outputs/demo/pumpkin_warp.png"),
    ("dotart-pepper-benday", "dotartkit", "DotArtKit/outputs/demo/pepper_benday.png"),
    ("dotart-pepper-stipple", "dotartkit", "DotArtKit/outputs/demo/pepper_stipple.png"),
    # 中国纹样 demo 输出 (本地)
    ("fcp-decomposition", "fcp", "AIforChinesePatterns/demos/output/decomposition.png"),
    ("fcp-gui-export", "fcp", "AIforChinesePatterns/demos/output/gui_export_fill.png"),
    ("fcp-gui-fill", "fcp", "AIforChinesePatterns/demos/output/gui_view_fill.png"),
    ("fcp-gui-lines", "fcp", "AIforChinesePatterns/demos/output/gui_view_lines.png"),
    # ArtRealm3D 截图 (入库)
    ("artrealm-tour1", "artrealm3d", "ArtRealm3D/docs/screenshot_tour_ch1.png"),
    ("artrealm-tour2", "artrealm3d", "ArtRealm3D/docs/screenshot_tour_ch2.png"),
    ("artrealm-quiz", "artrealm3d", "ArtRealm3D/docs/screenshot_quiz_result.png"),
    # GestureCoach 截图 (submodule 内, submodule 未初始化则自动缺席)
    ("gesture-tab1", "gesturecoach", "GestureCoach/docs/screenshots/tab1_coaching.png"),
    ("gesture-tab2", "gesturecoach", "GestureCoach/docs/screenshots/tab2_concept.png"),
    ("gesture-tab3", "gesturecoach", "GestureCoach/docs/screenshots/tab3_archive.png"),
    ("gesture-tab4", "gesturecoach", "GestureCoach/docs/screenshots/tab4_annotation.png"),
    ("gesture-tab5", "gesturecoach", "GestureCoach/docs/screenshots/tab5_classroom.png"),
    # 共享名画素材 (入库)
    ("shared-starry-night", "shared", "images/Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg"),
    ("shared-mona-lisa", "shared", "images/TheMonaLisa.jpg"),
    ("shared-last-supper", "shared", "images/LastSupper.jpg"),
]

# OilPaintingPlatform 画廊: 探测运行时产物 (本地), 最多取 6 个最新文件
_PLATFORM_GALLERY_DIR = "OilPaintingPlatform/backend/output"
_PLATFORM_GALLERY_LIMIT = 6

# Canvas3D/Revive 真实管线产物 (本地 bak/, 唯一真实视频 + 121 帧序列)
_REVIVE_VIDEO = "bak/OilPaintingRevive/output/demo_run/stage5/final_mock.mp4"
_REVIVE_VIDEO_WEBM = "bak/OilPaintingRevive/output/demo_run/stage5/final_mock.webm"
_REVIVE_FRAMES_DIR = "bak/OilPaintingRevive/output/demo_run/stage4/rgb"
_REVIVE_FRAMES_FPS = 12


def _media_url(rel: str) -> str:
    return "/media/" + rel.replace("\\", "/")


def probe_media(root: Path | None = None) -> list[dict]:
    """返回当前可用的媒体条目清单; 文件不存在的条目直接省略。"""
    root = (root or config.repo_root()).resolve()
    items: list[dict] = []

    # Prefer the browser-friendly VP9 derivative; retain the original MP4 as fallback.
    video_rel = _REVIVE_VIDEO_WEBM if (root / _REVIVE_VIDEO_WEBM).is_file() else _REVIVE_VIDEO
    if (root / video_rel).is_file():
        items.append({
            "id": "revive-final-video",
            "kind": "video",
            "project": "oilpaintingstudio",
            "url": _media_url(video_rel),
        })

    # 帧序列 → 前端 FrameSeqPlayer 播放
    frames_dir = root / _REVIVE_FRAMES_DIR
    if frames_dir.is_dir():
        frames = sorted(frames_dir.glob("frame_*.png"))
        if frames:
            items.append({
                "id": "revive-frame-seq",
                "kind": "frames",
                "project": "oilpaintingstudio",
                "fps": _REVIVE_FRAMES_FPS,
                "urls": [_media_url(str(f.relative_to(root))) for f in frames],
            })

    # OilPaintingPlatform 画廊产物 (取最新 N 个)
    plat_dir = root / _PLATFORM_GALLERY_DIR
    if plat_dir.is_dir():
        files = sorted(
            (f for f in plat_dir.iterdir() if f.suffix.lower() in {".svg", ".png", ".jpg", ".jpeg"}),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )[:_PLATFORM_GALLERY_LIMIT]
        for f in files:
            items.append({
                "id": f"platform-gallery-{f.stem}",
                "kind": "image",
                "project": "oilpaintingplatform",
                "url": _media_url(str(f.relative_to(root))),
            })

    # 固定图片探测
    for mid, project, rel in _IMAGE_PROBES:
        if (root / rel).is_file():
            items.append({"id": mid, "kind": "image", "project": project, "url": _media_url(rel)})

    return items


def resolve_media_path(rel_path: str, root: Path | None = None) -> Path | None:
    """把 /media/<rel> 解析为仓库内白名单文件; 越界/扩展名不符返回 None。"""
    root = (root or config.repo_root()).resolve()
    rel = rel_path.replace("\\", "/")
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.suffix.lower() not in config.MEDIA_EXTS:
        return None
    for allowed in config.MEDIA_DIRS:
        try:
            candidate.relative_to((root / allowed).resolve())
            return candidate if candidate.is_file() else None
        except ValueError:
            continue
    return None


def resolve_pdf_path(rel_path: str, root: Path | None = None) -> Path | None:
    """把 /pdf/<rel> 解析为白名单目录下的 PDF。"""
    root = (root or config.repo_root()).resolve()
    rel = rel_path.replace("\\", "/")
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.suffix.lower() != ".pdf":
        return None
    for allowed in config.PDF_DIRS:
        try:
            candidate.relative_to((root / allowed).resolve())
            return candidate if candidate.is_file() else None
        except ValueError:
            continue
    return None
