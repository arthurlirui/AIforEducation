"""test_gui_polka.py — 桌面编辑器核心层 (PolkaDocument) 单元测试.

不依赖 tkinter / 显示器; 全部测试用合成图像, 不加载 YOLO26 权重
(深度后端用 luminance 伪深度), 保证可在任何环境运行.
YOLO26 后端仅做注册表存在性检查.
"""

import os
import sys
import cv2
import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotartkit.gui.polka_document import (  # noqa: E402
    PolkaDocument, Dot, DEPTH_BACKENDS, ACTIVATIONS, FEATURES, FILTERS,
)
from dotartkit.ops.depth import DEPTH_PALETTES  # noqa: E402


@pytest.fixture
def doc():
    """合成测试图: 左半暗 (近) 右半亮 (远) 的渐变."""
    d = PolkaDocument()
    img = np.zeros((120, 160, 3), dtype=np.uint8)
    # x 方向亮度渐变: 暗=近 (luminance 后端), 亮=远
    grad = np.linspace(10, 240, 160).astype(np.uint8)
    img[:] = grad[None, :, None]
    d.load_image(img)
    return d


# ---------------------------------------------------------------------------
# 注册表
# ---------------------------------------------------------------------------

class TestRegistries:
    def test_depth_backends(self):
        assert set(DEPTH_BACKENDS) == {"yolo26", "luminance"}
        assert DEPTH_BACKENDS["yolo26"][1] is True       # needs DL
        assert DEPTH_BACKENDS["luminance"][1] is False

    def test_activations(self):
        # 4 经典 + 2 几何感知 (曲率) + 4 再编辑映射 (log/cosine/step/inverse)
        # + 1 深度取余波纹 (mod_wave) = 11
        assert set(ACTIVATIONS) == {"power", "linear", "sigmoid", "sqrt",
                                    "curvature", "depth_curv",
                                    "log", "cosine", "step", "inverse",
                                    "mod_wave"}
        for key, (desc, fn) in ACTIVATIONS.items():
            assert callable(fn) and desc

    def test_features(self):
        # 6 原有 + 2 (axis_extrema / depth_modulo) + 1 (local_extrema) = 9
        assert set(FEATURES) == {"depth", "luminance", "curvature",
                                 "gradient", "gaussian_curv", "hybrid",
                                 "axis_extrema", "depth_modulo",
                                 "local_extrema"}
        for key, desc in FEATURES.items():
            assert isinstance(desc, str) and desc

    def test_filters(self):
        assert set(FILTERS) == {"none", "overlap", "min_dist", "density"}


# ---------------------------------------------------------------------------
# 图像加载与深度
# ---------------------------------------------------------------------------

class TestLoadAndDepth:
    def test_load_ndarray(self, doc):
        assert doc.size == (160, 120)
        assert doc.image is not None and doc.gray is not None

    def test_load_from_path(self, tmp_path):
        p = tmp_path / "t.png"
        Image.fromarray(np.full((40, 50, 3), 128, np.uint8)).save(p)
        d = PolkaDocument()
        d.load_image(str(p))
        assert d.size == (50, 40)

    def test_load_resizes_long_edge(self):
        d = PolkaDocument()
        big = np.zeros((2000, 3000, 3), np.uint8)
        d.load_image(big, target_long_edge=512)
        assert max(d.size) <= 512

    def test_ensure_depth_luminance(self, doc):
        doc.ensure_depth("luminance", semantic_aware=True)
        assert doc.d_norm is not None and doc.density is not None
        assert doc.fg_mask is not None
        # 伪深度: 暗(左, x≈0)应近 → d_norm 小
        assert doc.d_norm[60, 5] < 0.3
        assert doc.d_norm[60, 155] > 0.7

    def test_ensure_depth_cached(self, doc):
        doc.ensure_depth("luminance")
        d1 = doc.depth_raw
        doc.ensure_depth("luminance")   # 第二次应跳过重算
        assert doc.depth_raw is d1

    def test_ensure_depth_semantic_aware_recompute(self, doc):
        """P1 回归: 切换 semantic_aware 开关必须触发重算 (fg_mask 不滞留)."""
        doc.ensure_depth("luminance", semantic_aware=False)
        d1 = doc.depth_raw
        doc.ensure_depth("luminance", semantic_aware=True)   # 开关变化 → 重算
        assert doc.depth_raw is not d1
        d2 = doc.depth_raw
        doc.ensure_depth("luminance", semantic_aware=True)   # 开关不变 → 跳过
        assert doc.depth_raw is d2

    def test_unknown_backend(self, doc):
        with pytest.raises(ValueError):
            doc.ensure_depth("miDaS_v3")

    def test_no_image_raises(self):
        with pytest.raises(RuntimeError):
            PolkaDocument().ensure_depth("luminance")


# ---------------------------------------------------------------------------
# 生成 (四类算法全组合)
# ---------------------------------------------------------------------------

class TestGenerate:
    def test_basic_generate(self, doc):
        doc.ensure_depth("luminance")
        stats = doc.generate(n_points=800, r_max=3.0,
                             activation="power", prune="none")
        assert stats["n_dots"] == len(doc.dots) > 100
        assert stats["r_min"] >= 0.3
        assert stats["r_max"] <= 3.0 * 1.1 + 1e-6
        # 暗侧 (近) 的点应比亮侧 (远) 大
        left = [d.r for d in doc.dots if d.x < 80 and d.role == "fg"]
        right = [d.r for d in doc.dots if d.x >= 80 and d.role == "fg"]
        if left and right:
            assert np.mean(left) > np.mean(right)

    @pytest.mark.parametrize("activation", list(ACTIVATIONS))
    def test_all_activations(self, doc, activation):
        doc.ensure_depth("luminance")
        stats = doc.generate(n_points=500, r_max=3.0,
                             activation=activation, seed=7)
        assert stats["n_dots"] > 50

    @pytest.mark.parametrize("prune", list(FILTERS))
    def test_all_filters(self, doc, prune):
        doc.ensure_depth("luminance")
        stats = doc.generate(n_points=600, r_max=3.0, prune=prune,
                             prune_gap=1.0, seed=7)
        assert stats["n_dots"] > 50

    def test_overlap_prune_reduces_dots(self, doc):
        doc.ensure_depth("luminance")
        n_none = doc.generate(n_points=800, prune="none")["n_dots"]
        n_pruned = doc.generate(n_points=800, prune="overlap",
                                prune_gap=2.0)["n_dots"]
        assert n_pruned < n_none

    def test_roles_after_filter(self, doc):
        # 滤除后 roles 必须与点对齐 (长度一致且取值合法)
        doc.ensure_depth("luminance")
        doc.generate(n_points=600, r_max=3.0, prune="min_dist", prune_gap=3.0)
        assert all(d.role in ("fg", "bg", "edge") for d in doc.dots)

    def test_edge_and_bg_dots(self, doc):
        # 渐变底图无边缘 → 画一个亮方块制造 Canny 边缘
        doc.image[40:80, 60:100] = 255
        doc.gray = cv2.cvtColor(doc.image, cv2.COLOR_RGB2GRAY)
        doc.ensure_depth("luminance")
        doc.generate(n_points=300, r_max=2.0, edge_dots=True, bg_fill=True,
                     bg_spacing=6.0)
        roles = {d.role for d in doc.dots}
        assert "edge" in roles
        assert "bg" in roles

    def test_seed_determinism(self, doc):
        doc.ensure_depth("luminance")
        a = doc.generate(n_points=400, seed=123)["n_dots"]
        pts_a = [(round(d.x, 3), round(d.y, 3), round(d.r, 3))
                 for d in doc.dots]
        doc.generate(n_points=400, seed=123)
        pts_b = [(round(d.x, 3), round(d.y, 3), round(d.r, 3))
                 for d in doc.dots]
        assert pts_a == pts_b

    def test_generate_without_depth_raises(self, doc):
        with pytest.raises(RuntimeError):
            doc.generate()


# ---------------------------------------------------------------------------
# 新特征通道: x/y 方向深度最值包络 + 深度取余 (2026-12)
# ---------------------------------------------------------------------------

class TestModuloAxisFeatures:
    """axis_extrema / depth_modulo 特征 + mod_wave 映射的文档级行为."""

    def test_axis_extrema_feature_gradient(self, doc):
        """水平渐变: 每列深度恒定 → t_col≡0 → 包络场全 0."""
        doc.ensure_depth("luminance")
        f = doc.get_feature("axis_extrema")
        assert f.shape == doc.gray.shape
        assert f.min() >= 0.0 and f.max() <= 1.0
        assert np.allclose(f, 0.0, atol=1e-6)

    def test_axis_extrema_feature_2d(self, doc):
        """二维变化深度: 列/行近端包络处为 0, 内部远离包络处 > 0."""
        doc.ensure_depth("luminance")
        H, W = doc.gray.shape
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
        doc.d_norm = ((yy / (H - 1) + xx / (W - 1)) / 2).astype(np.float32)
        f = doc.get_feature("axis_extrema")   # 覆盖 d_norm → 缓存失效重算
        # 第一行 (每列近端) 与第一列 (每行近端) 均在包络上 → 0
        assert np.allclose(f[0, :], 0.0, atol=1e-6)
        assert np.allclose(f[:, 0], 0.0, atol=1e-6)
        # 内部像素远离两端包络 → > 0.1
        assert f[H // 2, W // 2] > 0.1

    def test_depth_modulo_sawtooth(self, doc):
        """渐变深度 + 周期 0.125: 余数场沿 x 为锯齿, 8 次大跳变."""
        doc.ensure_depth("luminance")
        f = doc.get_feature("depth_modulo")
        assert f.shape == doc.gray.shape
        assert f.min() >= 0.0 and f.max() < 1.0
        row = f[60]
        jumps = (np.abs(np.diff(row)) > 0.5).sum()
        assert jumps == 8, f"0.125 周期在 [0,1] 深度应有 8 次跳变 (含饱和端), got {jumps}"

    def test_mod_period_propagation(self, doc):
        """generate(mod_period=...) 存入文档并即时作用于 depth_modulo 通道."""
        doc.ensure_depth("luminance")
        doc.generate(n_points=300, r_max=4.0, sigma=0.0,
                     feature="depth_modulo", activation="power",
                     mod_period=0.25, edge_dots=False, bg_fill=False,
                     seed=3)
        assert doc.mod_period == 0.25
        f = doc.get_feature("depth_modulo")
        jumps = (np.abs(np.diff(f[60])) > 0.5).sum()
        assert jumps == 4, f"0.25 周期应有 4 次跳变 (含饱和端), got {jumps}"
        # 再改周期: 0.5 → 2 次跳变 (0.5 与饱和端 1.0)
        doc.generate(n_points=300, r_max=4.0, sigma=0.0,
                     feature="depth_modulo", activation="power",
                     mod_period=0.5, edge_dots=False, bg_fill=False,
                     seed=3)
        f = doc.get_feature("depth_modulo")
        assert (np.abs(np.diff(f[60])) > 0.5).sum() == 2

    def test_mod_wave_ripple(self, doc):
        """mod_wave: 半径沿深度方向非单调 (余数波纹), power 则单调衰减."""
        doc.ensure_depth("luminance")
        common = dict(n_points=1200, r_max=6.0, sigma=0.0, prune="none",
                      edge_dots=False, bg_fill=False, seed=3)

        def bin_means():
            xs = [d.x for d in doc.dots if d.role == "fg"]
            rs = [d.r for d in doc.dots if d.role == "fg"]
            bins = [[] for _ in range(16)]
            for x, r in zip(xs, rs):
                bins[min(int(x / 160 * 16), 15)].append(r)
            return [np.mean(b) for b in bins if b]

        doc.generate(activation="power", **common)
        power_means = bin_means()
        # power: 沿 x (远) 单调递减趋势
        assert power_means[0] > power_means[-1]
        # 无内部峰: 相邻差分大部分为负
        power_diffs = np.diff(power_means)
        assert (power_diffs < 0).mean() >= 0.7

        doc.generate(activation="mod_wave", mod_period=0.25, **common)
        wave_means = bin_means()
        assert wave_means[0] > wave_means[-1]      # 仍保持近大远小基线
        wave_diffs = np.diff(wave_means)
        # 余数波纹: 至少出现一次 "上升后下降" 的内部峰
        peaks = ((wave_diffs[:-1] > 0) & (wave_diffs[1:] < 0)).sum()
        assert peaks >= 1, f"mod_wave 应有内部波峰, got {peaks}"

    def test_remap_mod_wave(self, doc):
        """remap_radii 支持 mod_wave + mod_period, 且可撤销."""
        doc.ensure_depth("luminance")
        doc.generate(n_points=300, r_max=4.0, sigma=0.0,
                     edge_dots=False, bg_fill=False, seed=3)
        r_before = [d.r for d in doc.dots]
        n = doc.remap_radii("mod_wave", feature="depth",
                            r_min=1.0, r_max=8.0, sigma=0.0,
                            mod_period=0.2)
        assert n == len(doc.dots)
        assert [d.r for d in doc.dots] != r_before
        assert doc.mod_period == 0.2
        assert doc.undo()
        assert [d.r for d in doc.dots] == r_before


# ---------------------------------------------------------------------------
# 边缘/背景点半径参数化 (P5)
# ---------------------------------------------------------------------------

class TestRadiusParams:
    @staticmethod
    def _make_edges(doc):
        # 亮方块制造 Canny 边缘 (与 test_edge_and_bg_dots 相同手法)
        doc.image[40:80, 60:100] = 255
        doc.gray = cv2.cvtColor(doc.image, cv2.COLOR_RGB2GRAY)
        doc.ensure_depth("luminance")

    def test_edge_dot_radius(self, doc):
        self._make_edges(doc)
        doc.generate(n_points=200, r_max=2.0, edge_dots=True, bg_fill=False,
                     edge_dot_radius=2.5, seed=3)
        edge_rs = [d.r for d in doc.dots if d.role == "edge"]
        assert edge_rs, "应有边缘点"
        assert all(r == 2.5 for r in edge_rs)

    def test_bg_dot_radius_constant(self, doc):
        # jitter=(1.0,1.0) → 背景点半径恒等于 bg_dot_radius
        doc.ensure_depth("luminance")
        doc.generate(n_points=200, r_max=2.0, edge_dots=False, bg_fill=True,
                     bg_spacing=6.0, bg_dot_radius=3.0,
                     bg_radius_jitter=(1.0, 1.0), seed=3)
        bg_rs = [d.r for d in doc.dots if d.role == "bg"]
        assert bg_rs, "应有背景点"
        assert all(r == 3.0 for r in bg_rs)

    def test_bg_radius_jitter_bounds(self, doc):
        doc.ensure_depth("luminance")
        doc.generate(n_points=200, r_max=2.0, edge_dots=False, bg_fill=True,
                     bg_spacing=6.0, bg_dot_radius=2.0,
                     bg_radius_jitter=(0.8, 1.2), seed=3)
        bg_rs = [d.r for d in doc.dots if d.role == "bg"]
        assert bg_rs and all(1.6 <= r <= 2.4 for r in bg_rs)

    def test_defaults_unchanged(self, doc):
        """P5 回归: 默认值保持旧行为 (边缘 1.3, 背景 ~1.0·U(0.7,1.3)),
        且显式传默认参数与缺省调用逐点一致."""
        self._make_edges(doc)
        doc.generate(n_points=200, r_max=2.0, edge_dots=True, bg_fill=True,
                     bg_spacing=6.0, seed=3)
        dots_default = [(d.x, d.y, d.r, d.role) for d in doc.dots]
        edge_rs = [d.r for d in doc.dots if d.role == "edge"]
        bg_rs = [d.r for d in doc.dots if d.role == "bg"]
        assert edge_rs and all(r == 1.3 for r in edge_rs)
        assert bg_rs and all(0.7 <= r <= 1.3 for r in bg_rs)
        # 显式传默认值 → 与缺省调用逐点一致
        doc.generate(n_points=200, r_max=2.0, edge_dots=True, bg_fill=True,
                     bg_spacing=6.0, seed=3, edge_dot_radius=1.3,
                     bg_dot_radius=1.0, bg_radius_jitter=(0.7, 1.3))
        dots_explicit = [(d.x, d.y, d.r, d.role) for d in doc.dots]
        assert dots_explicit == dots_default


# ---------------------------------------------------------------------------
# 特征通道方向性: 低值 = 大点 (S1/S2/S3 回归)
# ---------------------------------------------------------------------------

class TestFeatureDirections:
    """全部 6 通道的方向性半径测试.

    用平滑圆顶图 (中心暗=近=凸): d̂ = (r/R)², 中心 r=0 处
    - depth:       d̂=0 (近)         → 低值 → 大点
    - luminance:   暗               → 低值 → 大点
    - curvature:   凸顶 κ>0 最大     → (1-κ)/2 低 → 大点
    - gaussian_curv: 球顶 K>0 最大   → (1-K)/2 低 → 大点
    - hybrid:      近 + 凸          → 低值 → 大点
    - gradient:    平坦 (∇d̂=0)      → 低值 → 大点
    故标准 power 激活下, 6 通道在中心圆域的点半径均值都应大于外围环带.
    """

    @pytest.fixture
    def dome_doc(self):
        H, W = 120, 160
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.hypot(xx - W / 2, yy - H / 2)
        R = 100.0
        gray = (255 * np.clip(r / R, 0, 1) ** 2).astype(np.uint8)
        img = np.stack([gray] * 3, axis=-1)
        d = PolkaDocument()
        d.load_image(img)
        d.ensure_depth("luminance")
        return d

    @staticmethod
    def _region_mean_radius(doc, r_lo, r_hi):
        cx, cy = 80.0, 60.0
        rs = [d.r for d in doc.dots
              if r_lo <= np.hypot(d.x - cx, d.y - cy) <= r_hi]
        return float(np.mean(rs)) if rs else 0.0

    @pytest.mark.parametrize("feature", [
        "depth", "luminance", "curvature",
        "gradient", "gaussian_curv", "hybrid",
    ])
    def test_low_value_gets_big_dots(self, dome_doc, feature):
        dome_doc.generate(n_points=800, r_max=6.0, sigma=0.0,
                          activation="power", feature=feature,
                          prune="none", edge_dots=False,
                          bg_fill=False, seed=11)
        center = self._region_mean_radius(dome_doc, 0.0, 25.0)
        annulus = self._region_mean_radius(dome_doc, 60.0, 85.0)
        assert center > annulus, \
            f"{feature}: 中心 (低特征值) 半径均值 {center:.2f} " \
            f"应大于外围 {annulus:.2f} (低值=大点约定)"


# ---------------------------------------------------------------------------
# 编辑操作 + undo/redo
# ---------------------------------------------------------------------------

class TestEditing:
    def _ready(self, doc):
        doc.ensure_depth("luminance")
        doc.generate(n_points=400, seed=3)

    def test_find_dot_hit(self, doc):
        self._ready(doc)
        d = doc.dots[10]
        assert doc.find_dot(d.x, d.y) == 10
        assert doc.find_dot(d.x + d.r * 0.5, d.y) == 10

    def test_find_dot_miss(self, doc):
        self._ready(doc)
        assert doc.find_dot(-100, -100) is None

    def test_delete_dot(self, doc):
        self._ready(doc)
        n = len(doc.dots)
        doc.delete_dot(0)
        assert len(doc.dots) == n - 1
        assert doc.undo() and len(doc.dots) == n
        assert doc.redo() and len(doc.dots) == n - 1

    def test_delete_dots_in_circle(self, doc):
        self._ready(doc)
        n = len(doc.dots)
        removed = doc.delete_dots_in_circle(80, 60, 20)
        assert removed > 0 and len(doc.dots) == n - removed
        assert doc.undo() and len(doc.dots) == n

    def test_move_and_commit(self, doc):
        self._ready(doc)
        doc.add_dot(50, 60, 2.0)          # 加一个标记点 (索引 = -1)
        old = (50.0, 60.0)
        doc.begin_edit()                  # 交互编辑开始: 快照
        doc.move_dot(-1, 10, 10)
        doc.end_edit(changed=True)        # 提交
        assert (doc.dots[-1].x, doc.dots[-1].y) == (10, 10)
        assert doc.undo()                 # 回到移动前
        assert (doc.dots[-1].x, doc.dots[-1].y) == old
        assert doc.redo()
        assert (doc.dots[-1].x, doc.dots[-1].y) == (10, 10)

    def test_resize_dot(self, doc):
        self._ready(doc)
        doc.resize_dot(0, 9.5)
        assert doc.dots[0].r == 9.5
        doc.resize_dot(0, -5)             # clamp
        assert doc.dots[0].r == 0.3

    def test_set_dot_role(self, doc):
        self._ready(doc)
        doc.set_dot_role(0, "bg")
        assert doc.dots[0].role == "bg"
        doc.set_dot_role(0, "bogus")      # 非法角色被忽略
        assert doc.dots[0].role == "bg"

    def test_add_dot(self, doc):
        self._ready(doc)
        n = len(doc.dots)
        doc.add_dot(33, 44, 5.0, "fg")
        assert len(doc.dots) == n + 1
        last = doc.dots[-1]
        assert (last.x, last.y, last.r, last.role) == (33, 44, 5.0, "fg")
        assert doc.undo() and len(doc.dots) == n

    def test_undo_redo_stacks(self, doc):
        self._ready(doc)
        doc.undo()   # 撤销 _ready 的 generate 记录, 使栈底为空
        doc._undo_stack.clear()
        n0 = len(doc.dots)
        doc.add_dot(1, 1, 2)
        doc.add_dot(2, 2, 2)
        assert len(doc.dots) == n0 + 2
        assert doc.undo() and doc.undo()
        assert len(doc.dots) == n0
        assert not doc.undo()             # 栈空
        assert doc.redo() and doc.redo()
        assert len(doc.dots) == n0 + 2
        assert not doc.redo()

    def test_edit_after_generate_history(self, doc):
        # generate 会 push 历史 → undo 回到生成前的点集
        self._ready(doc)
        n = len(doc.dots)
        doc.generate(n_points=200, seed=9)
        assert len(doc.dots) != n
        assert doc.undo() and len(doc.dots) == n


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------

class TestRender:
    def _ready(self, doc):
        doc.ensure_depth("luminance")
        doc.generate(n_points=400, seed=5)

    @pytest.mark.parametrize("palette", list(DEPTH_PALETTES))
    def test_all_palettes(self, doc, palette):
        self._ready(doc)
        out = doc.render(palette=palette)
        assert out.shape == (120, 160, 3)
        assert out.dtype == np.uint8
        pal = DEPTH_PALETTES[palette]
        bg_rgb = pal["bg"][::-1]
        # 画布背景色必须出现 (未被点完全覆盖)
        assert (out == np.array(bg_rgb)).any()

    def test_render_respects_delete(self, doc):
        self._ready(doc)
        out_before = doc.render()
        # 找一个非背景像素的点删掉, 该处应变回背景色 (大概率)
        doc.delete_dot(0)
        out_after = doc.render()
        assert not np.array_equal(out_before, out_after)

    def test_render_role_visibility(self, doc):
        self._ready(doc)
        full = doc.render()
        part = doc.render(dot_roles_visible={"fg"})
        # 只画 fg 时, 被删角色覆盖的像素应为背景色
        pal = DEPTH_PALETTES["black_red"]
        bg_rgb = np.array(pal["bg"][::-1])
        assert (part == bg_rgb).all(axis=2).sum() >= \
               (full == bg_rgb).all(axis=2).sum()

    def test_render_no_image_raises(self):
        with pytest.raises(RuntimeError):
            PolkaDocument().render()


# ---------------------------------------------------------------------------
# YOLO26 后端 (仅注册检查, 不加载权重)
# ---------------------------------------------------------------------------

class TestYoloBackend:
    def test_registered_but_not_required(self):
        assert "yolo26" in DEPTH_BACKENDS
        # 不实际调用 ensure_depth("yolo26") — 需要权重文件与 GPU,
        # 端到端验证由 scripts/run_gui_e2e.py 覆盖.
