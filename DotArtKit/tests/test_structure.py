"""test_structure.py — 结构驱动波点放置测试 (2026-12 新增).

覆盖:
1. ops/structure.py 数学正确性 (解析合成场验证):
   - local_extrema_field: 局部极大极小距离插值 (波峰=0, 波谷=1)
   - texture_flow_field: 结构张量走向 (条纹图 → 沿条纹方向, 高一致性)
   - trace_flow_lines: 流线追踪 (均匀场直线 / 一致性阈值截停)
   - chains_to_dots: 弧长重采样
2. PolkaDocument 集成: local_extrema 特征通道 + flow_dots 布点层

全部合成图像, 无 DL 依赖.
"""

import os
import sys
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotartkit.ops.structure import (  # noqa: E402
    local_extrema_field, texture_flow_field, trace_flow_lines, chains_to_dots,
)


# ---------------------------------------------------------------------------
# local_extrema_field
# ---------------------------------------------------------------------------

def _wavy_depth(H=80, W=160, amp=0.3, n_periods=3.0):
    """沿 x 正弦深度场: d̂ 低 = h 高 (局部极大), d̂ 高 = h 低 (局部极小)."""
    x = np.linspace(0, 1, W)
    d = 0.5 + amp * np.sin(2 * np.pi * n_periods * x)
    return np.tile(d, (H, 1)).astype(np.float32)


class TestLocalExtrema:
    def test_wavy_peaks_and_valleys(self):
        """正弦场: h 极大 (d̂ 波谷) 处 field≈0, h 极小 (d̂ 波峰) 处 field≈1."""
        d = _wavy_depth()
        f = local_extrema_field(d, window=9)
        assert f.shape == d.shape and f.dtype == np.float32
        assert f.min() >= 0.0 and f.max() <= 1.0
        H, W = d.shape
        col = d[H // 2]
        troughs = [j for j in range(2, W - 2)
                   if col[j] == col[j - 2:j + 3].min()]
        peaks = [j for j in range(2, W - 2)
                 if col[j] == col[j - 2:j + 3].max()]
        assert troughs and peaks
        assert all(f[H // 2, j] < 0.1 for j in troughs), \
            f"h 极大处应≈0, got {[f[H // 2, j] for j in troughs]}"
        assert all(f[H // 2, j] > 0.9 for j in peaks), \
            f"h 极小处应≈1, got {[f[H // 2, j] for j in peaks]}"

    def test_bump_and_dip(self):
        """高斯鼓包 (h 极大) → field≈0; 高斯凹陷 (h 极小) → field≈1."""
        H, W = 80, 120
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
        d = np.full((H, W), 0.5, np.float64)
        # 近处鼓包: d̂ 下降 (h 峰) at (40, 30)
        d += -0.3 * np.exp(-(((xx - 30) / 10) ** 2 + ((yy - 40) / 10) ** 2))
        # 远处凹陷: d̂ 上升 (h 谷) at (40, 90)
        d += 0.3 * np.exp(-(((xx - 90) / 10) ** 2 + ((yy - 40) / 10) ** 2))
        f = local_extrema_field(d.astype(np.float32), window=9)
        assert f[40, 30] < 0.05, f"鼓包中心 field={f[40, 30]:.3f} 应≈0"
        assert f[40, 90] > 0.95, f"凹陷中心 field={f[40, 90]:.3f} 应≈1"

    def test_constant_neutral(self):
        """平坦场无有效极值 → 中性 0.5."""
        d = np.full((40, 60), 0.5, np.float32)
        f = local_extrema_field(d)
        assert np.allclose(f, 0.5)

    def test_window_oddization(self):
        """偶数窗口自动奇数化, 极端值不崩溃."""
        d = _wavy_depth(H=20, W=40)
        f = local_extrema_field(d, window=4)
        assert f.shape == d.shape
        f2 = local_extrema_field(d, window=1)
        assert f2.shape == d.shape


# ---------------------------------------------------------------------------
# texture_flow_field
# ---------------------------------------------------------------------------

class TestTextureFlow:
    def test_vertical_stripes(self):
        """竖条纹: 走向沿 y (顺着条纹), 一致性≈1."""
        W = 100
        x = np.arange(W)
        stripe = (0.5 + 0.5 * np.sin(2 * np.pi * x / 8.0))
        img = np.tile((stripe * 255).astype(np.uint8), (80, 1))
        fx, fy, coh = texture_flow_field(img)
        mid = slice(30, 50), slice(40, 60)   # 避开边界
        assert np.abs(fx[mid]).max() < 0.15, "竖条纹走向应无 x 分量"
        assert np.abs(np.abs(fy[mid]) - 1.0).max() < 1e-3
        assert coh[mid].min() > 0.9, f"条纹一致性应≈1, got {coh[mid].min():.3f}"

    def test_horizontal_stripes(self):
        """横条纹: 走向沿 x."""
        H = 80
        y = np.arange(H)
        stripe = (0.5 + 0.5 * np.sin(2 * np.pi * y / 8.0))
        img = np.tile((stripe * 255).astype(np.uint8)[:, None], (1, 100))
        fx, fy, coh = texture_flow_field(img)
        mid = slice(30, 50), slice(40, 60)
        assert np.abs(fy[mid]).max() < 0.15
        assert np.abs(np.abs(fx[mid]) - 1.0).max() < 1e-3
        assert coh[mid].min() > 0.9

    def test_flat_isotropic(self):
        """平坦图: 各向同性, 一致性≈0."""
        img = np.full((50, 50), 128, np.uint8)
        _, _, coh = texture_flow_field(img)
        assert coh.max() < 0.05

    def test_float_input(self):
        """float [0,1] 输入与 uint8 等价方向."""
        x = np.arange(64)
        img = np.tile(0.5 + 0.5 * np.sin(2 * np.pi * x / 8.0), (64, 1))
        fx, fy, coh = texture_flow_field(img.astype(np.float32))
        assert coh[20:40, 20:40].min() > 0.9


# ---------------------------------------------------------------------------
# trace_flow_lines / chains_to_dots
# ---------------------------------------------------------------------------

class TestFlowLines:
    def _uniform_flow(self, H=40, W=100, coherence=1.0):
        fx = np.ones((H, W), np.float32)
        fy = np.zeros((H, W), np.float32)
        coh = np.full((H, W), coherence, np.float32)
        return fx, fy, coh

    def test_straight_line_bidirectional(self):
        """均匀水平场: 从种子双向追踪, 链水平贯穿, y 恒定."""
        fx, fy, coh = self._uniform_flow()
        chains = trace_flow_lines(fx, fy, coh,
                                  seeds=np.array([[50.0, 20.0]]),
                                  step=2.0, max_len=200,
                                  min_coherence=0.3)
        assert len(chains) == 1
        c = chains[0]
        assert c[0, 0] < 2 and c[-1, 0] > 96      # 双向到达两端
        assert np.abs(c[:, 1] - 20.0).max() < 1e-6  # y 恒定
        # 弧长 ≈ 0..98 (W=100, x ∈ [0, 99), 步长 2 从 50 双向)
        seg = np.hypot(*np.diff(c, axis=0).T)
        assert seg.sum() == pytest.approx(98.0, abs=1.0)

    def test_coherence_gate(self):
        """一致性低于阈值处截停: 右半场 coherence=0 → 前向止于 x≈50."""
        fx, fy, coh = self._uniform_flow()
        coh[:, 50:] = 0.0
        chains = trace_flow_lines(fx, fy, coh,
                                  seeds=np.array([[10.0, 20.0]]),
                                  step=2.0, max_len=200,
                                  min_coherence=0.3)
        assert len(chains) == 1
        assert chains[0][-1, 0] <= 52, "前向应在低一致性边界截停"

    def test_low_coherence_seed_skipped(self):
        """低一致性种子直接跳过, 无链."""
        fx, fy, coh = self._uniform_flow(coherence=0.1)
        chains = trace_flow_lines(fx, fy, coh,
                                  seeds=np.array([[50.0, 20.0]]),
                                  min_coherence=0.3)
        assert chains == []

    def test_seed_separation_dedup(self):
        """均匀间距流线 (Jobard-Leedom): 走廊内种子被跳过, 链数受控.

        40×80 均匀水平场, 种子网格 4px (200 个), 走廊宽 16:
        不去重 → 每个种子一条贯穿线 (~40 条); 去重后 ≈ 40/16 ≈ 3 条.
        """
        fx, fy, coh = self._uniform_flow(H=40, W=80)
        sy, sx = np.mgrid[2:40:4, 2:80:4]
        seeds = np.column_stack([sx.ravel(), sy.ravel()]).astype(np.float64)
        assert len(seeds) > 50
        chains_plain = trace_flow_lines(fx, fy, coh, seeds,
                                        min_coherence=0.3)
        chains_sep = trace_flow_lines(fx, fy, coh, seeds,
                                      min_coherence=0.3,
                                      seed_separation=16.0)
        assert len(chains_plain) > 30        # 不去重: 几乎每种子一条
        assert 1 <= len(chains_sep) <= 5, \
            f"走廊 16px 内 40px 高的场应只剩 ~3 条线, got {len(chains_sep)}"
        # 去重后总弧长也应大幅下降
        def total_len(cs):
            return sum(np.hypot(*np.diff(c, axis=0).T).sum() for c in cs)
        assert total_len(chains_sep) < total_len(chains_plain) * 0.2

    def test_chains_to_dots_spacing(self):
        """弧长重采样: 直链 spacing=10 → 11 个等距点."""
        chain = np.column_stack([np.linspace(0, 100, 101),
                                 np.zeros(101)])
        pts = chains_to_dots([chain], spacing=10.0,
                             rng=np.random.default_rng(0), jitter=0.0)
        assert len(pts) == 11
        assert np.allclose(np.sort(pts[:, 0]),
                           np.arange(0, 101, 10), atol=1e-9)
        assert np.allclose(pts[:, 1], 0.0)

    def test_chains_to_dots_short_chain_dropped(self):
        """短于 spacing 的链被丢弃."""
        chain = np.column_stack([np.linspace(0, 5, 6), np.zeros(6)])
        pts = chains_to_dots([chain], spacing=10.0, jitter=0.0)
        assert len(pts) == 0

    def test_chains_to_dots_empty(self):
        pts = chains_to_dots([], spacing=10.0)
        assert pts.shape == (0, 2)


# ---------------------------------------------------------------------------
# PolkaDocument 集成: local_extrema 特征 + flow_dots 布点层
# ---------------------------------------------------------------------------

class TestDocumentIntegration:
    @pytest.fixture
    def doc(self):
        from dotartkit.gui.polka_document import PolkaDocument
        d = PolkaDocument()
        img = np.zeros((100, 140, 3), dtype=np.uint8)
        img[:] = np.linspace(10, 240, 140).astype(np.uint8)[None, :, None]
        d.load_image(img)
        return d

    def test_local_extrema_feature(self, doc):
        doc.ensure_depth("luminance")
        f = doc.get_feature("local_extrema")
        assert f.shape == doc.gray.shape
        assert f.min() >= 0.0 and f.max() <= 1.0

    def test_extrema_window_propagation(self, doc):
        """generate(extrema_window=...) 存入文档并即时作用于特征通道."""
        doc.ensure_depth("luminance")
        doc.generate(n_points=200, r_max=4.0, sigma=0.0,
                     feature="local_extrema", extrema_window=15,
                     edge_dots=False, bg_fill=False, seed=3)
        assert doc.extrema_window == 15
        # 缓存按窗口失效: 换窗口应触发重算
        _ = doc.get_feature("local_extrema")
        assert doc._extrema_cache[2] == 15

    def test_extrema_size_direction(self):
        """双斑点 d̂: 近端暗斑 (h 极大) → 特征≈0/半径大, 远端亮斑相反.

        直接构造 d̂ (绕过 normalize_depth 的百分位饱和 — 小暗斑核心
        会被裁剪成 d̂=0 平台, 而算法设计上拒绝平坦台面作极值).
        """
        from dotartkit.gui.polka_document import PolkaDocument, ACTIVATIONS
        d = PolkaDocument()
        H, W = 100, 140
        d.load_image(np.full((H, W, 3), 128, np.uint8))
        d.ensure_depth("luminance")
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
        dark = -0.3 * np.exp(-(((xx - 35) / 12) ** 2 + ((yy - 50) / 12) ** 2))
        bright = 0.3 * np.exp(-(((xx - 105) / 12) ** 2 + ((yy - 50) / 12) ** 2))
        d.d_norm = np.clip(0.5 + dark + bright, 0.0, 1.0).astype(np.float32)
        d.density = np.ones((H, W), np.float32) * 0.5   # 均匀采样场

        feat = d.get_feature("local_extrema")
        assert feat[50, 35] < 0.1, f"暗斑 (近, h 极大) 特征应≈0: {feat[50, 35]:.3f}"
        assert feat[50, 105] > 0.9, f"亮斑 (远, h 极小) 特征应≈1: {feat[50, 105]:.3f}"

        # 半径场 (power × local_extrema): 暗斑显著大于亮斑
        rng = np.random.default_rng(0)
        radius = ACTIVATIONS["power"][1](feat, 1.0, 8.0, 1.5, rng, 0.0)
        assert radius[50, 35] > radius[50, 105] * 1.5, \
            (f"暗斑半径 {radius[50, 35]:.2f} 应显著大于亮斑 "
             f"{radius[50, 105]:.2f}")
        # 采样点级: 暗斑附近的点确实大 (均匀密度场保证两端都有采样)
        d.generate(n_points=800, r_max=8.0, alpha=1.5, sigma=0.0,
                   feature="local_extrema", activation="power",
                   prune="none", edge_dots=False, bg_fill=False, seed=3)
        r_dark = [p.r for p in d.dots if np.hypot(p.x - 35, p.y - 50) < 10]
        r_bright = [p.r for p in d.dots if np.hypot(p.x - 105, p.y - 50) < 10]
        assert r_dark and r_bright
        assert np.mean(r_dark) > np.mean(r_bright) * 1.5, \
            (f"暗斑 (近) 点应显著大于亮斑 (远): "
             f"{np.mean(r_dark):.2f} vs {np.mean(r_bright):.2f}")

    def test_flow_dots_on_stripes(self, doc):
        """竖条纹图: 流线布点产出 n_flow>0, 且点沿竖直走向排列."""
        from dotartkit.gui.polka_document import PolkaDocument
        d = PolkaDocument()
        H, W = 100, 140
        x = np.arange(W)
        stripe = (128 + 100 * np.sin(2 * np.pi * x / 10.0)).astype(np.uint8)
        img = np.repeat(np.tile(stripe, (H, 1))[:, :, None], 3, axis=2)
        d.load_image(img)
        d.ensure_depth("luminance")
        n_plain = d.generate(n_points=400, r_max=4.0, sigma=0.0,
                             edge_dots=False, bg_fill=False, seed=3)["n_dots"]
        stats = d.generate(n_points=400, r_max=4.0, sigma=0.0,
                           flow_dots=True, flow_spacing=6.0,
                           flow_min_coherence=0.3,
                           edge_dots=False, bg_fill=False, seed=3)
        assert stats["n_flow"] > 20, f"条纹图流线点应>20, got {stats['n_flow']}"
        assert stats["n_dots"] == n_plain + stats["n_flow"]

    def test_flow_dots_gated_by_coherence(self):
        """平坦图 (各向同性, coherence≈0): 无流线点."""
        from dotartkit.gui.polka_document import PolkaDocument
        d = PolkaDocument()
        img = np.full((100, 140, 3), 128, np.uint8)
        d.load_image(img)
        d.ensure_depth("luminance")
        stats = d.generate(n_points=200, r_max=4.0, sigma=0.0,
                           flow_dots=True, flow_min_coherence=0.5,
                           edge_dots=False, bg_fill=False, seed=3)
        assert stats["n_flow"] == 0

    def test_flow_dots_coherence_ramp_high(self, doc):
        """线性渐变 (完全方向性纹理, coherence≈1): 高阈值仍布点."""
        doc.ensure_depth("luminance")
        stats = doc.generate(n_points=200, r_max=4.0, sigma=0.0,
                             flow_dots=True, flow_min_coherence=0.95,
                             edge_dots=False, bg_fill=False, seed=3)
        assert stats["n_flow"] > 0

    def test_stats_has_flow_key(self, doc):
        doc.ensure_depth("luminance")
        stats = doc.generate(n_points=100, r_max=3.0,
                             edge_dots=False, bg_fill=False, seed=1)
        assert "n_flow" in stats



# ---------------------------------------------------------------------------
# 结构曲线检测: 脊线 / 谷线 / 坡折线 (几何图形解析验证, 2026-12 二期)
# ---------------------------------------------------------------------------

from dotartkit.ops.structure import (  # noqa: E402
    ridge_valley_lines, depth_slope_break_lines, chain_pixels,
)


def _gaussian_ridge_depth(H=60, W=100, cx=50, sigma=6.0, amp=0.6):
    """细长高斯脊 (沿 y 的鼓包棱线): h = amp·exp(-(x-cx)²/2σ²), d̂ = 1-h."""
    x = np.arange(W, dtype=np.float64)
    h = amp * np.exp(-((x - cx) ** 2) / (2 * sigma ** 2))
    return (1.0 - np.tile(h, (H, 1))).astype(np.float32)


class TestRidgeValley:
    def test_elongated_ridge(self):
        """细长高斯脊: 脊线 = x=cx 处的竖直线, 贯穿多数行."""
        d = _gaussian_ridge_depth()
        ridge, valley = ridge_valley_lines(d)
        assert ridge.max() == 1
        ys, xs = np.where(ridge > 0)
        assert len(xs) > 30, f"脊线应贯穿多数行, got {len(xs)} px"
        assert np.abs(xs - 50).max() <= 1, \
            f"脊线应在 x=50±1, got x∈[{xs.min()},{xs.max()}]"
        assert len(set(ys.tolist())) > ridge.shape[0] * 0.5

    def test_elongated_valley(self):
        """细长高斯谷 (凹槽): 谷线 = 竖直线."""
        d = np.clip(1.0 - _gaussian_ridge_depth(), 0.0, 1.0).astype(np.float32)
        ridge, valley = ridge_valley_lines(d)
        assert valley.max() == 1
        ys, xs = np.where(valley > 0)
        assert len(xs) > 30 and np.abs(xs - 50).max() <= 1
        # 纯凹槽上无 h 局部极大的横截曲线 → 脊线基本为空
        assert np.where(ridge > 0)[0].size < 5

    def test_double_ridge_pumpkin_ribs(self):
        """双棱 (南瓜棱): 两条竖直脊线, 各在 x=30±1 / x=70±1."""
        H, W = 60, 100
        x = np.arange(W, dtype=np.float64)
        h = (0.6 * np.exp(-((x - 30) ** 2) / (2 * 6.0 ** 2))
             + 0.6 * np.exp(-((x - 70) ** 2) / (2 * 6.0 ** 2)))
        d = (1.0 - np.tile(h, (H, 1))).astype(np.float32)
        ridge, _ = ridge_valley_lines(d)
        ys, xs = np.where(ridge > 0)
        left = xs[np.abs(xs - 30) <= 1]
        right = xs[np.abs(xs - 70) <= 1]
        assert len(left) > 20 and len(right) > 20, \
            f"应检出两条棱线, left={len(left)} right={len(right)}"
        assert len(xs) - len(left) - len(right) <= 5, "不应有远离棱线的误检"

    def test_ridge_and_valley_combo(self):
        """棱 + 槽组合: 脊线在棱处, 谷线在槽处, 互不混淆."""
        H, W = 60, 100
        x = np.arange(W, dtype=np.float64)
        # 基线 0.5 + 幅度 0.3: 保证 d̂ ∈ [0.2, 0.8] 不触发裁剪
        # (clip 饱和会把高斯谷压成平台, 谷线检不出)
        h = (0.5 + 0.3 * np.exp(-((x - 30) ** 2) / (2 * 6.0 ** 2))
             - 0.3 * np.exp(-((x - 70) ** 2) / (2 * 6.0 ** 2)))
        d = np.clip(1.0 - np.tile(h, (H, 1)), 0.0, 1.0).astype(np.float32)
        ridge, valley = ridge_valley_lines(d)
        rxs = np.where(ridge > 0)[1]
        vxs = np.where(valley > 0)[1]
        assert len(rxs) > 15 and np.abs(rxs - 30).max() <= 1
        assert len(vxs) > 15 and np.abs(vxs - 70).max() <= 1

    def test_flat_empty(self):
        """平坦场: 最强曲率≈0 → 空掩码 (SNR 防护)."""
        d = np.full((40, 60), 0.5, np.float32)
        ridge, valley = ridge_valley_lines(d)
        assert ridge.max() == 0 and valley.max() == 0


class TestSlopeBreak:
    def test_depth_step(self):
        """深度台阶 (遮挡轮廓): 坡折线 = 台阶处的竖直线."""
        H, W = 60, 100
        d = np.full((H, W), 0.3, np.float32)
        d[:, 60:] = 0.7
        mask = depth_slope_break_lines(d, smooth_sigma=2.0)
        assert mask.max() == 1
        ys, xs = np.where(mask > 0)
        assert len(xs) > 30, f"坡折线应贯穿多数行, got {len(xs)} px"
        assert np.abs(xs - 60).max() <= 2, \
            f"坡折线应在 x=60±2, got x∈[{xs.min()},{xs.max()}]"

    def test_flat_empty(self):
        d = np.full((40, 60), 0.5, np.float32)
        assert depth_slope_break_lines(d).max() == 0

    def test_ridge_inflection_lines(self):
        """高斯脊的两个拐点处 |∇h| 局部极大 → 两条坡折线 (x=cx±σ)."""
        d = _gaussian_ridge_depth(cx=50, sigma=6.0)
        mask = depth_slope_break_lines(d, smooth_sigma=1.5)
        ys, xs = np.where(mask > 0)
        assert len(xs) > 20
        left = (np.abs(xs - 44) <= 2).sum()   # 拐点在 x = cx±σ = 44/56
        right = (np.abs(xs - 56) <= 2).sum()
        assert left > 10 and right > 10, \
            f"应在两拐点各检出一条线, left={left} right={right}"


class TestChainPixels:
    def test_straight_line_single_chain(self):
        """竖直 1px 线 → 单链, 有序贯穿."""
        mask = np.zeros((30, 20), np.uint8)
        mask[2:28, 10] = 1
        chains = chain_pixels(mask, min_len=4)
        assert len(chains) == 1
        c = chains[0]
        assert len(c) == 26
        # 有序: y 单调 (端点游走从头到尾)
        dy = np.diff(c[:, 1])
        assert (dy > 0).all() or (dy < 0).all()
        assert np.abs(c[:, 0] - 10).max() == 0

    def test_l_shape_single_chain(self):
        """L 形折线 → 单链穿过拐角."""
        mask = np.zeros((30, 30), np.uint8)
        mask[5:25, 5] = 1     # 竖段: 20 px
        mask[24, 5:20] = 1    # 横段: 15 px (拐角共享)
        chains = chain_pixels(mask, min_len=4)
        assert len(chains) == 1
        assert len(chains[0]) == 20 + 15 - 1

    def test_two_parallel_lines(self):
        mask = np.zeros((30, 30), np.uint8)
        mask[5:25, 5] = 1
        mask[5:25, 20] = 1
        chains = chain_pixels(mask, min_len=4)
        assert len(chains) == 2
        assert all(len(c) == 20 for c in chains)

    def test_closed_ring(self):
        """闭合环 (无端点) → 环游走覆盖全部环像素."""
        yy, xx = np.mgrid[0:30, 0:30]
        r = np.hypot(yy - 15, xx - 15)
        mask = (np.abs(r - 10) < 0.5).astype(np.uint8)
        chains = chain_pixels(mask, min_len=4)
        total = sum(len(c) for c in chains)
        n_ring = int(mask.sum())
        assert total == n_ring, f"环应被完整游走: {total}/{n_ring}"

    def test_short_speck_dropped(self):
        mask = np.zeros((20, 20), np.uint8)
        mask[5, 5] = 1
        mask[10, 10] = 1
        assert chain_pixels(mask, min_len=4) == []

    def test_empty_mask(self):
        assert chain_pixels(np.zeros((10, 10), np.uint8)) == []

    def test_ridge_mask_chainable_end_to_end(self):
        """端到端: 高斯脊掩码 → 链化 → 弧长布点沿线分布."""
        d = _gaussian_ridge_depth()
        ridge, _ = ridge_valley_lines(d)
        chains = chain_pixels(ridge, min_len=4)
        assert chains, "脊线掩码应可链化"
        pts = chains_to_dots(chains, spacing=5.0,
                             rng=np.random.default_rng(0), jitter=0.0)
        assert len(pts) > 10
        assert np.abs(pts[:, 0] - 50).max() <= 1.0, "布点应贴着脊线"


class TestStructureLinesIntegration:
    def _ribbed_doc(self):
        from dotartkit.gui.polka_document import PolkaDocument
        d = PolkaDocument()
        H, W = 80, 120
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
        h = np.zeros((H, W))
        for cx in (30, 60, 90):
            h += 0.5 * np.exp(-((xx - cx) ** 2) / (2 * 6.0 ** 2))
        d.load_image(np.full((H, W, 3), 128, np.uint8))
        d.ensure_depth("luminance")
        d.d_norm = np.clip(1.0 - h, 0.0, 1.0).astype(np.float32)
        d.density = np.ones((H, W), np.float32) * 0.5
        return d

    def test_registry(self):
        from dotartkit.gui.polka_document import STRUCTURE_SOURCES
        assert set(STRUCTURE_SOURCES) == {"none", "ridges", "valleys",
                                          "slope_break", "all"}

    def test_ridge_dots_generated(self):
        """棱形表面: structure_lines='ridges' 沿棱线布点 (末尾 n_line 个)."""
        d = self._ribbed_doc()
        stats = d.generate(n_points=400, r_max=6.0, sigma=0.0,
                           feature="depth", structure_lines="ridges",
                           line_spacing=5.0,
                           edge_dots=False, bg_fill=False, seed=3)
        assert stats["n_line"] > 10, f"棱线应布出结构点, got {stats['n_line']}"
        ridge_dots = [(p.x, p.y) for p in d.dots[-stats["n_line"]:]
                      if p.role == "fg"]
        near = sum(1 for (x, _) in ridge_dots
                   if min(abs(x - c) for c in (30, 60, 90)) <= 1.5)
        assert near >= len(ridge_dots) * 0.8, \
            f"结构点应贴棱线: {near}/{len(ridge_dots)}"

    def test_none_gives_zero(self):
        d = self._ribbed_doc()
        stats = d.generate(n_points=100, r_max=4.0, sigma=0.0,
                           structure_lines="none",
                           edge_dots=False, bg_fill=False, seed=3)
        assert stats["n_line"] == 0

    def test_unknown_source_raises(self):
        d = self._ribbed_doc()
        with pytest.raises(ValueError):
            d.generate(structure_lines="creases")

    def test_all_sources(self):
        d = self._ribbed_doc()
        stats = d.generate(n_points=200, r_max=5.0, sigma=0.0,
                           structure_lines="all", line_spacing=6.0,
                           edge_dots=False, bg_fill=False, seed=3)
        assert stats["n_line"] > 0
        assert "n_line" in stats
