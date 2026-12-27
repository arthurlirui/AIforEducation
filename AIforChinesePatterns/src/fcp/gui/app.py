"""app.py — 中国传统纹样傅里叶分解编辑器 (tkinter, 论文 Demo 软件).

布局::

    +----------------------------------------------------------+
    | 工具栏: 打开 | 预处理参数 | 分解 | 填色模式 | 导出         |
    +---------------+------------------------------------------+
    | 参数面板       |  画布 (三视图切换: 原图/掩膜/线条/填色)    |
    |  预处理        |                                          |
    |  分解参数      |                                          |
    |  填色/调色板   |                                          |
    +---------------+------------------------------------------+
    | 状态栏: 部件数 / 阶数 / 耗时 / 提示                        |
    +----------------------------------------------------------+

工作流: 打开图片 → 调预处理(线稿需勾"反色") → 分解(自动选阶)
       → 拖动全局阶数滑块看谐波收敛 → 选调色板/填色模式 → 导出 PNG+Spec

运行::

    py -m fcp.gui          # 或
    py -m fcp.gui.app 图片路径
"""

from __future__ import annotations

import json
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

import numpy as np
from PIL import Image, ImageTk

from .imio import imread_
from .pipeline import PreprocessParams, preprocess, THRESH_MODES
from .fill import FillState, render_fill, compute_fill_transform, PALETTES
from ..decompose import decompose_mask
from ..fourier_curve import FourierCurve
from ..render import ViewTransform

_APP_TITLE = "傅里叶纹样 · 中国传统纹样分解编辑器"


class PatternApp(tk.Tk):
    # 画布视图
    VIEW_ORIGINAL = "original"
    VIEW_MASK = "mask"
    VIEW_LINES = "lines"
    VIEW_FILL = "fill"

    def __init__(self, image_path: str | None = None):
        super().__init__()
        self.title(_APP_TITLE)
        self.geometry("1280x820")

        # ---- 状态 ----
        self.image_bgr: np.ndarray | None = None      # 原图 (缩放后)
        self.image_rgb: Image.Image | None = None
        self.mask: np.ndarray | None = None           # 预处理结果
        self.params = PreprocessParams()
        self.fill_state: FillState | None = None
        self.merged_pattern = None            # 对称归并后的 Pattern（勾选时）
        self._merge_motif_canonicals = None   # 归并母题原始曲线（阶数覆盖还原用）
        self.view = self.VIEW_FILL
        self._photo: ImageTk.PhotoImage | None = None
        self._view_img_size: tuple[int, int] | None = None  # 当前视图源图尺寸
        self._view_transform: ViewTransform | None = None   # 填色视图渲染变换
        self._decompose_ms = 0.0

        self._build_ui()
        self._refresh_view()

        if image_path:
            self.load_image(image_path)

    # ==================================================================
    # UI 构建
    # ==================================================================
    def _build_ui(self) -> None:
        self._build_toolbar()
        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True)
        self._build_panel(body)
        self._build_canvas(body)
        self._build_statusbar()

    def _build_toolbar(self) -> None:
        bar = ttk.Frame(self)
        bar.pack(fill=tk.X, padx=4, pady=3)
        ttk.Button(bar, text="打开图片", command=self.on_open).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="应用预处理", command=self.on_apply_preprocess).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="傅里叶分解", command=self.on_decompose).pack(side=tk.LEFT, padx=2)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Label(bar, text="视图:").pack(side=tk.LEFT)
        self.view_var = tk.StringVar(value=self.view)
        for text, val in (("原图", self.VIEW_ORIGINAL), ("掩膜", self.VIEW_MASK),
                          ("线条", self.VIEW_LINES), ("填色", self.VIEW_FILL)):
            ttk.Radiobutton(bar, text=text, value=val, variable=self.view_var,
                            command=self._refresh_view).pack(side=tk.LEFT, padx=1)
        ttk.Separator(bar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(bar, text="导出填色 PNG", command=self.on_export_png).pack(side=tk.LEFT, padx=2)
        ttk.Button(bar, text="导出 Spec JSON", command=self.on_export_spec).pack(side=tk.LEFT, padx=2)

    def _build_panel(self, parent) -> None:
        panel = ttk.Frame(parent, width=300)
        panel.pack(side=tk.LEFT, fill=tk.Y, padx=(4, 0), pady=4)
        panel.pack_propagate(False)

        # ---------- 预处理参数 ----------
        pp = ttk.LabelFrame(panel, text="OpenCV 预处理")
        pp.pack(fill=tk.X, padx=4, pady=4)

        self.invert_var = tk.BooleanVar(value=self.params.invert)
        ttk.Checkbutton(pp, text="反色（白底黑线稿必勾）",
                        variable=self.invert_var).pack(anchor=tk.W, padx=6, pady=2)

        row = ttk.Frame(pp); row.pack(fill=tk.X, padx=6)
        ttk.Label(row, text="阈值模式").pack(side=tk.LEFT)
        self.thresh_mode_var = tk.StringVar(value=self.params.thresh_mode)
        ttk.Combobox(row, textvariable=self.thresh_mode_var, state="readonly",
                     values=list(THRESH_MODES), width=8).pack(side=tk.RIGHT)

        self.thresh_var = tk.IntVar(value=self.params.threshold)
        ttk.Label(pp, text="手动阈值").pack(anchor=tk.W, padx=6)
        ttk.Scale(pp, from_=0, to=255, variable=self.thresh_var,
                  orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6)

        row = ttk.Frame(pp); row.pack(fill=tk.X, padx=6)
        ttk.Label(row, text="模糊").pack(side=tk.LEFT)
        self.blur_kind_var = tk.StringVar(value=self.params.blur_kind)
        ttk.Combobox(row, textvariable=self.blur_kind_var, state="readonly",
                     values=("none", "gauss", "median"), width=8).pack(side=tk.RIGHT)
        self.blur_ksize_var = tk.IntVar(value=self.params.blur_ksize)
        ttk.Label(pp, text="模糊核").pack(anchor=tk.W, padx=6)
        ttk.Scale(pp, from_=1, to=15, variable=self.blur_ksize_var,
                  orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6)

        self.morph_open_var = tk.IntVar(value=self.params.morph_open)
        ttk.Label(pp, text="开运算核（去噪, 0=关）").pack(anchor=tk.W, padx=6)
        ttk.Scale(pp, from_=0, to=15, variable=self.morph_open_var,
                  orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6)
        self.morph_close_var = tk.IntVar(value=self.params.morph_close)
        ttk.Label(pp, text="闭运算核（补缝, 0=关）").pack(anchor=tk.W, padx=6)
        ttk.Scale(pp, from_=0, to=15, variable=self.morph_close_var,
                  orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6)

        self.fill_holes_var = tk.BooleanVar(value=self.params.fill_holes)
        ttk.Checkbutton(pp, text="孔洞填充（线稿描边区域补实）",
                        variable=self.fill_holes_var).pack(anchor=tk.W, padx=6, pady=2)

        row = ttk.Frame(pp); row.pack(fill=tk.X, padx=6, pady=2)
        self.strip_border_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="边框剥离",
                        variable=self.strip_border_var).pack(side=tk.LEFT)
        self.strip_band_var = tk.IntVar(value=28)
        ttk.Label(row, text="带宽").pack(side=tk.LEFT, padx=(6, 0))
        ttk.Spinbox(row, from_=0, to=80, textvariable=self.strip_band_var,
                    width=4).pack(side=tk.LEFT, padx=2)
        self.strip_title_var = tk.IntVar(value=0)
        ttk.Label(row, text="标题栏%").pack(side=tk.LEFT, padx=(6, 0))
        ttk.Spinbox(row, from_=0, to=40, textvariable=self.strip_title_var,
                    width=3).pack(side=tk.LEFT, padx=2)
        ttk.Label(pp, text="（卡片类素材必开: 切断主体与装饰边框的连通; "
                          "带宽/标题栏独立生效, 0=关）",
                  foreground="#888").pack(anchor=tk.W, padx=6)

        # ---------- 分解参数 ----------
        dp = ttk.LabelFrame(panel, text="傅里叶分解")
        dp.pack(fill=tk.X, padx=4, pady=4)

        row = ttk.Frame(dp); row.pack(fill=tk.X, padx=6)
        ttk.Label(row, text="最大阶数").pack(side=tk.LEFT)
        self.max_order_var = tk.IntVar(value=24)
        ttk.Spinbox(row, from_=4, to=64, textvariable=self.max_order_var,
                    width=5).pack(side=tk.RIGHT)

        row = ttk.Frame(dp); row.pack(fill=tk.X, padx=6)
        ttk.Label(row, text="误差阈值 px").pack(side=tk.LEFT)
        self.tol_var = tk.DoubleVar(value=0.8)
        ttk.Spinbox(row, from_=0.1, to=5.0, increment=0.1,
                    textvariable=self.tol_var, width=5).pack(side=tk.RIGHT)

        ttk.Label(dp, text="全局阶数覆盖（0=自动）",
                  ).pack(anchor=tk.W, padx=6, pady=(4, 0))
        self.order_override_var = tk.IntVar(value=0)
        self.order_scale = ttk.Scale(
            dp, from_=0, to=64, variable=self.order_override_var,
            orient=tk.HORIZONTAL, command=self._on_order_override)
        self.order_scale.pack(fill=tk.X, padx=6)

        # 对称归并: 同形部件聚类为共享母题 + 位姿摆放
        self.merge_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(dp, text="对称归并（同形部件共享母题）",
                        variable=self.merge_var,
                        command=self._on_merge_toggle).pack(
                            anchor=tk.W, padx=6, pady=(6, 0))
        self.merge_info = ttk.Label(dp, text="", foreground="#2b5f8a",
                                    wraplength=260)
        self.merge_info.pack(anchor=tk.W, padx=6)

        # ---------- 填色 ----------
        fp = ttk.LabelFrame(panel, text="填色")
        fp.pack(fill=tk.X, padx=4, pady=4)

        row = ttk.Frame(fp); row.pack(fill=tk.X, padx=6)
        ttk.Label(row, text="调色板").pack(side=tk.LEFT)
        self.palette_var = tk.StringVar(value="敦煌")
        ttk.Combobox(fp, textvariable=self.palette_var, state="readonly",
                     values=list(PALETTES), width=10).pack(anchor=tk.E, padx=6)
        self.palette_var.trace_add("write", self._on_palette_change)

        row = ttk.Frame(fp); row.pack(fill=tk.X, padx=6)
        ttk.Label(row, text="渲染模式").pack(side=tk.LEFT)
        self.mode_var = tk.StringVar(value="both")
        self.mode_combo = ttk.Combobox(row, textvariable=self.mode_var,
                                       state="readonly",
                                       values=("lines", "fill", "both"),
                                       width=8)
        self.mode_combo.pack(side=tk.RIGHT)
        self.mode_var.trace_add("write", self._on_mode_change)

        ttk.Label(fp, text="点击部件改色: 在填色视图下点击部件弹选色器",
                  wraplength=260).pack(anchor=tk.W, padx=6, pady=4)

    def _build_canvas(self, parent) -> None:
        self.canvas = tk.Canvas(parent, bg="#202020", highlightthickness=0)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 4), pady=4)
        self.canvas.bind("<Configure>", lambda e: self._refresh_view())
        self.canvas.bind("<Button-1>", self._on_canvas_click)

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value="打开一张纹样图片开始")
        ttk.Label(self, textvariable=self.status_var, relief=tk.SUNKEN,
                  anchor=tk.W).pack(fill=tk.X, side=tk.BOTTOM)

    # ==================================================================
    # 事件处理
    # ==================================================================
    def load_image(self, path: str) -> None:
        img = imread_(path)
        if img is None:
            messagebox.showerror("错误", f"无法读取图像:\n{path}")
            return
        # 最长边限缩（性能）
        import cv2
        p = self.params
        if p.max_side and max(img.shape[:2]) > p.max_side:
            s = p.max_side / max(img.shape[:2])
            img = cv2.resize(img, (int(img.shape[1] * s), int(img.shape[0] * s)),
                             interpolation=cv2.INTER_AREA)
        self.image_bgr = img
        self.image_rgb = Image.fromarray(img[:, :, ::-1].copy())
        self.mask = None
        self.fill_state = None
        self.merged_pattern = None       # 上一张图的归并状态不能泄漏
        self._merge_motif_canonicals = None
        if hasattr(self, "merge_info"):
            self.merge_info.config(text="")
        self.view = self.VIEW_ORIGINAL
        self.view_var.set(self.view)
        self._set_status(f"已加载 {Path(path).name} "
                         f"({img.shape[1]}x{img.shape[0]}) — 调预处理后点『傅里叶分解』")
        self._refresh_view()

    def on_open(self) -> None:
        path = filedialog.askopenfilename(
            title="打开纹样图片",
            filetypes=[("图像", "*.png *.jpg *.jpeg *.bmp *.webp"), ("所有文件", "*.*")],
        )
        if path:
            self.load_image(path)

    def _spin_get(self, var, default, cast=int):
        """Spinbox 读取兜底: 输入被清空时 tkinter 抛 TclError → 回退默认值。

        与 DotArtKit 同款处理模式（解析失败不崩溃）: 回退的同时把
        默认值写回输入框（自纠正, 避免下次继续踩空值）并轻提示。
        """
        try:
            return cast(var.get())
        except Exception:  # noqa: BLE001  TclError 等变量读取异常
            var.set(default)
            self._set_status(f"参数输入为空或无效, 已按默认值 {default} 处理")
            return default

    def _collect_params(self) -> PreprocessParams:
        return PreprocessParams(
            invert=self.invert_var.get(),
            threshold=int(self.thresh_var.get()),
            thresh_mode=self.thresh_mode_var.get(),
            blur_kind=self.blur_kind_var.get(),
            blur_ksize=max(1, int(self.blur_ksize_var.get())),
            morph_open=int(self.morph_open_var.get()),
            morph_close=int(self.morph_close_var.get()),
            fill_holes=self.fill_holes_var.get(),
            strip_border=(self._spin_get(self.strip_band_var, default=28)
                          if self.strip_border_var.get() else 0),
            # 标题栏剥离独立生效（0=关）: 只剥标题不剥四边是合法组合
            strip_title=self._spin_get(self.strip_title_var, default=0) / 100.0,
            max_side=self.params.max_side,
        )

    def on_apply_preprocess(self) -> None:
        if self.image_bgr is None:
            messagebox.showinfo("提示", "请先打开图片")
            return
        self.params = self._collect_params()
        self.mask = preprocess(self.image_bgr, self.params)
        n_fg = int(self.mask.sum())
        self._set_status(f"预处理完成: 前景 {n_fg}px ({n_fg / self.mask.size:.1%})")
        if self.view == self.VIEW_ORIGINAL:
            self.view = self.VIEW_MASK
            self.view_var.set(self.view)
        self._refresh_view()

    def on_decompose(self) -> None:
        if self.image_bgr is None:
            messagebox.showinfo("提示", "请先打开图片")
            return
        if self.mask is None:
            self.params = self._collect_params()
            self.mask = preprocess(self.image_bgr, self.params)
        t0 = time.perf_counter()
        # Spinbox 清空时 TclError → 回退默认值（24 / 0.8）, 不崩溃
        max_order = self._spin_get(self.max_order_var, default=24)
        tol = self._spin_get(self.tol_var, default=0.8, cast=float)
        try:
            dec = decompose_mask(
                self.mask,
                max_order=max(4, max_order),
                tol=max(0.1, tol),
            )
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("分解失败", str(e))
            return
        self._decompose_ms = (time.perf_counter() - t0) * 1000
        if not dec.parts:
            messagebox.showwarning("提示", "没有检测到部件——试着勾选反色或调阈值")
            return
        self.fill_state = FillState(
            decomposition=dec,
            palette_name=self.palette_var.get(),
            mode=self.mode_var.get(),
        )
        self.merged_pattern = None
        self._apply_merge_if_checked()
        self.order_scale.configure(to=max(8, max_order))
        orders = sorted({p.order for p in dec.parts})
        self._set_status(
            f"分解 {len(dec.parts)} 部件 · 自动阶数 {orders} · {self._decompose_ms:.0f}ms")
        self.view = self.VIEW_FILL
        self.view_var.set(self.view)
        self._refresh_view()

    def _apply_merge_if_checked(self) -> None:
        """按勾选状态构建归并 Pattern 并更新信息标签。"""
        if self.fill_state is None:
            return
        if not self.merge_var.get():
            self.merged_pattern = None
            self._merge_motif_canonicals = None
            self.merge_info.config(text="")
            self._set_mode_locked(False)
            return
        from ..symmetry import cluster_parts, pattern_from_clustering
        dec = self.fill_state.decomposition
        try:
            clu = cluster_parts(dec)
            self.merged_pattern = pattern_from_clustering(
                dec, clu,
                colors=[self.fill_state.color_of(i)
                        for i in range(len(dec.parts))],
                name="merged")
            # 缓存原始阶数母题, 供全局阶数覆盖随时重作用/还原
            self._merge_motif_canonicals = dict(self.merged_pattern.motifs)
            self._apply_order_override_to_motifs()
            self.merge_info.config(
                text=f"{len(dec.parts)} 部件 → {clu.n_motifs} 个共享母题 · "
                     f"归并 RMS {np.mean(clu.part_errors):.1f}px")
        except Exception as e:  # noqa: BLE001
            self.merged_pattern = None
            self._merge_motif_canonicals = None
            self.merge_info.config(text=f"归并失败: {e}")
        self._set_mode_locked(self.merged_pattern is not None)

    def _apply_order_override_to_motifs(self) -> None:
        """全局阶数覆盖作用于共享母题（谐波收敛演示在归并模式同样可用）。

        覆盖阶数 K>0 时把每个母题按 K 重拟合; K=0 还原分解时的自动阶数。
        幂等: 每次从缓存的原始母题出发, 无需记录上一次覆盖状态。
        """
        if self.merged_pattern is None or self._merge_motif_canonicals is None:
            return
        k = int(self.order_override_var.get())
        if k:
            from ..fourier_curve import FourierCurve
            for name, curve in self._merge_motif_canonicals.items():
                self.merged_pattern.motifs[name] = FourierCurve.from_contour(
                    curve.to_contour(256), order=max(1, k))
        else:
            self.merged_pattern.motifs = dict(self._merge_motif_canonicals)

    def _set_mode_locked(self, locked: bool) -> None:
        """归并模式下渲染模式不适用（render_pattern 只有填充/线条两态）。"""
        self.mode_combo.state(["disabled"] if locked else ["!disabled"])

    def _on_merge_toggle(self) -> None:
        if self.fill_state is None:
            return
        self._apply_merge_if_checked()
        if self.view in (self.VIEW_LINES, self.VIEW_FILL):
            self._refresh_view()

    def _on_order_override(self, _value: str = "") -> None:
        if self.fill_state is None:
            return
        # 滑块拖动时实时更新（tkinter 变量在同一线程读取, 安全）
        self.fill_state.order_override = int(self.order_override_var.get())
        if self.merged_pattern is not None:
            self._apply_order_override_to_motifs()
        if self.view in (self.VIEW_LINES, self.VIEW_FILL):
            self._refresh_view()

    def _on_palette_change(self, *_):
        if self.fill_state is not None:
            self.fill_state.palette_name = self.palette_var.get()
            self.fill_state.part_colors = []
            # 归并 Pattern 就地同步新配色（摆放与部件序一一对应,
            # 无需重新聚类——那是 O(N²) 距离计算）
            if self.merged_pattern is not None:
                for j, pl in enumerate(self.merged_pattern.placements):
                    pl.color = self.fill_state.color_of(j)
            if self.view in (self.VIEW_LINES, self.VIEW_FILL):
                self._refresh_view()

    def _on_mode_change(self, *_):
        if self.fill_state is not None:
            self.fill_state.mode = self.mode_var.get()
            if self.view in (self.VIEW_LINES, self.VIEW_FILL):
                self._refresh_view()

    def _on_canvas_click(self, event) -> None:
        """填色视图下点击部件 → 弹选色器改色。"""
        if self.fill_state is None or self.view != self.VIEW_FILL:
            return
        state = self.fill_state
        # 画布 → 文档坐标的两段逆推:
        #   1) 画布 → 视图源图: _refresh_view 的等比缩放居中;
        #   2) 视图源图 → 文档: render_fill / render_pattern 的内容
        #      自适应变换逆推, 参数由渲染时缓存的 _view_transform
        #      提供（与画面严格一致）。源图尺寸/变换都用缓存——调
        #      _current_image() 会把整幅图重渲染一遍。
        if self._view_img_size is None or self._view_transform is None:
            return
        w = max(1, self.canvas.winfo_width())
        h = max(1, self.canvas.winfo_height())
        doc = _canvas_to_doc(event.x, event.y, w, h,
                             *self._view_img_size, self._view_transform)
        if doc is None:
            return  # 点在显示区外
        # 命中测试: 点在哪个部件多边形内
        hit = _pick_part(state, *doc)
        if hit < 0:
            return
        from tkinter import colorchooser
        color = colorchooser.askcolor(
            initialcolor=state.color_of(hit), title=f"部件 {hit} 颜色")[1]
        if color:
            self._recolor_part(hit, color)
            self._refresh_view()

    def _recolor_part(self, index: int, color: str) -> None:
        """改部件颜色, 同步归并 Pattern 的对应摆放（按部件序一一对应）。"""
        self.fill_state.set_part_color(index, color)
        if (self.merged_pattern is not None
                and index < len(self.merged_pattern.placements)):
            self.merged_pattern.placements[index].color = color

    # ==================================================================
    # 导出
    # ==================================================================
    def on_export_png(self) -> None:
        if self.fill_state is None:
            messagebox.showinfo("提示", "请先完成分解")
            return
        path = filedialog.asksaveasfilename(
            title="导出填色 PNG", defaultextension=".png",
            filetypes=[("PNG", "*.png")])
        if not path:
            return
        if self.merged_pattern is not None:
            from ..render import render_pattern
            render_pattern(self.merged_pattern, size=1024).save(path)
        else:
            render_fill(self.fill_state, size=1024).save(path)
        self._set_status(f"已导出 {path}")

    def on_export_spec(self) -> None:
        if self.fill_state is None:
            messagebox.showinfo("提示", "请先完成分解")
            return
        path = filedialog.asksaveasfilename(
            title="导出 PatternSpec", defaultextension=".json",
            filetypes=[("JSON", "*.json")])
        if not path:
            return
        if self.merged_pattern is not None:
            # 归并模式: 直接导出共享母题版 Spec（体积大幅缩小）
            spec = self.merged_pattern.to_spec()
        else:
            dec = self.fill_state.decomposition
            spec = dec.to_pattern(
                colors=[self.fill_state.color_of(i)
                        for i in range(len(dec.parts))],
                name=Path(path).stem,
            ).to_spec()
        Path(path).write_text(spec.to_json(), encoding="utf-8")
        self._set_status(f"已导出 {path}")

    # ==================================================================
    # 视图渲染
    # ==================================================================
    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _current_image(self) -> Image.Image | None:
        # 变换缓存随视图刷新: 仅填色视图有点击命中测试, 其余视图清空
        self._view_transform = None
        if self.view == self.VIEW_ORIGINAL:
            return self.image_rgb
        if self.view == self.VIEW_MASK and self.mask is not None:
            m = np.where(self.mask, 100, 235).astype(np.uint8)
            return Image.fromarray(m).convert("RGB")
        if self.view == self.VIEW_LINES and self.fill_state is not None:
            # 归并模式下渲染归并 Pattern 的线条（母题副本形态）
            if self.merged_pattern is not None:
                placements = self.merged_pattern.placements
                saved = [pl.filled for pl in placements]
                try:
                    for pl in placements:
                        pl.filled = False
                    from ..render import render_pattern
                    return render_pattern(self.merged_pattern, size=768)
                finally:
                    # 渲染抛异常也必须还原, 否则填色视图/导出永久退化为轮廓
                    for pl, filled in zip(placements, saved):
                        pl.filled = filled
            saved = self.fill_state.mode
            self.fill_state.mode = "lines"
            img = render_fill(self.fill_state, size=768)
            self.fill_state.mode = saved
            return img
        if self.view == self.VIEW_FILL and self.fill_state is not None:
            if self.merged_pattern is not None:
                from ..render import render_pattern, compute_pattern_transform
                # 缓存渲染实际使用的内容变换, 点击命中测试据此逆推
                self._view_transform = compute_pattern_transform(
                    self.merged_pattern, size=768)
                return render_pattern(self.merged_pattern, size=768)
            self._view_transform = compute_fill_transform(
                self.fill_state, size=768)
            return render_fill(self.fill_state, size=768)
        return self.image_rgb

    def _refresh_view(self) -> None:
        img = self._current_image()
        if img is None:
            return
        self._view_img_size = (img.width, img.height)
        w = max(1, self.canvas.winfo_width())
        h = max(1, self.canvas.winfo_height())
        scale = min(w / img.width, h / img.height)
        disp = img.resize((max(1, int(img.width * scale)),
                           max(1, int(img.height * scale))), Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(disp)
        self.canvas.delete("all")
        self.canvas.create_image(
            (w - disp.width) // 2, (h - disp.height) // 2,
            image=self._photo, anchor=tk.NW)


def _point_in_polygon(px: float, py: float, poly: np.ndarray) -> bool:
    """射线法点在多边形内判定。"""
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > py) != (yj > py):
            x_cross = xi + (py - yi) * (xj - xi) / (yj - yi)
            if px < x_cross:
                inside = not inside
        j = i
    return inside


def _canvas_to_doc(
    x: float, y: float,
    canvas_w: int, canvas_h: int,
    img_w: int, img_h: int,
    tr: ViewTransform,
) -> tuple[float, float] | None:
    """画布点击坐标 → 文档坐标（_on_canvas_click 的纯函数核心, 便于单测）。

    两段逆推:
      1) 画布 → 视图源图: 与 _refresh_view 完全相同的显示尺寸/居中
         偏移计算（含 int 取整）, 再按显示/源图像素比还原;
      2) 视图源图 → 文档: ViewTransform.image_to_doc。

    点落在显示区外返回 None。
    """
    scale = min(canvas_w / img_w, canvas_h / img_h)
    dw = max(1, int(img_w * scale))
    dh = max(1, int(img_h * scale))
    ox, oy = (canvas_w - dw) // 2, (canvas_h - dh) // 2
    if not (ox <= x < ox + dw and oy <= y < oy + dh):
        return None
    ix = (x - ox) * img_w / dw
    iy = (y - oy) * img_h / dh
    return tr.image_to_doc(ix, iy)


def _pick_part(state: FillState, doc_x: float, doc_y: float) -> int:
    """文档坐标点命中哪个部件（射线法, 后命中者优先——与渲染叠放一致）。"""
    hit = -1
    for i in range(len(state.decomposition.parts)):
        pts = state.effective_curve(i).to_contour(192)
        if _point_in_polygon(doc_x, doc_y, pts):
            hit = i
    return hit


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else None
    app = PatternApp(image_path=path)
    app.mainloop()


if __name__ == "__main__":
    main()
