"""回归测试：中文路径 + desktop __main__ 组装冒烟。

T1 (审阅 §9): desktop/__main__.py 挂载 gui routers 零覆盖 — import 冒烟。
T6 (审阅 §9): revive 全流程测试全走 ASCII 路径, 中文路径无守护 —
  在 tmp_path 下建中文项目目录跑关键路径, 锁死 R1/C1 类问题
  （cv2.imread/imwrite 在 Windows 不读非 ASCII 路径）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oilpainting_studio.common.imio import imread_, imwrite_, imread_required  # noqa: E402


# ─────────────────────── T1: desktop __main__ 冒烟 ───────────────────────

def test_desktop_main_app_smoke(tmp_path):
    """__main__.py 挂载 gui routers: import 即可用 + /api/projects 200。

    router 属性名笔误会让桌面入口 import 即崩, 此测试锁住组装正确性。
    注意: gui server 的 registry 是全局单例, 可能已被其他测试指到已删除
    的临时目录 — 冒烟前重置到本测试自己的临时目录。
    """
    import oilpainting_studio.gui.server as srv
    from oilpainting_studio.gui.store import ProjectRegistry
    srv.registry = ProjectRegistry(tmp_path / "projects")

    from fastapi.testclient import TestClient
    from oilpainting_studio.desktop.__main__ import app

    with TestClient(app) as client:
        r = client.get("/api/projects")
        assert r.status_code == 200
        assert isinstance(r.json(), list)
        # demo 路由也挂载
        assert client.get("/api/demo/health").json()["status"] == "ok"


def test_desktop_main_shares_gpu_lock_with_queue():
    """D1: demo run 与 gui TaskQueue 必须共享同一把 GPU 互斥锁。"""
    from oilpainting_studio.desktop import api as demo_api
    from oilpainting_studio.desktop.__main__ import app  # noqa: F401 - 触发组装
    from oilpainting_studio.gui.server import task_queue

    assert demo_api._gpu_lock is task_queue.gpu_lock


# ─────────────────────── T6: 中文路径端到端 ───────────────────────

def test_imio_chinese_path_roundtrip(tmp_path):
    """common/imio 在中文目录下读写。"""
    d = tmp_path / "星月夜" / "子目录"
    img = np.zeros((16, 24, 3), dtype=np.uint8)
    img[:, :, 0] = 200
    p = d / "画.png"
    assert imwrite_(p, img)
    back = imread_(p)
    assert back is not None and back.shape == img.shape
    # imread_required: 读不到抛带路径的明确错误
    with pytest.raises(FileNotFoundError, match="不存在.png"):
        imread_required(d / "不存在.png")


def test_revive_stage1_chinese_project_dir(tmp_path):
    """stage1（分割+深度）在中文项目目录下全产物可读。"""
    from oilpainting_studio.revive.config import load_settings
    from oilpainting_studio.revive.stage1 import run_stage1

    proj = tmp_path / "星月夜项目"
    painting = proj / "原画.png"
    painting.parent.mkdir(parents=True)
    img = np.zeros((120, 160, 3), dtype=np.uint8)
    img[:60, :] = (200, 160, 60)
    img[60:, :] = (60, 140, 40)
    cv2.circle(img, (80, 50), 25, (40, 60, 220), -1)
    imwrite_(painting, img)

    settings = load_settings()
    s1 = run_stage1(painting, proj, settings)
    assert len(s1.objects) >= 1
    assert s1.depth_path.exists() and s1.background_path.exists()
    for obj in s1.objects:
        assert imread_(obj.mask_path, cv2.IMREAD_GRAYSCALE) is not None, obj.mask_path


def test_revive_full_pipeline_chinese_project_dir(tmp_path):
    """四模块 mock 端到端在中文项目目录下跑通（R1 高危路径:
    lineart_parse/stage3/stage4/stage5/eval 全链路中文路径读写）。"""
    from oilpainting_studio.revive.config import load_settings
    from oilpainting_studio.revive.pipeline.director import run_pipeline

    painting = tmp_path / "油画仓库" / "向日葵.png"
    painting.parent.mkdir(parents=True)
    img = np.zeros((240, 320, 3), dtype=np.uint8)
    img[:120, :] = (180, 130, 60)
    img[120:, :] = (80, 120, 60)
    cv2.rectangle(img, (60, 80), (140, 180), (30, 200, 220), -1)
    imwrite_(painting, img)

    settings = load_settings()
    settings.width = 320
    settings.height = 240
    settings.fps = 6
    settings.duration_sec = 1
    settings.focal_length = 400.0
    settings.output_dir = tmp_path / "输出目录"
    settings.gaussians_per_object = 100
    settings.edge_align_iterations = 2
    settings.num_keyframes = 2
    settings.inpaint_radius = 3

    final = run_pipeline(
        settings, painting,
        project_id="中文测试项目",
        use_comfyui=False,
    )
    assert final.exists()
    assert final.suffix == ".mp4"
    assert final.stat().st_size > 0


# ─────────────── T6b: stage6/7/8 中文路径端到端（2026-12-26 审阅 Bug 1） ───────────────
# stage6/7/8 曾复发裸 cv2.imread/imwrite: 中文项目路径下 mask 读为 None →
# 空间关系静默丢失; viewframes/frames 不落盘。以下用小尺寸假数据端到端锁死。

_PLY_ONE_VERTEX = """ply
format ascii 1.0
element vertex 1
property float x
property float y
property float z
property float sx
property float sy
property float sz
property float r
property float g
property float b
property float opacity
property float qx
property float qy
end_header
0 0 1.5 0.1 0.1 0.1 0.8 0.6 0.4 1.0 0 0
"""


def _canvas_v2_settings():
    """stage6/7/8 共用的小尺寸配置。"""
    from oilpainting_studio.revive.config import load_settings
    s = load_settings()
    s.width = 120
    s.height = 90
    s.fps = 6
    s.duration_sec = 1
    s.focal_length = 200.0
    s.view_num_poses = 3
    s.view_orbit_angle_deg = 20.0
    s.view_trajectory_mode = "auto_orbit"
    s.spatial_gnn_hidden = 32
    return s


def _make_stage1_stage2_chinese(tmp_path, settings):
    """构造假 stage1/stage2 输出: 2 个带重叠 mask 的前后景物体, 全部落在中文目录。

    重叠 mask + 前后深度 → 只有 mask 真正读出时, stage6 才会产生 occludes 关系;
    旧代码裸 cv2.imread 在中文路径下返回 None, occludes 会静默消失。
    """
    from oilpainting_studio.revive.schemas import (
        ControlSignals,
        GSModelRecord,
        GSModelRegistry,
        ObjectCategory,
        SegmentedObject,
        Stage1Output,
        Stage2Output,
    )
    h, w = settings.height, settings.width
    seg_dir = tmp_path / "星月夜" / "分割"
    seg_dir.mkdir(parents=True)

    def _mask(name, x0, y0, x1, y1):
        img = np.zeros((h, w), dtype=np.uint8)
        img[y0:y1, x0:x1] = 255
        p = seg_dir / name
        assert imwrite_(p, img), p
        return p

    mask0 = _mask("物体零-遮罩.png", 10, 10, 60, 60)
    mask1 = _mask("物体壹-遮罩.png", 40, 10, 90, 60)  # 与物体零重叠 20×50
    bg_mask = np.full((h, w), 255, dtype=np.uint8)
    bg_mask[10:60, 10:90] = 0
    bg_mask_path = seg_dir / "背景-遮罩.png"
    assert imwrite_(bg_mask_path, bg_mask)
    bg_path = seg_dir / "背景.png"
    assert imwrite_(bg_path, np.zeros((h, w, 3), dtype=np.uint8))
    depth_path = seg_dir / "深度图.png"
    assert imwrite_(depth_path, (np.random.rand(h, w) * 5000 + 1000).astype(np.uint16))
    crop0 = seg_dir / "物体零-裁剪.png"
    crop1 = seg_dir / "物体壹-裁剪.png"
    assert imwrite_(crop0, np.zeros((50, 50, 3), dtype=np.uint8))
    assert imwrite_(crop1, np.zeros((50, 50, 3), dtype=np.uint8))

    s1 = Stage1Output(
        painting_path=seg_dir / "原画.png",
        objects=[
            SegmentedObject(
                object_id=0, category=ObjectCategory.PERSON, label="person",
                confidence=0.9, mask_path=mask0, bbox=(10, 10, 60, 60),
                crop_path=crop0, depth_range=(1.0, 2.0),
            ),
            SegmentedObject(
                object_id=1, category=ObjectCategory.BUILDING, label="building",
                confidence=0.85, mask_path=mask1, bbox=(40, 10, 90, 60),
                crop_path=crop1, depth_range=(4.0, 6.0),
            ),
        ],
        background_mask_path=bg_mask_path,
        background_path=bg_path,
        depth_path=depth_path,
        controls=ControlSignals(),
        width=w, height=h, detector="mock",
    )

    obj0_ply = seg_dir / "物体零.ply"
    obj1_ply = seg_dir / "物体壹.ply"
    bg_ply = seg_dir / "背景.ply"
    scene_ply = seg_dir / "场景.ply"
    for p in (obj0_ply, obj1_ply, bg_ply, scene_ply):
        p.write_text(_PLY_ONE_VERTEX, encoding="utf-8")

    s2 = Stage2Output(
        registry=GSModelRegistry(
            models=[
                GSModelRecord(
                    object_id=0, label="person", ply_path=obj0_ply, num_gaussians=1,
                    bbox_3d=(-0.3, -0.3, 1.0, 0.3, 0.3, 2.0),
                    center_3d=(0.0, 0.0, 1.5), source="mock",
                ),
                GSModelRecord(
                    object_id=1, label="building", ply_path=obj1_ply, num_gaussians=1,
                    bbox_3d=(0.5, -0.3, 4.0, 1.3, 0.3, 6.0),
                    center_3d=(0.9, 0.0, 5.0), source="mock",
                ),
            ],
            background_ply_path=bg_ply,
        ),
        scene_ply_path=scene_ply,
    )
    return s1, s2


def _build_stage67_chinese(tmp_path):
    """stage1/2 假数据 → stage6 场景图（中文项目目录）。"""
    from oilpainting_studio.revive.stage6 import build_scene_graph
    settings = _canvas_v2_settings()
    s1, s2 = _make_stage1_stage2_chinese(tmp_path, settings)
    proj = tmp_path / "星月夜" / "项目"
    s6 = build_scene_graph(s1, s2, proj, settings)
    return settings, s6, proj


def test_revive_stage6_chinese_project_dir(tmp_path):
    """stage6: 中文目录下 mask 必须读出（occludes 拓扑关系不静默丢失）。"""
    settings, s6, proj = _build_stage67_chinese(tmp_path)
    assert s6.graph_path.exists()
    rel_types = {r.rel_type.value for r in s6.scene_graph.relations}
    # 深度关系（不依赖 mask, 基线 sanity）
    assert "in_front_of" in rel_types
    # occludes 只有 mask 真正读出才会产生 → 锁死中文路径读图回归
    assert "occludes" in rel_types, "mask 读为 None → 拓扑关系静默丢失（中文路径回归）"


def test_revive_stage7_chinese_project_dir(tmp_path):
    """stage7: 中文目录下 viewframes 必须真实落盘且可读（imwrite 失败不允许静默）。"""
    from oilpainting_studio.revive.stage7 import run_stage7
    settings, s6, proj = _build_stage67_chinese(tmp_path)

    class FakeStage3:
        edited_scene_ply_path = s6.scene_graph.nodes[0].ply_path

    s7 = run_stage7(FakeStage3(), s6, proj, settings, mode="auto_orbit")
    assert len(s7.keyframes) == settings.view_num_poses
    for kf in s7.keyframes:
        for p in (kf.render_path, kf.depth_path, kf.edge_path):
            assert p.exists(), f"stage7 产物未落盘: {p}"
            assert imread_(p) is not None, f"stage7 产物不可读: {p}"
        # 可见性 npz: 只有节点 mask 读出才会包含 per-node 二值 mask
        data = np.load(kf.visibility_mask_path)
        assert "visible_ids" in data
        assert "0" in data and "1" in data, "节点 mask 读为 None → 可见性 mask 缺失（中文路径回归）"


def test_revive_stage8_mock_chinese_project_dir(tmp_path):
    """stage8 mock: 中文目录下关键帧可读、帧真实落盘（不静默全黑/丢帧）。"""
    from oilpainting_studio.revive.stage7 import run_stage7
    from oilpainting_studio.revive.stage8 import run_stage8
    settings, s6, proj = _build_stage67_chinese(tmp_path)

    class FakeStage3:
        edited_scene_ply_path = s6.scene_graph.nodes[0].ply_path

    s7 = run_stage7(FakeStage3(), s6, proj, settings, mode="auto_orbit")
    out = run_stage8(s7, s6, proj, settings, use_comfyui=False)
    assert out.generator == "mock"
    assert out.final_video_path.exists()
    assert out.final_video_path.stat().st_size > 0
    frames = sorted((proj / "stage8" / "frames").glob("frame_*.png"))
    assert frames, "mock 帧未落盘"
    for f in frames:
        assert imread_(f) is not None, f"帧不可读: {f}"
    assert out.relation_embedding_path.exists()
