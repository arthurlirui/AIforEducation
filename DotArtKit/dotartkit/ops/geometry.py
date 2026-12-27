"""geometry.py — 深度图的几何场计算 (曲率 / 梯度张量, 纯 numpy).

为波点生成的几何感知目标函数提供输入. 从归一化深度图 d̂ 出发计算:

- 一阶: 梯度模 |∇d̂| (坡度)
- 二阶: Hessian 分量 (d_xx, d_xy, d_yy) → 平均曲率 H 与高斯曲率 K
- 方向包络: 沿 x/y 方向的深度最大值最小值轮廓 → 包络特征场
- 周期: 深度取余 (mod) 相位带特征场

**深度图的曲率语义**: d̂(x,y) 可视为一个高度场 h(x,y) = 1 - d̂(x,y)
(近=高). 其平均曲率近似为::

    H ≈ (d_xx + d_yy) / (2 (1 + |∇d|²)^{3/2})

凸面 (球顶, H < 0 对于 h 场) 在视觉上是"鼓起来"的区域 — Kusama
南瓜的主体正是这种形面, 应给予大而醒目的圆点; 鞍面 / 凹面 (H > 0)
表面转折复杂, 应给予小点并加密以顺应表面. 我们约定输出::

    κ_mean: 平均曲率的符号化版本, 已除以最大 |H| 归一到 [-1, 1],
            κ > 0 = 凸 (球顶), κ < 0 = 凹/鞍
    |∇d̂|:  梯度模, 归一到 [0, 1]
    K_gauss: 高斯曲率符号 (仅作诊断用)

所有函数纯 numpy, 无 DL 依赖.
"""

from __future__ import annotations

import numpy as np


def _central_diff_1d(f: np.ndarray, axis: int) -> np.ndarray:
    """中心差分 (边界用前向/后向差分), 精度 O(h²) 内部."""
    d = np.zeros_like(f, dtype=np.float64)
    if axis == 1:  # x 方向
        d[:, 1:-1] = (f[:, 2:] - f[:, :-2]) * 0.5
        d[:, 0] = f[:, 1] - f[:, 0]
        d[:, -1] = f[:, -1] - f[:, -2]
    else:          # y 方向
        d[1:-1, :] = (f[2:, :] - f[:-2, :]) * 0.5
        d[0, :] = f[1, :] - f[0, :]
        d[-1, :] = f[-1, :] - f[-2, :]
    return d


def _second_diff(f: np.ndarray, axis: int) -> np.ndarray:
    """二阶差分 d²f/dx² 或 d²f/dy² (边界复制)."""
    d = np.zeros_like(f, dtype=np.float64)
    if axis == 1:
        d[:, 1:-1] = f[:, 2:] - 2 * f[:, 1:-1] + f[:, :-2]
        d[:, 0] = d[:, 1]
        d[:, -1] = d[:, -2]
    else:
        d[1:-1, :] = f[2:, :] - 2 * f[1:-1, :] + f[:-2, :]
        d[0, :] = d[1, :]
        d[-1, :] = d[-2, :]
    return d


def depth_gradient(d_norm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """深度梯度 (gx, gy), 各归一到自身最大模."""
    gx = _central_diff_1d(d_norm.astype(np.float64), axis=1)
    gy = _central_diff_1d(d_norm.astype(np.float64), axis=0)
    return gx, gy


def gradient_magnitude(d_norm: np.ndarray) -> np.ndarray:
    """|∇d̂| 归一到 [0, 1]. 坡度转折带 (轮廓) 值高."""
    gx, gy = depth_gradient(d_norm)
    m = np.sqrt(gx ** 2 + gy ** 2)
    m_max = m.max()
    if m_max > 1e-9:
        m = m / m_max
    return m.astype(np.float32)


def _gaussian_smooth(h: np.ndarray, sigma: float) -> np.ndarray:
    """高斯平滑 (scipy 可用时); 无 scipy 时 3×3 均值滤波近似."""
    if sigma <= 0:
        return h
    try:
        from scipy.ndimage import gaussian_filter
        return gaussian_filter(h, sigma=sigma)
    except ImportError:
        k = np.ones((3, 3), np.float64) / 9.0
        pad = np.pad(h, 1, mode="edge")
        return sum(k[i, j] * pad[i:i + h.shape[0], j:j + h.shape[1]]
                   for i in range(3) for j in range(3))


def _smooth_and_derivs(d_norm: np.ndarray,
                       smooth_sigma: float) -> tuple:
    """高度场 h = 1 - d̂ 平滑 + 全部一/二阶导数 (曲率函数共用, 避免重复计算).

    返回 (hx, hy, hxx, hyy, hxy).
    """
    h = _gaussian_smooth(1.0 - d_norm.astype(np.float64), smooth_sigma)
    hx = _central_diff_1d(h, axis=1)
    hy = _central_diff_1d(h, axis=0)
    hxx = _second_diff(h, axis=1)
    hyy = _second_diff(h, axis=0)
    hxy = _central_diff_1d(hx, axis=0)
    return hx, hy, hxx, hyy, hxy


def mean_curvature(d_norm: np.ndarray,
                   smooth_sigma: float = 1.5) -> np.ndarray:
    """高度场 h = 1 - d̂ 的平均曲率 H 的符号化归一版本 κ_mean ∈ [-1, 1].

    κ > 0 → 凸面 (球顶, 如南瓜主体鼓起处)
    κ < 0 → 凹面/鞍面

    smooth_sigma > 0 时先做高斯平滑 (抑制深度估计噪声的二阶放大).
    平坦场景 (max|H| < 1e-6) 直接返回 0 场, 避免把噪声拉满到 ±1.
    """
    hx, hy, hxx, hyy, hxy = _smooth_and_derivs(d_norm, smooth_sigma)

    denom = (1.0 + hx ** 2 + hy ** 2) ** 1.5
    # 高度场平均曲率 (标准公式). 注意符号: 球顶 (h 极大) 的 H < 0,
    # 我们约定 κ > 0 = 凸, 故取负号翻转.
    H = -((1.0 + hy ** 2) * hxx - 2.0 * hx * hy * hxy
          + (1.0 + hx ** 2) * hyy) / (2.0 * denom + 1e-12)

    # 归一: 除以最大 |H| 后裁剪; 信噪比防护 — 近似平坦的深度图上
    # max|H| 是噪声, 归一会把噪声当曲率拉满, 直接返回 0 场.
    h_abs = np.abs(H)
    hi = h_abs.max()
    if hi > 1e-6:
        H = np.clip(H / hi, -1.0, 1.0)
    else:
        H = np.zeros_like(H)
    return H.astype(np.float32)


def gaussian_curvature_sign(d_norm: np.ndarray,
                            smooth_sigma: float = 1.5) -> np.ndarray:
    """高斯曲率 K 的符号归一版本 (诊断用). K>0 椭圆点, K<0 鞍点.

    平坦场景 (max|K| < 1e-6) 直接返回 0 场 (同 mean_curvature 的
    信噪比防护).
    """
    hx, hy, hxx, hyy, hxy = _smooth_and_derivs(d_norm, smooth_sigma)
    # 高斯曲率自然符号: 球顶 (椭圆点) K > 0, 鞍点 K < 0 — 不翻转
    K = (hxx * hyy - hxy ** 2) / (1.0 + hx ** 2 + hy ** 2 + 1e-12) ** 2
    k_abs = np.abs(K)
    hi = k_abs.max()
    if hi > 1e-6:
        K = np.clip(K / hi, -1.0, 1.0)
    else:
        K = np.zeros_like(K)
    return K.astype(np.float32)


def geometry_fields(d_norm: np.ndarray,
                    smooth_sigma: float = 1.5) -> dict:
    """一次计算全部几何场 (供网络输入 / 激活函数 / 诊断).

    Returns
    -------
    dict 键:
        grad_mag    : |∇d̂| ∈ [0,1]
        kappa       : 符号化平均曲率 ∈ [-1,1] (正=凸)
        kappa_pos   : max(κ, 0) — 凸面响应
        kappa_neg   : max(-κ, 0) — 凹/鞍响应
        gauss_sign  : 高斯曲率符号 (诊断)
    """
    kappa = mean_curvature(d_norm, smooth_sigma=smooth_sigma)
    return {
        "grad_mag": gradient_magnitude(d_norm),
        "kappa": kappa,
        "kappa_pos": np.maximum(kappa, 0.0),
        "kappa_neg": np.maximum(-kappa, 0.0),
        "gauss_sign": gaussian_curvature_sign(d_norm,
                                              smooth_sigma=smooth_sigma),
    }


# ---------------------------------------------------------------------------
# 方向最值包络与深度取余 (2026-12 新增: 波点流水线的方向/周期特征通道)
# ---------------------------------------------------------------------------

def axis_extrema_profiles(d_norm: np.ndarray) -> tuple:
    """深度沿 x / y 方向的最大值最小值轮廓 (方向投影).

    Returns
    -------
    (col_min, col_max, row_min, row_max):
        col_min / col_max : (W,) 每列 x 上沿 y 方向的深度最小/最大值
        row_min / row_max : (H,) 每行 y 上沿 x 方向的深度最小/最大值

    纯 numpy 归约, 无 DL 依赖.
    """
    d = d_norm.astype(np.float64)
    col_min = d.min(axis=0)
    col_max = d.max(axis=0)
    row_min = d.min(axis=1)
    row_max = d.max(axis=1)
    return col_min, col_max, row_min, row_max


def axis_envelope_field(d_norm: np.ndarray) -> np.ndarray:
    """x/y 方向深度最值包络特征场 ∈ [0, 1].

    先按列/行求深度的最大值最小值, 再衡量每个像素在其所在列/行
    深度区间内的相对位置::

        t_col(x,y) = (d̂(x,y) - col_min(x)) / (col_max(x) - col_min(x))
        t_row(x,y) = (d̂(x,y) - row_min(y)) / (row_max(y) - row_min(y))
        field      = min(t_col, t_row)

    0 = 像素位于其所在列**或**行的近端深度包络上 (该视线方向上的
    最近表面 → 遮挡轮廓/前表面带); 1 = 同时远离两端包络. 按
    "低值=大点"约定, 列/行方向的最近表面得到大点, 渲染出沿 x/y
    包络延伸的点带.
    """
    col_min, col_max, row_min, row_max = axis_extrema_profiles(d_norm)
    d = d_norm.astype(np.float64)
    t_col = (d - col_min[None, :]) / (col_max - col_min + 1e-9)[None, :]
    t_row = (d - row_min[:, None]) / (row_max - row_min + 1e-9)[:, None]
    return np.clip(np.minimum(t_col, t_row), 0.0, 1.0).astype(np.float32)


def depth_modulo_field(d_norm: np.ndarray,
                       period: float = 0.125,
                       phase: float = 0.0) -> np.ndarray:
    """深度取余特征场: (d̂ + phase) 对周期 period 取模, 归一到 [0, 1).

        field = mod(d̂ + phase, period) / period

    深度取余后, 同一相位带上的像素值相同 — 形成⼀组沿等深线分布的
    同余带. "低值=大点"约定下, 每个周期内余数≈0 处 (带起点) 得到
    大点, 余数增大点平滑缩小, 周期性重复 — 渲染出随深度起伏推进的
    同心波纹 (类 Kusama Infinity Nets 的等深线节奏).

    period 为取余周期 (归一化深度单位); phase 平移带相位 (诊断用).
    """
    if period <= 0:
        raise ValueError(f"period must be > 0, got {period!r}")
    m = np.mod(d_norm.astype(np.float64) + phase, period) / period
    return m.astype(np.float32)
