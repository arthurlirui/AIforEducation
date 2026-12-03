"""run_real_experiments.py — 基于真实数据的 DotArtKit 实验 runner.

实现 docs/real_experiment_designs.md (2026-11-29) §1 的三项实验:

    E1-D  主对比   35 张真实测试图 (7 类 × 5) × 3 方法:
                   M1 Secord 基线 (亮度单层 WVS, 无深度)
                   M2 本文固定幂律 (三层深度感知管线, alpha=1.5)
                   M3 可学习映射 (DepthRadiusNet, 单层, 与 legacy 协议一致)
    E2-D  消融     35 图 × 6 配置:
                   full / no_depth_emphasis / no_cross_prune /
                   no_edge / no_bg_fill / no_semantic
    M3-T  训练     train_images/ (20 张真实图, 题材与测试集错开)
                   自监督训练 DepthRadiusNet

移植说明: legacy scripts/run_ijcai_experiments.py 属于 AIforPolkaDotsArt
时代 (from depth_kusama import ...), 其模块在包重构后已不存在, 无法运行.
本脚本把相同实验协议移植到当前 dotartkit 包 API 上:
    - M1/M3 复刻 legacy baseline_secord / method_learned 的算法参数;
    - M2 走 depth_kusama_polka_core (alpha=1.5, sigma=0.15, r_max=18,
      与论文 method 一致);
    - no_cross_prune 消融: 核心管线的跨层剪枝 gap 硬编码为 1.0
      (kusama_depth.py L268), 无参数开关, 故用 monkeypatch 临时替换
      prune_fine_against_large 为恒等函数 (仅本进程内生效).

结果目录布局 (设计方案 §0.2 约定):
    results/<run>/
        config.json            # 版本/git/种子/命令行, 一条命令可复现
        train/learned_radius_model.pt
        raw/main_results.json  raw/ablation_results.json
        imgs/                  # 渲染输出 (消融仅存每类首图)
        summary.csv  table_main.tex  table_ablation.tex

用法 (在 DotArtKit/ 下):
    py -X utf8 scripts/run_real_experiments.py --mode train
    py -X utf8 scripts/run_real_experiments.py --mode main
    py -X utf8 scripts/run_real_experiments.py --mode ablation
    py -X utf8 scripts/run_real_experiments.py --mode recompute
        # 指标定义修订后, 从已保存 PNG 离线重算, 无需重渲染
    py -X utf8 scripts/run_real_experiments.py --mode main --methods learned --append
        # 只重跑 learned 并更新已有行 (协议修订后补跑用)
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent  # DotArtKit/
sys.path.insert(0, str(ROOT))

from dotartkit.ops import voronoi
from dotartkit.ops.depth import (
    DEPTH_PALETTES,
    DepthEstimator,
    SemanticSegmentor,
    get_foreground_mask,
    normalize_depth,
    normalize_depth_foreground,
)
from dotartkit.styles import kusama_depth
from dotartkit.styles.kusama_depth import (
    depth_kusama_polka_core,
    draw_dots_dualcolor,
    draw_dots_singlecolor,
)

# ---------------------------------------------------------------------------
# 测试集定义: 7 类 × 5 张 = 35 张 (The Met Open Access CC0, 2026-11-29 采集).
# 类别对齐 docs/real_experiment_designs.md §1: portrait/landscape/still_life/
# animal/food/flowers + 额外补充 architecture. abstract 类因 The Met 无
# 公版抽象绘画未能采集 (详见 test_images/manifest.json note).
# ---------------------------------------------------------------------------

CATEGORIES = {
    "portrait":     "portrait_{i:02d}.jpg",
    "landscape":    "landscape_{i:02d}.jpg",
    "still_life":   "stilllife_{i:02d}.jpg",
    "animal":       "animal_{i:02d}.jpg",
    "architecture": "arch_{i:02d}.jpg",
    "food":         "food_{i:02d}.jpg",
    "flowers":      "flowers_{i:02d}.jpg",
}

SEED = 42
PALETTE = "black_red"
DEVICE_ULTRA = "0"      # ultralytics 设备号
DEVICE_TORCH = "cuda"   # torch 设备


# ---------------------------------------------------------------------------
# 基础设施
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def write_config(results: Path, args) -> None:
    versions = {}
    for mod in ("numpy", "cv2", "torch", "ultralytics", "scipy"):
        try:
            m = __import__(mod)
            versions[mod] = getattr(m, "__version__", "?")
        except Exception:
            versions[mod] = "not-installed"
    cfg = {
        "run": results.name,
        "created": datetime.now().isoformat(timespec="seconds"),
        "git_head": git_head(),
        "mode": args.mode,
        "seed": SEED,
        "palette": PALETTE,
        "versions": versions,
        "depth_model": {"path": "models/yolo26x-depth.pt",
                        "sha256": sha256_file(ROOT / "models/yolo26x-depth.pt")},
        "sem_model": {"path": "models/yolo26x-sem.pt",
                      "sha256": sha256_file(ROOT / "models/yolo26x-sem.pt")},
        "max_images": args.max_images,
        "test_manifest_exists": (ROOT / "test_images/manifest.json").exists(),
    }
    # 每次调用写一份 per-mode 配置; config.json 仅首次创建时写入,
    # 保留 run 的最初运行配置, 不被后续 --append / --mode recompute
    # 等调用覆盖 (D5 审阅修复: 旧实现最后一条命令会改写 config.json,
    # 使其不再反映 train/main 的原始运行参数).
    with open(results / f"config_{args.mode}.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    if not (results / "config.json").exists():
        with open(results / "config.json", "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)


def load_test_images(max_images: int) -> list[tuple[str, str, np.ndarray]]:
    """按类别顺序加载测试图, 长边预缩到 1024 (三类方法共用同一输入)."""
    out = []
    for cat, pattern in CATEGORIES.items():
        for i in range(1, 6):
            if len(out) >= max_images:
                return out
            path = ROOT / "test_images" / pattern.format(i=i)
            if not path.exists():
                continue
            img = cv2.imread(str(path))
            if img is None:
                continue
            scale = 1024 / max(img.shape[:2])
            if scale < 1.0:
                img = cv2.resize(img, (int(img.shape[1] * scale),
                                       int(img.shape[0] * scale)),
                                 interpolation=cv2.INTER_AREA)
            out.append((cat, path.name, img))
            if len(out) >= max_images:
                return out
    return out


def _bg_gray() -> float:
    """调色板背景色对应的灰度值 (指标的背景基准)."""
    bg = np.uint8(DEPTH_PALETTES[PALETTE]["bg"]).reshape(1, 1, 3)
    return float(cv2.cvtColor(bg, cv2.COLOR_BGR2GRAY)[0, 0])


def compute_metrics(canvas: np.ndarray, bg_bgr=None) -> dict:
    """点绘质量指标.

    n_cc: 连通域数 (≈ 点数); b_max: 最大连通域像素占比 (粘连程度);
    coverage: 非背景像素占比 (horror vacui 程度).

    修复记录 (2026-11-29): legacy 版本用 gray[0,0] (角落像素) 判背景.
    当角落恰好被点覆盖时, 整个背景区域被计为"前景", b_max 变成背景
    占比 (实测 arch_02: 假 b_max=0.735, 真实=0.0023) — 论文现有表格
    用的就是该缺陷指标. 现改为以调色板背景色 (bg_bgr) 为基准;
    bg_bgr=None 时回退角落像素 (兼容任意来源的图像).
    """
    gray = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
    if bg_bgr is not None:
        bg = np.uint8(bg_bgr).reshape(1, 1, 3)
        bg_g = float(cv2.cvtColor(bg, cv2.COLOR_BGR2GRAY)[0, 0])
    else:
        bg_g = float(gray[0, 0])
    mask = (gray != bg_g).astype(np.uint8)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    n_cc = max(stats.shape[0] - 1, 0)
    if n_cc > 0:
        areas = stats[1:, cv2.CC_STAT_AREA]
        b_max = float(areas.max()) / (canvas.shape[0] * canvas.shape[1])
        coverage = float(mask.sum()) / gray.size
    else:
        b_max = 0.0
        coverage = 0.0
    return {"n_cc": int(n_cc), "b_max": b_max, "coverage": coverage}


# ---------------------------------------------------------------------------
# M1: Secord 基线 (亮度单层 WVS) — 复刻 legacy baseline_secord
# ---------------------------------------------------------------------------

def baseline_secord(img: np.ndarray, n_points: int = 20000, n_iter: int = 8,
                    r_min: float = 1.0, r_max: float = 15.0,
                    seed: int = SEED) -> np.ndarray:
    rng = np.random.default_rng(seed)
    H, W = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    density = voronoi.compute_density(gray, gamma=1.2, invert=True)

    pts = voronoi.rejection_sample(density, n_points, rng)
    pts = voronoi.lloyd_relax(pts, density, n_iter=n_iter, rng=rng)

    xi = np.clip(pts[:, 0].astype(int), 0, W - 1)
    yi = np.clip(pts[:, 1].astype(int), 0, H - 1)
    local_d = density[yi, xi]
    ld = local_d / max(local_d.max(), 1e-9)
    radii = r_min + (r_max - r_min) * ld
    radii *= (1.0 + rng.normal(0, 0.15, radii.shape))
    radii = np.clip(radii, 0.3, r_max * 1.1)

    pts, radii = voronoi.prune_overlapping(pts, radii, gap=2.0)

    pal = DEPTH_PALETTES[PALETTE]
    canvas = np.full((H, W, 3), pal["bg"], dtype=np.uint8)
    draw_dots_singlecolor(canvas, pts, radii, pal["fg_dot"])
    return canvas


# ---------------------------------------------------------------------------
# M2: 本文方法 (固定幂律, 三层深度感知管线)
# ---------------------------------------------------------------------------

def method_fixed(img: np.ndarray) -> tuple[np.ndarray, dict]:
    canvas, stats = depth_kusama_polka_core(
        img, palette=PALETTE,
        depth_model_path=str(ROOT / "models/yolo26x-depth.pt"),
        sem_model_path=str(ROOT / "models/yolo26x-sem.pt"),
        device=DEVICE_ULTRA,
        alpha=1.5, sigma=0.15, r_max=18.0, seed=SEED)
    return canvas, stats


# ---------------------------------------------------------------------------
# M3: 可学习 depth-to-radius 映射 — 注入与 M2 相同的三层管线
#
# 协议修订记录 (2026-11-29, 真实数据实测):
#   legacy method_learned 用"单层 20000 点 + 全半径范围(1-18px)"渲染.
#   在 35 张真实图像上, 该协议在近景区让全部 20000 个大点相切粘连成
#   巨型连通块 (arch_02 实测: learned 与 fixed 的半径图逐像素统计几乎
#   相同, 但单层渲染 b_max=0.725 vs 三层 fixed=0.013) — 崩溃与学到的
#   映射无关, 是渲染协议的缺陷. 故 M3 改为与 M2 完全相同的三层管线
#   (depth_kusama_polka_core), 仅替换 radius 映射来源:
#   depth_aware_stipple 的半径经幂律反解为 d_eff 注入.
#   density 保持 M2 原版 — 论文贡献 4 的主张是"可学习深度-半径映射"
#   (DepthRadiusNet), 密度头是训练辅助; M2/M3 唯一差异 = 半径来源,
#   消融语义最干净. (训练侧同时给 density head 加了锚定项防塌缩,
#   见 learned.py StipplePerceptualLoss.density_align.)
# ---------------------------------------------------------------------------

def load_learned_model(ckpt: Path):
    from dotartkit.learned import DepthRadiusNet
    import torch
    model = DepthRadiusNet()
    # 权重为本管线自训练产物 (纯 state_dict), weights_only=True 更安全
    # 且消除 torch 2.6+ 的 FutureWarning.
    model.load_state_dict(torch.load(str(ckpt), map_location="cpu",
                                     weights_only=True))
    model.to(DEVICE_TORCH).eval()
    return model


@contextlib.contextmanager
def learned_radius_patched(model, gray_f: np.ndarray):
    """在三层管线内临时替换 radius 映射为学习版本.

    depth_aware_stipple 内部按幂律从 d_norm 计算 radius, 无注入口.
    这里先算学习半径图, 按模型全局范围 [r_min, r_max] 归一化为曲线
    t ∈ [0,1], 再经幂律反解为等效深度 d_eff = 1 - t^(1/alpha).

    语义澄清 (2026-12-04 审阅修正): depth_aware_stipple 每层有自己的
    (r_min_layer, r_max_layer, alpha_layer), 实际渲染半径为
    r_min_layer + (r_max_layer - r_min_layer) · t — 即学习半径曲线被
    逐层仿射重标到该层的半径区间, **并非学习半径的逐像素复现**
    (例: 学习半径 10px 在细点层 r∈[1,5] 实际渲染 ≈3.1px).
    M2 的固定幂律同样以每层参数进入同一公式, 故 M2/M3 的对比发生在
    "归一化半径曲线"空间, 协议公平; 论文描述 M3 时勿声明逐像素复现.
    """
    from dotartkit.learned import learned_depth_to_radius

    orig_stipple = kusama_depth.depth_aware_stipple

    def stipple_wrapper(density, d_norm, **kw):
        g = gray_f
        if g.shape[:2] != d_norm.shape[:2]:
            # 管线内部按 target_long_edge 缩放后 d_norm 尺寸可能与
            # 传入的灰度图不同 (load 侧预缩放假设被打破时),
            # 同步缩放保证形状一致 (D8 审阅修复).
            g = cv2.resize(g, (d_norm.shape[1], d_norm.shape[0]),
                           interpolation=cv2.INTER_AREA)
        rm = learned_depth_to_radius(model, d_norm, g, sigma=0.0,
                                     device=DEVICE_TORCH)
        t = np.clip((rm - model.r_min) / max(model.r_max - model.r_min, 1e-6),
                    0.0, 1.0)
        alpha = kw.get("alpha", 1.5)
        d_eff = (1.0 - np.power(t, 1.0 / alpha)).astype(np.float32)
        return orig_stipple(density, d_eff, **kw)

    kusama_depth.depth_aware_stipple = stipple_wrapper
    try:
        yield
    finally:
        kusama_depth.depth_aware_stipple = orig_stipple


def method_learned(img: np.ndarray, model, seed: int = SEED) -> np.ndarray:
    """M3: 完整三层管线 + 学习半径映射 (与 M2 唯一差异 = 半径来源)."""
    gray_f = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    with learned_radius_patched(model, gray_f):
        canvas, _stats = depth_kusama_polka_core(
            img, palette=PALETTE,
            depth_model_path=str(ROOT / "models/yolo26x-depth.pt"),
            sem_model_path=str(ROOT / "models/yolo26x-sem.pt"),
            device=DEVICE_ULTRA,
            alpha=1.5, sigma=0.15, r_max=18.0, seed=seed)
    return canvas


# ---------------------------------------------------------------------------
# E2-D 消融: no_cross_prune 需要 monkeypatch (跨层剪枝 gap 硬编码)
# ---------------------------------------------------------------------------

@contextlib.contextmanager
def cross_prune_disabled():
    original = kusama_depth.prune_fine_against_large
    kusama_depth.prune_fine_against_large = (
        lambda pts_fine, rad_fine, pts_large, rad_large, gap=1.0:
        (pts_fine, rad_fine))
    try:
        yield
    finally:
        kusama_depth.prune_fine_against_large = original


ABLATION_CONFIGS = [
    ("full",              {},                                   False),
    ("no_depth_emphasis", {"multi_scale": False},               False),
    ("no_cross_prune",    {},                                   True),
    ("no_edge",           {"edge_enhance": False},              False),
    ("no_bg_fill",        {"bg_fill": False},                   False),
    ("no_semantic",       {"semantic_aware": False},            False),
]


def run_ablation_variant(img: np.ndarray, overrides: dict, disable_cross_prune: bool):
    ctx = cross_prune_disabled() if disable_cross_prune else contextlib.nullcontext()
    with ctx:
        canvas, stats = depth_kusama_polka_core(
            img, palette=PALETTE,
            depth_model_path=str(ROOT / "models/yolo26x-depth.pt"),
            sem_model_path=str(ROOT / "models/yolo26x-sem.pt"),
            device=DEVICE_ULTRA,
            alpha=1.5, sigma=0.15, r_max=18.0, seed=SEED,
            **overrides)
    return canvas, stats


# ---------------------------------------------------------------------------
# 聚合与表格输出
# ---------------------------------------------------------------------------

def agg(values: list) -> tuple[float, float]:
    return float(np.mean(values)), float(np.std(values))


def fmt(m: float, s: float, pct: bool = False, prec: int = 2) -> str:
    scale = 100.0 if pct else 1.0
    return f"{m * scale:.{prec}f}$\\pm${s * scale:.{prec}f}"


def summarize_main(rows: list, results: Path) -> None:
    methods = [("secord", "Secord \\citep{secord2002} (luminance-only)"),
               ("fixed",  "Ours (fixed power law)"),
               ("learned", "Ours (learned)")]
    table = [
        "\\begin{tabular}{lrrrr}",
        "\\toprule",
        "Method & $N_{\\text{cc}}$ & $B_{\\max}$ (\\%) & Coverage (\\%) & Time (s) \\\\",
        "\\midrule",
    ]
    summary_rows = []
    for key, label in methods:
        valid = [r for r in rows if key in r and f"{key}_error" not in r]
        if not valid:
            continue
        m_ncc, s_ncc = agg([r[key]["n_cc"] for r in valid])
        m_b, s_b = agg([r[key]["b_max"] for r in valid])
        m_c, s_c = agg([r[key]["coverage"] for r in valid])
        m_t, s_t = agg([r[f"{key}_time"] for r in valid])
        table.append(
            f"{label} & {m_ncc:.0f}$\\pm${s_ncc:.0f} & "
            f"{fmt(m_b, s_b, pct=True, prec=2)} & "
            f"{fmt(m_c, s_c, pct=True, prec=1)} & "
            f"{m_t:.1f}$\\pm${s_t:.1f} \\\\")
        summary_rows.append({
            "method": key, "n": len(valid),
            "n_cc_mean": m_ncc, "n_cc_std": s_ncc,
            "b_max_mean": m_b, "b_max_std": s_b,
            "coverage_mean": m_c, "coverage_std": s_c,
            "time_mean": m_t, "time_std": s_t,
        })
    table += ["\\bottomrule", "\\end{tabular}"]
    (results / "table_main.tex").write_text("\n".join(table), encoding="utf-8")

    # 逐图 CSV
    with open(results / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["category", "filename", "method",
                    "n_cc", "b_max", "coverage", "time_s"])
        for r in rows:
            for key, _ in methods:
                if key in r and f"{key}_error" not in r:
                    w.writerow([r["category"], r["filename"], key,
                                r[key]["n_cc"], f"{r[key]['b_max']:.5f}",
                                f"{r[key]['coverage']:.4f}",
                                f"{r[f'{key}_time']:.1f}"])

    with open(results / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary_rows, f, indent=2)
    print("\n" + "=" * 70)
    for s in summary_rows:
        print(f"  {s['method']}: n={s['n']}  b_max={s['b_max_mean']:.4f}"
              f"±{s['b_max_std']:.4f}  "
              f"coverage={s['coverage_mean']:.3f}  time={s['time_mean']:.1f}s")


def summarize_ablation(rows: list, results: Path) -> None:
    configs = [c[0] for c in ABLATION_CONFIGS]
    table = [
        "\\begin{tabular}{lrrr}",
        "\\toprule",
        "Configuration & $N_{\\text{cc}}$ & $B_{\\max}$ (\\%) & Coverage (\\%) \\\\",
        "\\midrule",
    ]
    summary = []
    for cfg in configs:
        valid = [r for r in rows if r["config"] == cfg and "error" not in r]
        if not valid:
            continue
        m_ncc, s_ncc = agg([r["n_cc"] for r in valid])
        m_b, s_b = agg([r["b_max"] for r in valid])
        m_c, s_c = agg([r["coverage"] for r in valid])
        table.append(f"{cfg.replace('_', ' ')} & {m_ncc:.0f}$\\pm${s_ncc:.0f} & "
                     f"{fmt(m_b, s_b, pct=True, prec=2)} & "
                     f"{fmt(m_c, s_c, pct=True, prec=1)} \\\\")
        summary.append({"config": cfg, "n": len(valid),
                        "n_cc_mean": m_ncc, "n_cc_std": s_ncc,
                        "b_max_mean": m_b, "b_max_std": s_b,
                        "coverage_mean": m_c, "coverage_std": s_c})
    table += ["\\bottomrule", "\\end{tabular}"]
    (results / "table_ablation.tex").write_text("\n".join(table), encoding="utf-8")
    with open(results / "ablation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("\n" + "=" * 70)
    for s in summary:
        print(f"  {s['config']}: n={s['n']}  b_max={s['b_max_mean']:.4f}"
              f"±{s['b_max_std']:.4f}  coverage={s['coverage_mean']:.3f}")


# ---------------------------------------------------------------------------
# 三种模式
# ---------------------------------------------------------------------------

def mode_train(results: Path, args) -> None:
    """M3-T: 用 train_images/ 自监督训练 DepthRadiusNet."""
    from dotartkit.learned import train_depth_radius_net
    from dotartkit.ops.depth import DepthEstimator as DE

    train_dir = ROOT / "train_images"
    files = sorted(train_dir.glob("train_*.jpg"))
    if len(files) < 5:
        sys.exit(f"[Error] train_images/ 只有 {len(files)} 张图, "
                 f"先运行 collect_test_images.py --train 20")

    depth_est = DE(str(ROOT / "models/yolo26x-depth.pt"), device=DEVICE_ULTRA)
    pairs = []
    for fp in files:
        img = cv2.imread(str(fp))
        scale = 512 / max(img.shape[:2])   # 训练下采样到 512², 控显存/时长
        img_s = cv2.resize(img, (int(img.shape[1] * scale),
                                 int(img.shape[0] * scale)),
                           interpolation=cv2.INTER_AREA)
        depth = depth_est.predict(img_s)
        d_norm = normalize_depth(depth, percentile_clip=2.0)
        gray = cv2.cvtColor(img_s, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
        pairs.append((d_norm.astype(np.float32), gray))
        print(f"  [train-feat] {fp.name}  d̂∈[{d_norm.min():.2f},{d_norm.max():.2f}]")

    t0 = time.time()
    (results / "train").mkdir(parents=True, exist_ok=True)  # torch.save 前须存在
    model = train_depth_radius_net(
        pairs, epochs=args.epochs, lr=1e-3, device=DEVICE_TORCH,
        save_path=str(results / "train" / "learned_radius_model.pt"))
    log = {"n_train_images": len(pairs), "epochs": args.epochs,
           "train_time_s": round(time.time() - t0, 1),
           "train_files": [f.name for f in files]}
    with open(results / "train" / "train_log.json", "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)
    print(f"Training done in {log['train_time_s']}s")


def mode_main(results: Path, args) -> None:
    images = load_test_images(args.max_images)
    methods = {m.strip() for m in args.methods.split(",")}
    print(f"E1-D main comparison: {len(images)} images × methods={sorted(methods)}"
          + (" (append 模式, 更新已有行)" if args.append else ""))
    if not images:
        sys.exit("[Error] test_images/ 为空, 先运行 collect_test_images.py")

    ckpt = results / "train" / "learned_radius_model.pt"
    model = None
    if "learned" in methods:
        if ckpt.exists():
            model = load_learned_model(ckpt)
            print(f"M3 learned model: {ckpt}")
        else:
            print("[Warn] learned ckpt 不存在, M3 跳过 (先 --mode train)")
            methods.discard("learned")

    # --append: 载入已有逐图结果, 只重算指定方法并覆盖对应字段
    raw_path = results / "raw" / "main_results.json"
    if args.append and raw_path.exists():
        rows = json.loads(raw_path.read_text(encoding="utf-8"))
        by_name = {r["filename"]: r for r in rows}
        print(f"  loaded {len(rows)} existing rows")
    else:
        rows, by_name = [], {}

    imgs_dir = results / "imgs"
    imgs_dir.mkdir(parents=True, exist_ok=True)
    for idx, (cat, fname, img) in enumerate(images, 1):
        print(f"\n[{idx}/{len(images)}] ({cat}) {fname}")
        row = by_name.get(fname)
        if row is None:
            row = {"category": cat, "filename": fname}
            rows.append(row)
            by_name[fname] = row

        if "secord" in methods:
            try:
                t0 = time.time()
                canvas = baseline_secord(img)
                row["secord_time"] = round(time.time() - t0, 2)
                row.pop("secord_error", None)
                row["secord"] = compute_metrics(canvas, bg_bgr=DEPTH_PALETTES[PALETTE]["bg"])
                cv2.imwrite(str(imgs_dir /
                                f"{cat}_{Path(fname).stem}_secord.png"), canvas)
                print(f"  secord : {row['secord']}  ({row['secord_time']}s)")
            except Exception as e:
                row["secord_error"] = repr(e)
                print(f"  secord : ERROR {e}")

        if "fixed" in methods:
            try:
                t0 = time.time()
                canvas, stats = method_fixed(img)
                row["fixed_time"] = round(time.time() - t0, 2)
                row.pop("fixed_error", None)
                row["fixed"] = compute_metrics(canvas, bg_bgr=DEPTH_PALETTES[PALETTE]["bg"])
                row["fixed_stats"] = {
                    "n_total_dots": stats.get("n_total_dots"),
                    "radius_range": stats.get("radius_range"),
                    "fg_pixel_ratio": stats.get("fg_pixel_ratio"),
                }
                cv2.imwrite(str(imgs_dir /
                                f"{cat}_{Path(fname).stem}_fixed.png"), canvas)
                print(f"  fixed  : {row['fixed']}  ({row['fixed_time']}s)")
            except Exception as e:
                row["fixed_error"] = repr(e)
                print(f"  fixed  : ERROR {e}")

        if model is not None:
            try:
                t0 = time.time()
                canvas = method_learned(img, model)
                row["learned_time"] = round(time.time() - t0, 2)
                row.pop("learned_error", None)
                row["learned"] = compute_metrics(canvas, bg_bgr=DEPTH_PALETTES[PALETTE]["bg"])
                cv2.imwrite(str(imgs_dir /
                                f"{cat}_{Path(fname).stem}_learned.png"), canvas)
                print(f"  learned: {row['learned']}  ({row['learned_time']}s)")
            except Exception as e:
                row["learned_error"] = repr(e)
                print(f"  learned: ERROR {e}")

        raw_path.parent.mkdir(exist_ok=True)
        with open(raw_path, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False, default=str)

    summarize_main(rows, results)
    print(f"\nResults -> {results}")


def mode_recompute(results: Path, args) -> None:
    """从已保存的渲染 PNG 重算指标 (修复背景色基准后无需重渲染).

    main: imgs/{cat}_{stem}_{method}.png → 更新 raw/main_results.json;
    ablation: imgs_ablation/ 若有对应 PNG 也一并重算 (缺失的行跳过,
    由完整重跑补齐).
    """
    bg = DEPTH_PALETTES[PALETTE]["bg"]
    raw_main = results / "raw" / "main_results.json"
    if raw_main.exists():
        rows = json.loads(raw_main.read_text(encoding="utf-8"))
        for row in rows:
            for method in ("secord", "fixed", "learned"):
                if method not in row:
                    continue
                png = results / "imgs" / (
                    f"{row['category']}_{Path(row['filename']).stem}_{method}.png")
                if png.exists():
                    canvas = cv2.imread(str(png))
                    if canvas is not None:
                        row[method] = compute_metrics(canvas, bg_bgr=bg)
        with open(raw_main, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False, default=str)
        summarize_main(rows, results)
        print(f"main metrics recomputed -> {raw_main}")

    raw_abl = results / "raw" / "ablation_results.json"
    if raw_abl.exists():
        rows = json.loads(raw_abl.read_text(encoding="utf-8"))
        n_recomputed = 0
        for row in rows:
            png = results / "imgs_ablation" / (
                f"{row['category']}_{Path(row['filename']).stem}_{row['config']}.png")
            if png.exists():
                canvas = cv2.imread(str(png))
                if canvas is not None:
                    m = compute_metrics(canvas, bg_bgr=bg)
                    row["n_cc"], row["b_max"], row["coverage"] = \
                        m["n_cc"], m["b_max"], m["coverage"]
                    n_recomputed += 1
        with open(raw_abl, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False, default=str)
        # D6 审阅修复: 重算后同步刷新消融表格与汇总, 避免陈旧
        summarize_ablation(rows, results)
        print(f"ablation rows recomputed: {n_recomputed}/{len(rows)} "
              f"(其余需完整重跑 --mode ablation)")


def mode_ablation(results: Path, args) -> None:
    images = load_test_images(args.max_images)
    print(f"E2-D ablation: {len(images)} images × {len(ABLATION_CONFIGS)} configs")
    if not images:
        sys.exit("[Error] test_images/ 为空")

    imgs_dir = results / "imgs_ablation"
    imgs_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, (cat, fname, img) in enumerate(images, 1):
        for cfg_name, overrides, disable_prune in ABLATION_CONFIGS:
            print(f"\n[{idx}/{len(images)}] ({cat}) {fname} :: {cfg_name}")
            row = {"category": cat, "filename": fname, "config": cfg_name}
            try:
                t0 = time.time()
                canvas, stats = run_ablation_variant(img, overrides, disable_prune)
                row["time"] = round(time.time() - t0, 2)
                row.update(compute_metrics(canvas, bg_bgr=DEPTH_PALETTES[PALETTE]["bg"]))
                row["n_total_dots"] = stats.get("n_total_dots")
                # 全量保存渲染 (2026-11-29 修订: 指标修复后可离线重算)
                cv2.imwrite(str(imgs_dir /
                                f"{cat}_{Path(fname).stem}_{cfg_name}.png"),
                            canvas)
                print(f"  {row['n_cc']} cc, b_max={row['b_max']:.4f}, "
                      f"cov={row['coverage']:.3f}  ({row['time']}s)")
            except Exception as e:
                row["error"] = repr(e)
                print(f"  ERROR {e}")
            rows.append(row)
            raw_dir = results / "raw"
            raw_dir.mkdir(exist_ok=True)
            with open(raw_dir / "ablation_results.json", "w",
                      encoding="utf-8") as f:
                json.dump(rows, f, indent=2, ensure_ascii=False, default=str)

    summarize_ablation(rows, results)
    print(f"\nResults -> {results}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    p = argparse.ArgumentParser(description="Real-data experiments per "
                                            "docs/real_experiment_designs.md")
    p.add_argument("--mode", choices=["train", "main", "ablation", "recompute"],
                   required=True)
    p.add_argument("--run", default=None,
                   help="结果目录名 (默认 results/real_<date>)")
    p.add_argument("--max-images", type=int, default=35,
                   help="加载数目上限 (默认 35 = 7 类 × 5 全集; 旧默认 30 "
                        "会静默丢弃排最后的 flowers 类)")
    p.add_argument("--epochs", type=int, default=50, help="train 模式 epoch 数")
    p.add_argument("--methods", default="secord,fixed,learned",
                   help="main 模式要跑的方法 (逗号分隔: secord,fixed,learned)")
    p.add_argument("--append", action="store_true",
                   help="main 模式: 载入已有 raw/main_results.json, "
                        "只重算 --methods 指定的方法并覆盖对应字段")
    args = p.parse_args()

    run_name = args.run or f"real_{datetime.now().strftime('%Y-%m-%d')}"
    results = ROOT / "results" / run_name
    results.mkdir(parents=True, exist_ok=True)
    write_config(results, args)

    if args.mode == "train":
        mode_train(results, args)
    elif args.mode == "main":
        mode_main(results, args)
    elif args.mode == "recompute":
        mode_recompute(results, args)
    else:
        mode_ablation(results, args)


if __name__ == "__main__":
    main()
