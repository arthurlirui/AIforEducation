"""learned.py — 可学习深度→点半径映射 (IJCAI 论文的 AI 贡献).

用轻量 CNN 替代固定幂律公式
``r = r_min + (r_max - r_min) · (1 - d̂)^α · (1 + ε)``,
从感知监督学习最优深度→半径映射.

**可选依赖**: ``torch``. 无 torch 时本模块所有类/函数抛 ImportError,
但其余流派 (seurat / kusama_basic / stipple_pure 等) 不受影响.

网络结构:
    输入 (6 通道): 归一化深度 d̂, 亮度 I_gray, 深度梯度 |∇d̂|,
                   亮度梯度 |∇I|, 平均曲率 κ (符号), 高斯曲率符号
    输出 (2 通道): 半径 r ∈ [r_min, r_max], 密度权重 w ∈ [0,1]
    4 conv 层, <60K 参数, 保持可解释性.

训练模式:
    1. 监督: 从艺术家标注的点分布学习 (如有)
    2. 自监督: 优化几何感知感知目标:
       - 深度对齐 (近景大点)
       - 曲率对齐: 凸面 (κ>0, 球顶) 半径放大, 凹/鞍面缩小
       - 凹面密度加密: 密度头在 κ<0 处输出更高密度 (顺应表面转折)
       - 覆盖率 + 半径直方图 (soft-histogram, 可微)
"""

from __future__ import annotations

import numpy as np
from typing import Optional

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    _HAS_TORCH = True
except ImportError:
    torch = None  # type: ignore
    nn = None  # type: ignore
    F = None  # type: ignore
    _HAS_TORCH = False


def has_torch() -> bool:
    """返回 torch 是否可用."""
    return _HAS_TORCH


# ---------------------------------------------------------------------------
# 1. DepthRadiusNet
# ---------------------------------------------------------------------------

if _HAS_TORCH:

    class DepthRadiusNet(nn.Module):
        """轻量 CNN, 像素级特征 → 点半径 + 密度权重."""

        def __init__(self,
                     r_min: float = 1.0,
                     r_max: float = 18.0,
                     in_channels: int = 6,
                     hidden_width: int = 32):
            super().__init__()
            self.r_min = r_min
            self.r_max = r_max
            self.features = nn.Sequential(
                nn.Conv2d(in_channels, hidden_width, 3, padding=1),
                nn.ReLU(inplace=True),
                nn.Conv2d(hidden_width, hidden_width, 3, padding=1),
                nn.ReLU(inplace=True),
                nn.Conv2d(hidden_width, hidden_width, 3, padding=1),
                nn.ReLU(inplace=True),
            )
            self.radius_head = nn.Conv2d(hidden_width, 1, 1)
            self.density_head = nn.Conv2d(hidden_width, 1, 1)

        def forward(self, x):
            h = self.features(x)
            radius_raw = torch.sigmoid(self.radius_head(h))
            radius = self.r_min + (self.r_max - self.r_min) * radius_raw
            density = torch.sigmoid(self.density_head(h))
            return radius, density

        def predict_numpy(self,
                          d_norm: np.ndarray,
                          gray: np.ndarray,
                          device: str = "cpu") -> tuple[np.ndarray, np.ndarray]:
            """numpy 输入 → numpy 输出. 返回 (radius, density), 均 (H,W).

            输入 6 通道: d̂, I_gray, |∇d̂|, |∇I|, κ_mean (符号), K 符号.
            """
            from .ops.geometry import geometry_fields
            self.to(device)   # 幂等: 推理路径参数须与输入张量同 device
            d_tensor = torch.from_numpy(d_norm).float().unsqueeze(0).unsqueeze(0)
            g_tensor = torch.from_numpy(gray).float().unsqueeze(0).unsqueeze(0)

            d_grad_x = F.pad(d_tensor[:, :, :, 1:] - d_tensor[:, :, :, :-1], (0, 1))
            d_grad_y = F.pad(d_tensor[:, :, 1:, :] - d_tensor[:, :, :-1, :], (0, 0, 0, 1))
            d_grad = torch.sqrt(d_grad_x ** 2 + d_grad_y ** 2)

            g_grad_x = F.pad(g_tensor[:, :, :, 1:] - g_tensor[:, :, :, :-1], (0, 1))
            g_grad_y = F.pad(g_tensor[:, :, 1:, :] - g_tensor[:, :, :-1, :], (0, 0, 0, 1))
            g_grad = torch.sqrt(g_grad_x ** 2 + g_grad_y ** 2)

            d_grad = d_grad / (d_grad.max() + 1e-8)
            g_grad = g_grad / (g_grad.max() + 1e-8)

            # 几何场 (曲率): numpy 计算后拼回张量
            geo = geometry_fields(d_norm)
            k_tensor = torch.from_numpy(geo["kappa"]).float().unsqueeze(0).unsqueeze(0)
            kg_tensor = torch.from_numpy(geo["gauss_sign"]).float().unsqueeze(0).unsqueeze(0)

            x = torch.cat([d_tensor, g_tensor, d_grad, g_grad,
                           k_tensor, kg_tensor], dim=1).to(device)
            self.eval()
            with torch.no_grad():
                radius, density = self.forward(x)
            # 显式维度索引: H 或 W 为 1 时 squeeze() 会错误降维
            return (radius.squeeze(0).squeeze(0).cpu().numpy(),
                    density.squeeze(0).squeeze(0).cpu().numpy())

else:
    # torch 不可用时定义占位符, 实例化即抛 ImportError
    class DepthRadiusNet:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            raise ImportError("DepthRadiusNet 需要 torch: pip install torch")


# ---------------------------------------------------------------------------
# 2. 感知损失
# ---------------------------------------------------------------------------

if _HAS_TORCH:

    class StipplePerceptualLoss(nn.Module):
        """几何感知点绘损失 v2.

        六项能量:
        1. depth_align    半径归一后对齐 (1-d̂)        — 近景大点
        2. curvature_align 半径对齐 0.5+0.5κ (凸=大)   — 曲率响应
        3. concavity_density 密度对齐 (1-κ)/2 (凹=密)  — 凹面加密顺应表面
        4. coverage       覆盖率 → target              — horror vacui
        5. histogram      半径分布 → 目标 (小点长尾)
        6. smoothness     半径场 TV 正则
        """

        def __init__(self,
                     target_coverage: float = 0.28,
                     depth_alignment_weight: float = 1.0,
                     curvature_weight: float = 0.8,
                     concavity_weight: float = 0.4,
                     coverage_weight: float = 0.5,
                     histogram_weight: float = 0.3,
                     target_radius_hist: Optional[np.ndarray] = None,
                     n_hist_bins: int = 20,
                     r_min: float = 1.0,
                     r_max: float = 18.0,
                     alpha: float = 1.5,
                     density_alignment_weight: float = 0.5,
                     density_beta: float = 0.6):
            super().__init__()
            self.target_coverage = target_coverage
            # depth_align 的幂律锚点参数 (修复: 见 forward 内注释)
            self.r_min = r_min
            self.r_max = r_max
            self.alpha = alpha
            # density 锚定: 见 forward 内 density_align 注释
            self.density_align_w = density_alignment_weight
            self.density_beta = density_beta
            self.depth_align_w = depth_alignment_weight
            self.curv_w = curvature_weight
            self.concav_w = concavity_weight
            self.coverage_w = coverage_weight
            self.hist_w = histogram_weight
            self.n_bins = n_hist_bins

            if target_radius_hist is not None:
                self.register_buffer('target_hist',
                                     torch.from_numpy(target_radius_hist).float())
            else:
                bins = np.linspace(0, 1, n_hist_bins + 1)
                centers = (bins[:-1] + bins[1:]) / 2
                hist = np.exp(-3 * centers)
                hist = hist / hist.sum()
                self.register_buffer('target_hist', torch.from_numpy(hist).float())

        def forward(self, radius, density, d_norm, kappa=None):
            losses = {}
            near_weight = 1.0 - d_norm
            r_min = radius.min()
            r_max = radius.max() + 1e-8
            r_norm = (radius - r_min) / (r_max - r_min)
            # depth_align 锚定到绝对幂律目标而非 min-max 归一比较:
            # 旧实现 r_norm vs near_weight 是尺度无关的, 与 coverage 项
            # (可用 density→0 + radius→max 的退化解满足) 组合时训练会
            # 塌缩成"半径全图最大"——渲染时大点粘连成单一巨块
            # (2026-11-29 真实数据训练实测发现). 锚定后 radius 被约束在
            # 幂律附近, 曲率/凹度项在其上做修正.
            r_target = self.r_min + (self.r_max - self.r_min) * \
                torch.pow(near_weight.clamp(0.0, 1.0), self.alpha)
            losses['depth_align'] = F.mse_loss(radius, r_target)
            # density 锚定: coverage 项 ((density·π·r²−target)²) 的最优解
            # 之一是 density→0, 无锚训练时 density head 会整体塌缩到 ~0
            # (2026-11-29 真实数据训练实测: density p90≈0.02). 渲染期
            # learned_depth_to_density 将其与亮度密度复合并归一化后,
            # 塌缩的 density head 会把复合场放大成尖峰分布, 点采样坍缩
            # 成巨块. 锚定到深度先验 (1-d̂)^β (β 与主管线 beta 一致),
            # 凹度项在其上做修正.
            density_target = torch.pow(near_weight.clamp(0.0, 1.0),
                                       self.density_beta)
            losses['density_align'] = F.mse_loss(density, density_target)

            # 曲率对齐: κ ∈ [-1,1] → 目标 0.5+0.5κ (凸面半径大)
            if kappa is not None:
                curv_target = 0.5 + 0.5 * kappa
                losses['curvature_align'] = F.mse_loss(r_norm, curv_target)
                # 凹面密度加密: κ<0 处密度高 (表面转折复杂 → 更多点)
                concav_target = torch.clamp(0.5 - 0.5 * kappa, 0.05, 1.0)
                losses['concavity_density'] = F.mse_loss(density, concav_target)
            else:
                losses['curvature_align'] = torch.zeros((), device=radius.device)
                losses['concavity_density'] = torch.zeros((), device=radius.device)

            approx_coverage = (density * torch.pi * radius ** 2).mean()
            losses['coverage'] = (approx_coverage - self.target_coverage) ** 2

            # soft-histogram: 对 bin 中心的三角核加权求和 (可微).
            # torch.histc 不支持 autograd, 历史版本该项对训练无梯度贡献.
            r_flat = r_norm.flatten()
            width = 1.0 / self.n_bins
            centers = (torch.arange(self.n_bins, device=radius.device,
                                    dtype=torch.float32) + 0.5) * width
            tri = torch.clamp(1.0 - (r_flat[:, None] - centers[None, :]).abs()
                              / width, min=0.0)
            hist_pred = tri.sum(dim=0)
            hist_pred = hist_pred / (hist_pred.sum() + 1e-8)
            losses['histogram'] = F.mse_loss(hist_pred, self.target_hist)

            r_tv = (radius[:, :, :, 1:] - radius[:, :, :, :-1]).abs().mean() + \
                   (radius[:, :, 1:, :] - radius[:, :, :-1, :]).abs().mean()
            losses['smoothness'] = r_tv

            losses['total'] = (
                self.depth_align_w * losses['depth_align'] +
                self.density_align_w * losses['density_align'] +
                self.curv_w * losses['curvature_align'] +
                self.concav_w * losses['concavity_density'] +
                self.coverage_w * losses['coverage'] +
                self.hist_w * losses['histogram'] +
                0.1 * losses['smoothness']
            )
            return losses

else:
    class StipplePerceptualLoss:  # type: ignore[no-redef]
        def __init__(self, *args, **kwargs):
            raise ImportError("StipplePerceptualLoss 需要 torch: pip install torch")


# ---------------------------------------------------------------------------
# 3. 训练循环
# ---------------------------------------------------------------------------

def train_depth_radius_net(
        train_images: list,
        r_min: float = 1.0,
        r_max: float = 18.0,
        epochs: int = 50,
        lr: float = 1e-3,
        device: str = "cpu",
        save_path: Optional[str] = None):
    """训练 DepthRadiusNet.

    Parameters
    ----------
    train_images : list of (d_norm, gray) 元组, 各 (H,W) float32
    """
    if not _HAS_TORCH:
        raise ImportError("train_depth_radius_net 需要 torch: pip install torch")

    model = DepthRadiusNet(r_min=r_min, r_max=r_max).to(device)
    # 损失的 target_hist 是 register_buffer, 必须随模型迁移到同一 device,
    # 否则 CUDA 训练时 histogram 项 CPU/CUDA 混用报错 (CPU 训练不显形).
    # r_min/r_max/alpha 与 DepthRadiusNet 及固定幂律基线保持一致,
    # 保证 depth_align 锚点与 M2 基线可比.
    criterion = StipplePerceptualLoss(target_coverage=0.28,
                                      r_min=r_min, r_max=r_max,
                                      alpha=1.5).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    from .ops.geometry import geometry_fields
    features = []
    for d_norm, gray in train_images:
        d_t = torch.from_numpy(d_norm).float().unsqueeze(0).unsqueeze(0)
        g_t = torch.from_numpy(gray).float().unsqueeze(0).unsqueeze(0)
        d_gx = F.pad(d_t[:, :, :, 1:] - d_t[:, :, :, :-1], (0, 1))
        d_gy = F.pad(d_t[:, :, 1:, :] - d_t[:, :, :-1, :], (0, 0, 0, 1))
        d_g = torch.sqrt(d_gx ** 2 + d_gy ** 2)
        d_g = d_g / (d_g.max() + 1e-8)
        g_gx = F.pad(g_t[:, :, :, 1:] - g_t[:, :, :, :-1], (0, 1))
        g_gy = F.pad(g_t[:, :, 1:, :] - g_t[:, :, :-1, :], (0, 0, 0, 1))
        g_g = torch.sqrt(g_gx ** 2 + g_gy ** 2)
        g_g = g_g / (g_g.max() + 1e-8)
        geo = geometry_fields(d_norm)
        k_t = torch.from_numpy(geo["kappa"]).float().unsqueeze(0).unsqueeze(0)
        kg_t = torch.from_numpy(geo["gauss_sign"]).float().unsqueeze(0).unsqueeze(0)
        x = torch.cat([d_t, g_t, d_g, g_g, k_t, kg_t], dim=1).to(device)
        features.append((x, d_t.to(device), d_g.to(device),
                         k_t.to(device)))

    print(f"[train_depth_radius_net] {len(features)} imgs, {epochs} epochs, lr={lr}, device={device}")
    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        for x, d_n, d_gr, k in features:
            optimizer.zero_grad()
            radius, density = model(x)
            losses = criterion(radius, density, d_n, kappa=k)
            losses['total'].backward()
            optimizer.step()
            total_loss += losses['total'].item()
        if (epoch + 1) % 10 == 0 or epoch == 0:
            print(f"  Epoch {epoch+1}/{epochs}: loss={total_loss/len(features):.6f}")

    if save_path:
        torch.save(model.state_dict(), save_path)
        print(f"  Saved model to {save_path}")
    return model


# ---------------------------------------------------------------------------
# 4. 与现有 pipeline 集成
# ---------------------------------------------------------------------------

def learned_depth_to_radius(model, d_norm, gray,
                            sigma: float = 0.12,
                            device: str = "cpu",
                            rng: Optional[np.random.Generator] = None) -> np.ndarray:
    """固定 depth_to_radius 的可学习替代."""
    if rng is None:
        rng = np.random.default_rng()
    radius_map, _ = model.predict_numpy(d_norm, gray, device=device)
    if sigma > 0:
        radius_map *= (1.0 + rng.normal(0, sigma, radius_map.shape))
    return np.clip(radius_map, 0.3, model.r_max * 1.1).astype(np.float32)


def learned_depth_to_density(model, d_norm, gray,
                             device: str = "cpu") -> np.ndarray:
    """固定 depth_to_density 的可学习替代."""
    from .ops.voronoi import compute_density
    _, density_map = model.predict_numpy(d_norm, gray, device=device)
    gray_u8 = (gray * 255).astype(np.uint8)
    lum_density = compute_density(gray_u8, gamma=1.2, invert=True)
    composite = np.sqrt(density_map * lum_density)
    c_max = composite.max()
    if c_max > 1e-9:
        composite /= c_max
    return composite.astype(np.float32)


def compare_fixed_vs_learned(d_norm: np.ndarray,
                             gray: np.ndarray,
                             model=None,
                             r_min: float = 1.0,
                             r_max: float = 18.0,
                             alpha: float = 1.5,
                             sigma: float = 0.12,
                             device: str = "cpu") -> dict:
    """对比固定幂律 vs. 可学习映射, 返回消融指标."""
    rng = np.random.default_rng(42)
    depth_weight = np.power(1.0 - d_norm, alpha)
    fixed_radius = r_min + (r_max - r_min) * depth_weight
    if sigma > 0:
        fixed_radius *= (1.0 + rng.normal(0, sigma, fixed_radius.shape))
    fixed_radius = np.clip(fixed_radius, 0.3, r_max * 1.1)

    if model is not None:
        learned_radius = learned_depth_to_radius(model, d_norm, gray, sigma=sigma, device=device, rng=rng)
    else:
        learned_radius = fixed_radius

    return {
        'fixed_radius_mean': float(fixed_radius.mean()),
        'fixed_radius_std': float(fixed_radius.std()),
        'fixed_radius_range': (float(fixed_radius.min()), float(fixed_radius.max())),
        'learned_radius_mean': float(learned_radius.mean()),
        'learned_radius_std': float(learned_radius.std()),
        'learned_radius_range': (float(learned_radius.min()), float(learned_radius.max())),
        'fixed_depth_correlation': float(np.corrcoef(
            (1 - d_norm).flatten(), fixed_radius.flatten())[0, 1]),
        'learned_depth_correlation': float(np.corrcoef(
            (1 - d_norm).flatten(), learned_radius.flatten())[0, 1]),
    }


# ---------------------------------------------------------------------------
# 4. PIL 渲染入口 (api.generate("learned", ...) 用)
# ---------------------------------------------------------------------------

def generate_learned(
    image,
    n_dots: int = 6000,
    r_min: float = 1.0,
    r_max: float | None = None,
    alpha: float = 1.5,
    sigma: float = 0.12,
    min_dist_px: float | None = None,
    model=None,
    ckpt_path: str | None = None,
    device: str = "cpu",
    bg=(1.0, 1.0, 1.0),
    fg=(0.08, 0.08, 0.08),
    seed: int = 0,
):
    """可学习深度→半径波点渲染 (PIL 接口, 与其他流派统一).

    深度场用亮度近似 (无 YOLO 依赖): 暗视为近景大点, 亮视为远景小点.
    torch 可用时用 DepthRadiusNet 推理半径场 (可加载 ckpt_path),
    否则回退固定幂律 ``r = r_min + (r_max-r_min)·(1-d)^α`` — 两者点阵相同,
    仅半径来源不同, 保证无 torch 环境下本模式仍可用.

    r_max / min_dist_px 缺省按图宽自适应 (r_max ≈ 宽/85), 小图不会被大点糊满.
    """
    from .ops.color import draw_disks, luminance, sample_color, to_float01
    from .ops.grid import GridHash

    rng = np.random.default_rng(seed)
    arr = to_float01(image)
    h, w = arr.shape[:2]
    gray = luminance(arr)

    # 小图自适应: r_max ≈ 宽/85 (1024 宽 → ~12px), min_dist ≈ r_max/4
    if r_max is None:
        r_max = max(2.0, w / 85.0)
    if min_dist_px is None:
        min_dist_px = max(1.0, r_max / 4.0)

    # 亮度→伪深度: 暗处近 (d_norm 小) → 大点
    d_norm = np.clip(gray, 0.0, 1.0).astype(np.float32)

    # 半径场: 可学习或固定幂律
    if model is None and _HAS_TORCH and ckpt_path:
        import torch as _torch
        m = DepthRadiusNet(r_min=r_min, r_max=r_max)
        m.load_state_dict(_torch.load(ckpt_path, map_location=device))
        m.to(device).eval()
        model = m
    if model is not None:
        if not _HAS_TORCH:
            raise ImportError("learned 模式使用已训练模型需要 torch")
        radius_map = learned_depth_to_radius(
            model, d_norm, gray, sigma=sigma, device=device, rng=rng)
    else:
        radius_map = r_min + (r_max - r_min) * np.power(1.0 - d_norm, alpha)
        if sigma > 0:
            radius_map = radius_map * (1.0 + rng.normal(0, sigma, radius_map.shape))
        radius_map = np.clip(radius_map, 0.3, r_max * 1.1).astype(np.float32)

    # 点采样: 密度 ∝ 半径²(近景点大且密), GridHash 最小间距约束
    density = np.power((radius_map - 0.3) / max(r_max, 1e-6), 2.0)
    density += 0.02
    flat = density.ravel().astype(np.float64)
    flat /= flat.sum()

    pts: list[list[float]] = []
    grid = GridHash(min_dist_px)
    tries_per_batch = 20000
    # 安全上限: 小图时拒绝采样可能凑不齐 n_dots, 防止死循环
    max_batches = max(50, (n_dots * 20) // tries_per_batch + 10)
    batches = 0
    while len(pts) < n_dots and batches < max_batches:
        batches += 1
        idx = rng.choice(flat.size, size=tries_per_batch, p=flat, replace=True)
        ys, xs = np.divmod(idx, w)
        cand = np.stack(
            [xs + rng.uniform(0, 1, len(xs)), ys + rng.uniform(0, 1, len(ys))],
            axis=-1,
        )
        for x, y in cand:
            r_here = float(radius_map[int(y), int(x)])
            local_min = min_dist_px + r_here * 0.6
            if grid.far_enough(x, y, local_min):
                grid.add(x, y)
                pts.append([x, y])
                if len(pts) >= n_dots:
                    break

    P = np.array(pts[:n_dots], np.float32)
    radii = sample_color(radius_map[..., None], P)[:, 0]
    colors = np.tile(np.array(fg, np.float32), (len(P), 1))

    from PIL import Image as _Image
    canvas = _Image.new("RGB", (w, h), tuple(int(c * 255) for c in bg))
    return draw_disks(canvas, P, radii, colors)
