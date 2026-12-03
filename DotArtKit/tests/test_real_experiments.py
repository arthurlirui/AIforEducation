"""test_real_experiments.py — 实验 runner 的回归测试.

覆盖 2026-12-04 审阅发现的高风险点 (彼时全部零覆盖):
    1. compute_metrics 的调色板背景基准 (修复: legacy 角落像素判背景
       在角落被点覆盖时产生假 b_max — REPORT §2 bug #3);
    2. learned_radius_patched 的幂律反解数学: 学习半径曲线经逐层
       仿射重标 (并非逐像素复现) 的语义, 含形状不匹配守卫;
    3. write_config 的 per-mode 落盘 + config.json 首写保留;
    4. mode_recompute 重算后刷新消融汇总 (修复: 旧实现表格陈旧).

runner 位于 scripts/ (非包内), 经 importlib 按路径加载.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_runner():
    spec = importlib.util.spec_from_file_location(
        "run_real_experiments", ROOT / "scripts" / "run_real_experiments.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["run_real_experiments"] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def runner():
    return _load_runner()


# ---------------------------------------------------------------------------
# 1. compute_metrics: 背景基准
# ---------------------------------------------------------------------------

def _canvas_with_corner_dot(bg_bgr, size=120):
    """黑点画布, 其中一个点恰好覆盖左上角像素."""
    canvas = np.full((size, size, 3), bg_bgr, dtype=np.uint8)
    # 角落大点: 圆心在 (0,0), 覆盖 gray[0,0]
    cv2.circle(canvas, (0, 0), 12, (0, 0, 0), -1)
    # 10 个互不粘连的普通点
    for i in range(10):
        cv2.circle(canvas, (20 + 10 * i, 80), 3, (0, 0, 0), -1)
    return canvas


class TestComputeMetrics:

    def test_palette_bg_reference_survives_covered_corner(self, runner):
        """角落被点覆盖时, 调色板基准指标仍然正确 (legacy 会把整个
        背景计成最大连通块, arch_02 假 b_max=73.5% 的根因)."""
        bg = (200, 200, 200)
        canvas = _canvas_with_corner_dot(bg)
        m = runner.compute_metrics(canvas, bg_bgr=bg)
        # 角落点 1 个 + 普通点 10 个; 无粘连
        assert m["n_cc"] == 11
        # 最大连通域 = 角落点 (半径 12 → ~453px) ≈ 3% 画布, 远小于
        # legacy 假值 (背景整体 ~97%)
        assert m["b_max"] < 0.10
        assert m["b_max"] > 0.0

    def test_legacy_corner_fallback_is_wrong_when_covered(self, runner):
        """无 bg_bgr 时回退角落像素: 角落被覆盖 → 整个背景被判为
        前景 (确认修复动机真实存在)."""
        bg = (200, 200, 200)
        canvas = _canvas_with_corner_dot(bg)
        m_legacy = runner.compute_metrics(canvas)  # bg_bgr=None
        m_fixed = runner.compute_metrics(canvas, bg_bgr=bg)
        assert m_legacy["b_max"] > 0.9   # 假: 背景成了最大连通块
        assert m_fixed["b_max"] < 0.10   # 真

    def test_empty_canvas_zero_metrics(self, runner):
        canvas = np.full((64, 64, 3), (10, 20, 30), dtype=np.uint8)
        m = runner.compute_metrics(canvas, bg_bgr=(10, 20, 30))
        assert m == {"n_cc": 0, "b_max": 0.0, "coverage": 0.0}


# ---------------------------------------------------------------------------
# 2. learned_radius_patched: 幂律反解的逐层仿射语义
# ---------------------------------------------------------------------------

class _FakeLearnedModel:
    """predict_numpy 返回常数半径图 (9.5px), 无需 torch."""
    r_min = 1.0
    r_max = 18.0

    def predict_numpy(self, d_norm, gray, device="cpu"):
        return np.full(d_norm.shape, 9.5, dtype=np.float32), None


class TestLearnedRadiusPatched:

    def test_per_layer_affine_rescale(self, runner):
        """学习半径 9.5px (t=(9.5-1)/17=0.5) 在每层被仿射重标为
        r_min_layer + (r_max_layer - r_min_layer) * 0.5 —
        并非逐像素复现 9.5 (这是协议语义, 见 runner docstring)."""
        from dotartkit.styles import kusama_depth

        model = _FakeLearnedModel()
        gray_f = np.full((32, 48), 0.5, dtype=np.float32)
        density = np.ones((32, 48), dtype=np.float32)
        d_norm = np.zeros((32, 48), dtype=np.float32)
        orig = kusama_depth.depth_aware_stipple

        with runner.learned_radius_patched(model, gray_f):
            assert kusama_depth.depth_aware_stipple is not orig
            # 细点层参数 (kusama_depth.py: r_min=1.0, r_max=5.0, α=0.9)
            _, radii_fine = kusama_depth.depth_aware_stipple(
                density, d_norm, n_points=40, n_iter=0,
                r_min=1.0, r_max=5.0, alpha=0.9,
                sigma=0.0, pos_jitter=0.0, overlap_gap=-1, seed=0)
            # 大点层参数 (r_min=7.5, r_max=18.0, α=1.5)
            _, radii_large = kusama_depth.depth_aware_stipple(
                density, d_norm, n_points=40, n_iter=0,
                r_min=7.5, r_max=18.0, alpha=1.5,
                sigma=0.0, pos_jitter=0.0, overlap_gap=-1, seed=0)

        assert kusama_depth.depth_aware_stipple is orig  # 上下文退出还原

        # 反解恒等式: (1 - d_eff)^α_layer == t == 0.5
        assert np.allclose(radii_fine, 1.0 + (5.0 - 1.0) * 0.5, atol=1e-5)
        assert np.allclose(radii_large, 7.5 + (18.0 - 7.5) * 0.5, atol=1e-5)
        # 语义确认: 渲染半径 ≠ 学习半径 9.5 (逐层仿射重标)
        assert not np.allclose(radii_fine, 9.5)

    def test_gray_shape_mismatch_guard(self, runner):
        """管线内部缩放后 d_norm 尺寸 ≠ 传入 gray_f 时自动对齐 (D8)."""
        from dotartkit.styles import kusama_depth

        model = _FakeLearnedModel()
        gray_f = np.full((64, 96), 0.5, dtype=np.float32)  # 与 d_norm 不同形
        density = np.ones((32, 48), dtype=np.float32)
        d_norm = np.zeros((32, 48), dtype=np.float32)

        with runner.learned_radius_patched(model, gray_f):
            _, radii = kusama_depth.depth_aware_stipple(
                density, d_norm, n_points=20, n_iter=0,
                r_min=1.0, r_max=5.0, alpha=0.9,
                sigma=0.0, pos_jitter=0.0, overlap_gap=-1, seed=0)
        assert len(radii) > 0
        assert np.allclose(radii, 3.0, atol=1e-5)


# ---------------------------------------------------------------------------
# 3. write_config: per-mode 落盘 + config.json 首写保留
# ---------------------------------------------------------------------------

class TestWriteConfig:

    def test_config_first_write_preserved(self, runner, tmp_path):
        import argparse

        results = tmp_path / "run_x"
        results.mkdir()
        args = argparse.Namespace(mode="main", max_images=35)
        runner.write_config(results, args)
        first = json.loads((results / "config.json").read_text(encoding="utf-8"))
        assert first["mode"] == "main"
        assert (results / "config_main.json").exists()

        # 后续其它模式调用: config.json 不被覆盖
        args2 = argparse.Namespace(mode="recompute", max_images=35)
        runner.write_config(results, args2)
        again = json.loads((results / "config.json").read_text(encoding="utf-8"))
        assert again["mode"] == "main"          # 保留首写 (D5 修复)
        per_mode = json.loads(
            (results / "config_recompute.json").read_text(encoding="utf-8"))
        assert per_mode["mode"] == "recompute"  # 每模式各存一份


# ---------------------------------------------------------------------------
# 4. mode_recompute: 重算后刷新消融汇总
# ---------------------------------------------------------------------------

class TestModeRecompute:

    def test_ablation_summary_refreshed(self, runner, tmp_path):
        import argparse

        results = tmp_path / "run_y"
        (results / "raw").mkdir(parents=True)
        (results / "imgs_ablation").mkdir(parents=True)

        # 造一张已知指标的画布: black_red 调色板 (黑背景 + 红前景点),
        # 与真实消融渲染一致 — mode_recompute 按 PALETTE 背景判前景
        canvas = np.zeros((100, 100, 3), dtype=np.uint8)
        for i in range(5):
            cv2.circle(canvas, (15 + 15 * i, 50), 4, (0, 0, 220), -1)
        cv2.imwrite(str(results / "imgs_ablation" / "portrait_x_full.png"),
                    canvas)

        rows = [{"category": "portrait", "filename": "x.jpg",
                 "config": "full", "n_cc": 0, "b_max": 0.0, "coverage": 0.0}]
        (results / "raw" / "ablation_results.json").write_text(
            json.dumps(rows), encoding="utf-8")
        # 无 main_results.json → main 分支整体跳过, 只测消融路径

        args = argparse.Namespace(mode="recompute", max_images=35,
                                  methods="secord,fixed,learned", append=False)
        runner.mode_recompute(results, args)

        raw = json.loads(
            (results / "raw" / "ablation_results.json").read_text(encoding="utf-8"))
        assert raw[0]["n_cc"] == 5                # 指标已从 PNG 重算
        assert raw[0]["coverage"] > 0.0
        # D6 修复: 汇总与表格同步刷新, 不再陈旧
        summary = json.loads(
            (results / "ablation_summary.json").read_text(encoding="utf-8"))
        assert summary[0]["config"] == "full"
        assert summary[0]["n_cc_mean"] == 5
        assert (results / "table_ablation.tex").exists()
