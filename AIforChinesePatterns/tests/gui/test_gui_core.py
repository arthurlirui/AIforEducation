"""GUI 核心逻辑测试: imio / pipeline 预处理 / fill 填色 / 集成链路.

不启动 tkinter 主循环——只测 GUI 背后的纯函数与状态对象;
app.py 的 PatternApp 用无头实例化冒烟（ withdrawn 窗口）。
"""

import json
import math
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from fcp.gui.imio import imread_, imwrite_, imread_required
from fcp.gui.pipeline import PreprocessParams, preprocess, THRESH_MODES
from fcp.gui.fill import FillState, render_fill, PALETTES, _darken
from fcp.decompose import decompose_mask


# ----------------------------------------------------------------------
# 测试素材: 白底黑线"团花"线稿（模拟真实扫描线稿, 与宝相花同构但用
# 描边线而非实心块——因为 EFD 分解的是实心部件, 预处理需先闭运算把
# 线条围合的区域填实; 这里直接造实心版 + 线稿版两份）
# ----------------------------------------------------------------------
def _baoxiang_parts(size=320, line=False, line_w=3):
    """生成宝相花图。line=True 时输出白底黑线稿, False 输出白底实心部件。

    线稿模式在更大的画布上画同样几何（部件间隙 > 2*line_w, 腐蚀后
    描边才是真正的环）, 两种模式返回的参考掩膜几何一致。
    """
    k = size / 256.0
    if line:
        size = size + 2 * (line_w * 4)
        k = k * size / (size - 2 * (line_w * 4))  # 保持部件几何不变
    mask = np.zeros((size, size), dtype=bool)
    yy, xx = np.mgrid[0:size, 0:size]
    cx = cy = size / 2
    r = np.hypot(xx - cx, yy - cy)
    mask[r < 30 * k] = True
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        px, py = cx + 58 * k * math.cos(a), cy + 58 * k * math.sin(a)
        dx, dy = xx - px, yy - py
        la = math.radians(-ang)
        ux = dx * math.cos(la) - dy * math.sin(la)
        uy = dx * math.sin(la) + dy * math.cos(la)
        mask |= (ux / (22 * k)) ** 2 + (uy / (12 * k)) ** 2 <= 1
    for ang in range(22, 360, 45):
        a = math.radians(ang)
        px, py = cx + 100 * k * math.cos(a), cy + 100 * k * math.sin(a)
        mask |= np.hypot(xx - px, yy - py) < 9 * k
    for ang in (45, 135, 225, 315):
        a = math.radians(ang)
        px, py = cx + 104 * k * math.cos(a), cy + 104 * k * math.sin(a)
        mask |= np.hypot(xx - px, yy - py) < 16 * k
    if not line:
        img = np.full((size, size, 3), 255, np.uint8)
        img[mask] = (40, 40, 40)
        return img, mask
    # 线稿: 实心区域收缩出描边（腐蚀核半径 line_w; 部件间隙须 > 2*line_w）
    inner = cv2.erode(
        mask.astype(np.uint8), np.ones((line_w * 2 + 1,) * 2, np.uint8))
    outline = mask & ~inner.astype(bool)
    img = np.full((size, size, 3), 255, np.uint8)
    img[outline] = (30, 30, 30)
    return img, mask


class TestImio:
    def test_round_trip_chinese_path(self, tmp_path: Path):
        """中文路径读写（Windows cv2.imread 的经典坑）。"""
        img = np.full((16, 16, 3), 128, np.uint8)
        p = tmp_path / "纹样目录" / "团花.png"
        assert imwrite_(p, img)
        got = imread_(p)
        assert got is not None and got.shape == (16, 16, 3)
        assert np.array_equal(got, img)

    def test_read_missing(self, tmp_path):
        assert imread_(tmp_path / "nope.png") is None
        with pytest.raises(FileNotFoundError):
            imread_required(tmp_path / "nope.png")

    def test_read_empty_file(self, tmp_path):
        p = tmp_path / "empty.png"
        p.write_bytes(b"")
        assert imread_(p) is None


class TestPipeline:
    def test_solid_parts_inverted(self):
        """实心部件图（白底深色部件）: invert 后部件成为前景。"""
        img, mask_ref = _baoxiang_parts()
        m = preprocess(img, PreprocessParams(invert=True, thresh_mode="otsu",
                                             blur_kind="none"))
        # 前景应基本等于参考部件掩膜（Otsu 阈值可能吃掉抗锯齿边缘, 宽松比对）
        inter = (m & mask_ref).sum()
        union = (m | mask_ref).sum()
        assert inter / union > 0.9

    def test_solid_parts_direct(self):
        """实心部件图不反色: 前景=白背景, IoU 仍应稳定（模式对偶）。"""
        img, mask_ref = _baoxiang_parts()
        m = preprocess(img, PreprocessParams(invert=False, thresh_mode="otsu",
                                             blur_kind="none"))
        # 不反色 → 前景是大背景; 只要互为补集即可
        assert (m == ~mask_ref).mean() > 0.9

    def test_line_art_needs_fill_holes(self):
        """线稿（白底黑描边）: 孔洞填充把描边围合区域补实后才可分解。

        闭运算只能补 ≤核尺寸的小缝, 环内几十像素的大洞必须用
        flood-fill 孔洞填充; 这是线稿工作流与实心图工作流的关键差异。
        """
        img, mask_ref = _baoxiang_parts(line=True)
        # 无处理: 前景只是描边环（面积 ~20% 参考值）
        m_raw = preprocess(img, PreprocessParams(invert=True, thresh_mode="otsu",
                                                 blur_kind="none"))
        assert m_raw.sum() < mask_ref.sum() * 0.5
        # 闭运算补不了大洞
        m_closed = preprocess(img, PreprocessParams(
            invert=True, thresh_mode="otsu", blur_kind="none", morph_close=7))
        assert m_closed.sum() < mask_ref.sum() * 0.5
        # 孔洞填充: 围合区域补实
        m_filled = preprocess(img, PreprocessParams(
            invert=True, thresh_mode="otsu", blur_kind="none", fill_holes=True))
        inter = (m_filled & mask_ref).sum()
        union = (m_filled | mask_ref).sum()
        assert inter / union > 0.85

    def test_fill_holes_noop_on_solid(self):
        """实心图开孔洞填充不应改变结果（无洞可填）。"""
        img, mask_ref = _baoxiang_parts(size=160)
        a = preprocess(img, PreprocessParams(invert=True, thresh_mode="otsu",
                                             blur_kind="none"))
        b = preprocess(img, PreprocessParams(invert=True, thresh_mode="otsu",
                                             blur_kind="none", fill_holes=True))
        assert np.array_equal(a, b)

    def test_fill_holes_seeds_whole_border(self):
        """四角全为前景、外部背景只接边中段时仍能正确区分内外。

        修复前只从四角播种: 四角是前景 → 无种子 → 全部背景被误判为
        孔洞, 整幅变实心。
        """
        img = np.full((32, 32), 255, np.uint8)
        img[0, 0] = img[0, 31] = img[31, 0] = img[31, 31] = 0    # 四角前景
        img[8:25, 8:25] = 0                                       # 实心方块
        img[12:21, 12:21] = 255                                   # 中央挖洞
        m = preprocess(img, PreprocessParams(
            invert=True, thresh_mode="manual", threshold=128,
            blur_kind="none", fill_holes=True))
        assert m[16, 16]                      # 洞被填充
        assert not m[0, 16]                   # 边中段外部背景保持背景
        assert not m[4, 4]                    # 方块外背景保持背景
        assert m[0, 0] and m[31, 31]          # 前景不变

    def test_fill_holes_all_border_foreground_noop(self):
        """整条边界都是前景时外部背景不可达, 跳过填充（防整幅变实心）。"""
        img = np.full((32, 32), 255, np.uint8)
        img[0, :] = img[-1, :] = 0            # 实心边框环
        img[:, 0] = img[:, -1] = 0
        img[12:21, 12:21] = 0                 # 中央独立方块
        base = preprocess(img, PreprocessParams(
            invert=True, thresh_mode="manual", threshold=128, blur_kind="none"))
        filled = preprocess(img, PreprocessParams(
            invert=True, thresh_mode="manual", threshold=128,
            blur_kind="none", fill_holes=True))
        # 边框与中央方块之间的"围合"背景不该被填（外部无从界定）
        assert not filled[6, 6]
        assert np.array_equal(base, filled)

    def test_strip_border_cuts_edge_contact(self):
        """边框剥离: 贴边像素带清零, 中央区域不受影响。"""
        img, mask_ref = _baoxiang_parts(size=200)
        raw = preprocess(img, PreprocessParams(invert=True, thresh_mode="otsu",
                                               blur_kind="none"))
        stripped = preprocess(img, PreprocessParams(
            invert=True, thresh_mode="otsu", blur_kind="none",
            strip_border=10, strip_title=0.12))
        assert not stripped[:10, :].any()          # 四带清零
        assert not stripped[-10:, :].any()
        assert not stripped[:, :10].any()
        assert not stripped[:, -10:].any()
        assert not stripped[:24, :].any()          # 标题栏(200*0.12=24)
        # 中央区域保留
        h, w = stripped.shape
        assert np.array_equal(stripped[h//4:3*h//4, w//4:3*w//4],
                              raw[h//4:3*h//4, w//4:3*w//4])

    def test_strip_validation(self):
        img = np.full((32, 32, 3), 255, np.uint8)
        with pytest.raises(ValueError):
            preprocess(img, PreprocessParams(strip_border=-1))
        with pytest.raises(ValueError):
            preprocess(img, PreprocessParams(strip_title=0.6))

    def test_thresh_modes_all_work(self):
        img, _ = _baoxiang_parts(size=128)
        for mode in THRESH_MODES:
            m = preprocess(img, PreprocessParams(
                invert=True, thresh_mode=mode, blur_kind="none"))
            assert m.dtype == bool
            assert 0 < m.sum() < m.size

    def test_max_side_downscale(self):
        img, _ = _baoxiang_parts(size=256)
        m = preprocess(img, PreprocessParams(invert=True, thresh_mode="otsu",
                                             blur_kind="none", max_side=100))
        assert max(m.shape) == 100

    def test_gray_and_alpha_input(self):
        gray = np.full((64, 64), 255, np.uint8)
        gray[20:40, 20:40] = 30
        m = preprocess(gray, PreprocessParams(invert=True, thresh_mode="otsu"))
        assert m[30, 30] and not m[5, 5]
        rgba = np.dstack([np.full((64, 64), 255, np.uint8)] * 3 +
                         [np.full((64, 64), 255, np.uint8)])
        rgba[20:40, 20:40, :3] = 30
        m2 = preprocess(rgba, PreprocessParams(invert=True, thresh_mode="otsu"))
        assert m2[30, 30]

    def test_validation(self):
        img = np.full((32, 32, 3), 255, np.uint8)
        with pytest.raises(ValueError):
            preprocess(img, PreprocessParams(thresh_mode="bogus"))
        with pytest.raises(ValueError):
            preprocess(img, PreprocessParams(threshold=999))
        with pytest.raises(ValueError):
            preprocess(img, PreprocessParams(morph_open=-1))
        with pytest.raises(ValueError):
            preprocess(np.zeros((5,)), None)


class TestFillState:
    def _state(self, size=128, **kw):
        img, mask = _baoxiang_parts(size=size)
        dec = decompose_mask(mask, max_order=12, tol=1.5)
        return FillState(decomposition=dec, **kw), mask

    def test_default_palette_rotation(self):
        state, _ = self._state()
        colors = [state.color_of(i) for i in range(10)]
        assert colors[0] == colors[6]  # 6 色轮转
        assert state.color_of(0) in PALETTES["敦煌"]

    def test_set_part_color_overrides(self):
        state, _ = self._state()
        state.set_part_color(0, "#ff0000")
        assert state.color_of(0) == "#ff0000"
        assert state.color_of(1) != "#ff0000"

    def test_order_override(self):
        state, _ = self._state()
        part0 = state.decomposition.parts[0]
        auto = state.effective_curve(0)
        assert auto.order == part0.order
        state.order_override = 5
        over = state.effective_curve(0)
        assert over.order == 5

    def test_render_modes(self):
        for mode in ("lines", "fill", "both"):
            state, _ = self._state(size=96, mode=mode)
            img = render_fill(state, size=128, supersample=1)
            assert img.size == (128, 128)
            assert np.asarray(img).std() > 5

    def test_render_empty_raises(self):
        from fcp.decompose import Decomposition
        state = FillState(decomposition=Decomposition())
        with pytest.raises(ValueError):
            render_fill(state)

    def test_darken(self):
        got = _darken("#ffffff", 0.5)
        assert got == "#7f7f7f" or got == "#808080"  # HLS 往返的 1 LSB 差


class TestIntegration:
    """端到端: 图片 → 预处理 → 分解 → 填色 → 导出（GUI 回调背后的链路）。"""

    def test_full_chain(self, tmp_path: Path):
        img, mask_ref = _baoxiang_parts(size=160)
        params = PreprocessParams(invert=True, thresh_mode="otsu",
                                  blur_kind="gauss")
        mask = preprocess(img, params)
        dec = decompose_mask(mask, max_order=16, tol=1.0)
        assert len(dec.parts) == 21

        state = FillState(decomposition=dec, palette_name="青花", mode="both")
        out = tmp_path / "填色结果" / "团花.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        render_fill(state, size=256).save(out)
        assert out.exists() and out.stat().st_size > 1000

        # 中文路径再读回（imio 兜底）
        assert imread_(out) is not None

        # Spec 导出
        spec = dec.to_pattern(
            colors=[state.color_of(i) for i in range(len(dec.parts))],
            name="gui_test").to_spec()
        spec_path = tmp_path / "团花_spec.json"
        spec_path.write_text(spec.to_json(), encoding="utf-8")
        obj = json.loads(spec_path.read_text(encoding="utf-8"))
        assert len(obj["placements"]) == 21

    def test_order_override_visual_effect(self, tmp_path):
        """全局阶数覆盖应改变渲染（低阶 vs 自动阶差异可测）。"""
        img, mask = _baoxiang_parts(size=128)
        dec = decompose_mask(mask, max_order=16, tol=1.0)
        auto = FillState(decomposition=dec, mode="fill")
        low = FillState(decomposition=dec, mode="fill", order_override=3)
        a = np.asarray(render_fill(auto, size=192, supersample=1))
        b = np.asarray(render_fill(low, size=192, supersample=1))
        # 低阶重建更平滑 → 两图必有可见差异
        assert np.abs(a.astype(int) - b.astype(int)).mean() > 1.0


class TestAppSmoke:
    """PatternApp 无头冒烟: 实例化 + 全链路状态方法（不进 mainloop）。"""

    def test_app_headless(self, tmp_path):
        pytest.importorskip("tkinter")
        try:
            from fcp.gui.app import PatternApp
        except Exception:
            pytest.skip("无显示环境")
        img, _ = _baoxiang_parts(size=128)
        img_path = tmp_path / "纹样.png"
        cv2.imencode(".png", img[:, :, ::-1])[1].tofile(str(img_path))
        try:
            app = PatternApp()
        except tk.TclError:
            pytest.skip("无显示环境")
        app.withdraw()
        app.load_image(str(img_path))
        assert app.image_bgr is not None
        # 实心部件图（白底深色部件）: 勾反色让部件成为前景
        app.invert_var.set(True)
        app.on_apply_preprocess()
        assert app.mask is not None
        app.on_decompose()
        assert app.fill_state is not None
        assert len(app.fill_state.decomposition.parts) == 21
        # 对称归并: 8 花瓣 + 圆点 + 角叶 + 中心 → 母题数远小于部件数
        app.merge_var.set(True)
        app._on_merge_toggle()
        assert app.merged_pattern is not None
        n_motifs = len(app.merged_pattern.motifs)
        assert n_motifs < 21
        n_inst = len(app.merged_pattern.instances())
        assert n_inst == 21                    # 摆放数 = 部件数
        # 归并渲染可用
        app.view = "fill"
        assert app._current_image() is not None
        # 视图切换
        for view in ("mask", "lines", "fill", "original"):
            app.view = view
            assert app._current_image() is not None
        app.destroy()


import tkinter as tk  # noqa: E402  (TestAppSmoke 顶部需要, 但放底部避免影响收集)


# ----------------------------------------------------------------------
# 2026-11 审阅回归: 归并模式的改色同步 / 阶数覆盖 / 模式锁 / 状态还原
# ----------------------------------------------------------------------
def _make_app():
    pytest.importorskip("tkinter")
    from fcp.gui.app import PatternApp
    last = None
    # 连续创建/销毁 Tk 根窗口在 Windows 上偶发 TclError（资源回收竞态）,
    # 短重试避免把可恢复的瞬态当成"无显示环境"跳过
    for _ in range(3):
        try:
            app = PatternApp()
            app.withdraw()
            return app
        except tk.TclError as e:
            last = e
    pytest.skip(f"无显示环境: {last}")


def _make_merged_app(tmp_path):
    """构造已完成分解+开归并的 app（21 部件宝相花）。"""
    app = _make_app()
    img, _ = _baoxiang_parts(size=128)
    p = tmp_path / "纹样.png"
    cv2.imencode(".png", img[:, :, ::-1])[1].tofile(str(p))
    app.load_image(str(p))
    app.invert_var.set(True)
    app.on_decompose()
    app.merge_var.set(True)
    app._on_merge_toggle()
    assert app.merged_pattern is not None
    return app


class TestMergeGuiFeatures:
    def test_recolor_syncs_merged_pattern(self, tmp_path):
        """点击改色须同步归并 Pattern 的对应摆放（修复前: 归并模式下
        改色只进 fill_state, 渲染/导出仍用旧色, 改色静默失效）。"""
        app = _make_merged_app(tmp_path)
        try:
            app._recolor_part(0, "#123456")
            assert app.fill_state.color_of(0) == "#123456"
            assert app.merged_pattern.placements[0].color == "#123456"
            # 其余部件不受影响
            assert app.merged_pattern.placements[1].color != "#123456"
        finally:
            app.destroy()

    def test_order_override_applies_to_motifs(self, tmp_path):
        """全局阶数覆盖在归并模式下应作用于共享母题（修复前: 滑块在
        归并模式是无效操作）。"""
        app = _make_merged_app(tmp_path)
        try:
            originals = {n: c.order for n, c in
                         app.merged_pattern.motifs.items()}
            app.order_override_var.set(4)
            app._on_order_override()
            assert all(c.order == 4
                       for c in app.merged_pattern.motifs.values())
            # 归零还原自动阶数
            app.order_override_var.set(0)
            app._on_order_override()
            assert {n: c.order for n, c in
                    app.merged_pattern.motifs.items()} == originals
        finally:
            app.destroy()

    def test_mode_combo_locked_in_merge(self, tmp_path):
        """归并模式下渲染模式不适用（render_pattern 无 both 态）, 下拉
        应禁用; 取消归并恢复。"""
        app = _make_merged_app(tmp_path)
        try:
            assert "disabled" in app.mode_combo.state()
            app.merge_var.set(False)
            app._on_merge_toggle()
            assert "disabled" not in app.mode_combo.state()
        finally:
            app.destroy()

    def test_lines_view_restores_filled_on_render_error(
            self, tmp_path, monkeypatch):
        """线条视图临时置 filled=False 须有 finally 保护（修复前: 渲染
        抛异常则摆放永久停留线条态, 填色视图与 PNG 导出一起退化）。"""
        app = _make_merged_app(tmp_path)
        try:
            import fcp.render

            def boom(pattern, size=512, **kw):
                raise RuntimeError("渲染失败")

            monkeypatch.setattr(fcp.render, "render_pattern", boom)
            app.view = "lines"
            with pytest.raises(RuntimeError):
                app._current_image()
            assert all(pl.filled for pl in app.merged_pattern.placements)
        finally:
            app.destroy()

    def test_load_image_resets_merge_state(self, tmp_path):
        """换图后上一张的归并 Pattern/信息标签不能泄漏（修复前:
        load_image 只重置 fill_state, 不重置 merged_pattern）。"""
        app = _make_merged_app(tmp_path)
        try:
            img, _ = _baoxiang_parts(size=128)
            p2 = tmp_path / "第二张.png"
            cv2.imencode(".png", img[:, :, ::-1])[1].tofile(str(p2))
            app.load_image(str(p2))
            assert app.merged_pattern is None
            assert app._merge_motif_canonicals is None
            assert app.merge_info.cget("text") == ""
        finally:
            app.destroy()

    def test_collect_params_strip_title_knob(self, tmp_path):
        """标题栏剥离与边框剥离彻底独立（第一轮修复: 0.12 硬编码无法关;
        第二轮: 旋钮仍被边框勾选门控, "只剥标题不剥四边"做不到）。

        现在两者各自生效: 标题栏 >0 时无论边框勾选与否都剥离; 默认 0=关。
        """
        app = _make_app()
        try:
            # 只剥标题, 不剥四边: 合法组合
            app.strip_border_var.set(False)
            app.strip_title_var.set(15)
            assert app._collect_params().strip_title == 0.15
            assert app._collect_params().strip_border == 0
            # 只剥四边: 标题栏 0=关
            app.strip_border_var.set(True)
            app.strip_title_var.set(0)
            assert app._collect_params().strip_title == 0.0
            assert app._collect_params().strip_border == int(
                app.strip_band_var.get())
            # 勾选边框 + 带宽 0: 边框剥离本身也是关
            app.strip_band_var.set(0)
            assert app._collect_params().strip_border == 0
        finally:
            app.destroy()


# ----------------------------------------------------------------------
# 2026-12 审阅回归: 点击改色的画布→文档坐标逆推（Bug 修复前: VIEW_FILL
# 直接拿"视图源图坐标"当文档坐标做命中测试, render_fill 的 span 缩放 +
# 居中未逆推, 1024 掩膜下探针系统性偏移约 12% 跨度, 点击常命中错部件）。
# 三套坐标: 画布(tkinter) → 视图源图(render_fill 输出) → 文档(轮廓坐标)。
# ----------------------------------------------------------------------
from fcp.decompose import Part, Decomposition as _Decomposition
from fcp.fourier_curve import FourierCurve
from fcp.gui.fill import compute_fill_transform
from fcp.gui.app import _canvas_to_doc, _pick_part
from fcp.render import (ViewTransform, fit_transform,
                        compute_pattern_transform, render_pattern)


def _square_contour(x0, y0, w, h, n_per_side=16):
    """已知矩形轮廓: 沿四边均匀采样一圈（模拟 extract_contours 输出）。"""
    corners = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
    pts = []
    for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
        for t in np.linspace(0, 1, n_per_side, endpoint=False):
            pts.append((ax + (bx - ax) * t, ay + (by - ay) * t))
    return np.asarray(pts, dtype=float)


def _rect_part(x0, y0, w, h, order=12):
    """已知矩形的 Part（EFD 曲线 + 零误差报告——布局几何完全已知）。"""
    contour = _square_contour(x0, y0, w, h)
    curve = FourierCurve.from_contour(contour, order=order)
    return Part(contour=contour, curve=curve, order=order,
                rms_error=0.0, max_error=0.0, area=w * h)


def _asymmetric_state():
    """非对称布局: 内容包围盒 400x850（span=850≠宽≠高）, 中心 (300,475)
    远离原点——缩放与居中都不平凡, 正是旧代码错位最明显的情形。"""
    parts = [
        _rect_part(100, 50, 100, 100),    # 部件0: 左上小方块
        _rect_part(300, 800, 200, 100),   # 部件1: 右下扁方块
    ]
    dec = _Decomposition(parts=parts)
    return FillState(decomposition=dec, mode="fill")


class TestViewTransform:
    def test_known_transform_roundtrip(self):
        """已知变换参数的正逆往返（y 翻转 + 非原点中心）。"""
        tr = ViewTransform(size=100, scale=2.5, cx=7.0, cy=-3.0)
        # 文档中心 → 图像中心
        assert tr.doc_to_image(7.0, -3.0) == (50.0, 50.0)
        # y 轴翻转: 文档 y 增大 → 图像 py 减小
        px, py = tr.doc_to_image(0.0, 0.0)
        assert px == 50.0 + (0 - 7) * 2.5
        assert py == 50.0 - (0 + 3) * 2.5
        for x, y in [(0, 0), (13.5, -8.25), (7, -3), (-100, 200)]:
            assert tr.image_to_doc(*tr.doc_to_image(x, y)) == \
                pytest.approx((x, y))

    def test_fit_transform_asymmetric_bbox(self):
        """包围盒宽≠高时按大边 span 缩放, 短轴方向居中（两侧留白不等距
        的非对称情形由 cx/cy 捕获）。"""
        pts = _square_contour(100, 50, 400, 850)
        tr = fit_transform(pts, size=192, pad=0.04)
        assert tr.cx == pytest.approx(300.0)
        assert tr.cy == pytest.approx(475.0)
        # span 取 850（高 > 宽）: usable/span
        assert tr.scale == pytest.approx(192 * 0.92 / 850)
        # 文档包围盒映射回图像后确实落在可用区内（y 轴翻转:
        # 文档 y 小→图像 py 大, 故 ey > fy）
        ex, ey = tr.doc_to_image(100, 50)
        fx, fy = tr.doc_to_image(500, 900)
        assert 0 < ex < fx < 192 and 0 < fy < ey < 192


class TestClickHit:
    """画布点击 → 文档坐标逆推 → 命中预期部件（不依赖 tkinter 事件）。"""

    SIZE = 192          # 视图源图边长（渲染与逆推共用）
    CANVAS = (500, 400) # 画布尺寸: 宽高比 ≠ 1, 两侧留黑边非对称

    def test_fill_transform_matches_rendered_pixels(self):
        """逆推变换必须与 render_fill 实际渲染一致: 部件中心的文档坐标
        经 doc_to_image 落到的像素, 颜色恰为该部件的填充色。"""
        state = _asymmetric_state()
        tr = compute_fill_transform(state, size=self.SIZE)
        img = np.asarray(render_fill(state, size=self.SIZE, supersample=2))
        for i, part in enumerate(state.decomposition.parts):
            ix, iy = tr.doc_to_image(*part.centroid)
            px = img[int(round(iy)), int(round(ix))]
            assert tuple(px) == _hex_rgb(state.color_of(i)), \
                f"部件 {i} 中心经变换后未落在自身填充色像素上"

    def test_canvas_click_hits_expected_part(self):
        """全链路: 文档部件中心 → 正变换到画布像素 → _canvas_to_doc 逆推
        → _pick_part 命中同一部件（旧代码跳过第二段逆推, 此处必错）。"""
        state = _asymmetric_state()
        tr = compute_fill_transform(state, size=self.SIZE)
        cw, ch = self.CANVAS
        # 复现 _refresh_view 的画布摆放, 把文档点正变换到画布坐标
        scale = min(cw / self.SIZE, ch / self.SIZE)
        dw, dh = int(self.SIZE * scale), int(self.SIZE * scale)
        ox, oy = (cw - dw) // 2, (ch - dh) // 2
        for i, part in enumerate(state.decomposition.parts):
            ix, iy = tr.doc_to_image(*part.centroid)
            click_x = ox + ix * dw / self.SIZE
            click_y = oy + iy * dh / self.SIZE
            doc = _canvas_to_doc(click_x, click_y, cw, ch,
                                 self.SIZE, self.SIZE, tr)
            assert doc is not None
            assert doc == pytest.approx(part.centroid, abs=1e-6)
            assert _pick_part(state, *doc) == i
            # 回归哨兵: 旧代码把"视图源图坐标"直接当文档坐标, 此处必不
            # 命中该部件（非对称布局下系统性偏移, 修复的正是这一点）
            assert _pick_part(state, ix, iy) != i

    def test_canvas_click_outside_display_returns_none(self):
        """点在画布黑边（显示区外）应返回 None 而非乱命中。"""
        tr = ViewTransform(size=100, scale=1.0, cx=50.0, cy=50.0)
        # 100x100 源图放入 500x400 画布: 显示区 400x400, x∈[50,450),
        # y 方向铺满（无黑边）
        assert _canvas_to_doc(49, 200, 500, 400, 100, 100, tr) is None
        assert _canvas_to_doc(450, 200, 500, 400, 100, 100, tr) is None
        doc = _canvas_to_doc(250, 200, 500, 400, 100, 100, tr)
        assert doc is not None and doc == pytest.approx((50.0, 50.0))

    def test_pattern_transform_matches_rendered_pixels(self):
        """归并模式走 render_pattern（pad=0.1, 不同于 render_fill 的
        0.04）: compute_pattern_transform 与其渲染同样严格一致。"""
        state = _asymmetric_state()
        dec = state.decomposition
        pattern = dec.to_pattern(
            colors=["#102030", "#304050"], name="hit_test")
        tr = compute_pattern_transform(pattern, size=self.SIZE)
        img = np.asarray(render_pattern(pattern, size=self.SIZE,
                                        supersample=2))
        for i, part in enumerate(dec.parts):
            ix, iy = tr.doc_to_image(*part.centroid)
            px = img[int(round(iy)), int(round(ix))]
            assert tuple(px) == _hex_rgb(pattern.placements[i].color), \
                f"摆放 {i} 中心经变换后未落在自身填充色像素上"


    def test_on_canvas_click_end_to_end(self, tmp_path, monkeypatch):
        """真实 app 布线: 分解 → 填色视图渲染缓存变换 → 模拟点击部件中心
        → 弹选色器改色生效（不进 mainloop, 不依赖真实鼠标事件）。"""
        app = _make_app()
        try:
            img, _ = _baoxiang_parts(size=128)
            p = tmp_path / "纹样.png"
            cv2.imencode(".png", img[:, :, ::-1])[1].tofile(str(p))
            app.load_image(str(p))
            app.invert_var.set(True)
            app.on_decompose()
            assert app.view == "fill"
            assert app._view_transform is not None  # 渲染时已缓存变换

            size = app._view_img_size[0]
            # withdrawn 窗口 winfo 尺寸不可用, 模拟 600x500 画布
            monkeypatch.setattr(app.canvas, "winfo_width", lambda: 600)
            monkeypatch.setattr(app.canvas, "winfo_height", lambda: 500)
            # 部件0（面积最大=中心圆）的文档中心 → 正变换到画布坐标
            part = app.fill_state.decomposition.parts[0]
            scale = min(600 / size, 500 / size)
            dw = dh = int(size * scale)
            ox, oy = (600 - dw) // 2, (500 - dh) // 2
            ix, iy = app._view_transform.doc_to_image(*part.centroid)

            class _Ev:  # 模拟 <Button-1> 事件
                x = ox + ix * dw / size
                y = oy + iy * dh / size

            import tkinter.colorchooser as cc
            picked = {}

            def fake_askcolor(**kw):
                picked.update(kw)
                return ((18, 52, 86), "#123456")

            monkeypatch.setattr(cc, "askcolor", fake_askcolor)
            orig = app.fill_state.color_of(0)
            app._on_canvas_click(_Ev())
            assert picked.get("initialcolor") == orig
            assert app.fill_state.color_of(0) == "#123456"
        finally:
            app.destroy()


def _hex_rgb(hex_color: str) -> tuple:
    """'#rrggbb' → (r, g, b)。"""
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class TestSpinboxFallback:
    """Spinbox 被清空时（var.get() 抛 TclError）不得崩溃, 应回退默认值
    继续（2026-12 审阅 Bug 1, 对齐 DotArtKit 的兜底处理模式）。"""

    def test_decompose_with_cleared_spinboxes(self, tmp_path):
        app = _make_app()
        try:
            img, _ = _baoxiang_parts(size=128)
            p = tmp_path / "纹样.png"
            cv2.imencode(".png", img[:, :, ::-1])[1].tofile(str(p))
            app.load_image(str(p))
            app.invert_var.set(True)
            app.on_apply_preprocess()

            class _ClearedVar:
                """模拟 Spinbox 输入框被清空: get() 抛 TclError。"""
                def get(self):
                    raise tk.TclError('expected integer but got ""')
                def set(self, value):
                    pass

            app.max_order_var = _ClearedVar()
            app.tol_var = _ClearedVar()
            app.on_decompose()   # 修复前: 此处直接 TclError 崩溃
            assert app.fill_state is not None
            assert len(app.fill_state.decomposition.parts) == 21
        finally:
            app.destroy()

    def test_collect_params_with_cleared_strip_spinboxes(self):
        app = _make_app()
        try:
            class _ClearedVar:
                def get(self):
                    raise tk.TclError('expected integer but got ""')
                def set(self, value):
                    pass

            app.strip_border_var.set(True)
            app.strip_band_var = _ClearedVar()
            app.strip_title_var = _ClearedVar()
            params = app._collect_params()  # 修复前: TclError 崩溃
            assert params.strip_border == 28   # 回退默认带宽
            assert params.strip_title == 0.0   # 回退默认 0=关
        finally:
            app.destroy()
