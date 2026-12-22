"""structure.py — 结构驱动的波点放置 (2026-12 新增: 三维表面算法).

把深度图视为三维表面 (高度场 h = 1 - d̂, 近=高, 与 geometry.py 约定
一致), 在表面上提供两组算法:

1. **局部极大极小 → 点大小** (:func:`local_extrema_field`)
   检测 h 的局部极大 (表面鼓点, 近) 与局部极小 (凹陷, 远), 像素
   在"最近极大/最近极小"之间的距离插值决定特征值 — 鼓点上大点、
   凹陷上小点. 与 axis_envelope_field (列/行全局最值) 互补, 这里
   是**局部**极值.

2. **纹理梯度走向 → 点位置** (:func:`texture_flow_field` /
   :func:`trace_flow_lines` / :func:`chains_to_dots`)
   结构张量求纹理主走向 (沿纹理线的方向场) 与一致性 (各向异性
   度); 从高一致性种子点沿走向场追踪流线 (二阶 RK), 流线按弧长
   参数化重采样为波点 — 点列沿表面纹理走向排列.

3. **结构曲线检测 → 曲线布点** (2026-12 二期)
   (:func:`ridge_valley_lines` / :func:`depth_slope_break_lines` /
   :func:`chain_pixels`)
   - **脊线 ridge**: h 沿最负曲率特征向量方向取得局部最大的曲线
     — 物体表面的"棱/鼓包顶线" (南瓜的棱);
   - **谷线 valley**: 对称定义, h 局部最小 — 表面凹槽、两鼓包
     之间的接缝;
   - **坡折线 slope-break**: |∇h| 沿梯度方向的局部极大曲线 —
     深度不连续带 (遮挡轮廓), 即"深度版 Canny".
   掩码经 8-连通链化为折线, 沿弧长布点 (位置贴结构曲线,
   大小仍取自 映射函数×特征 半径场).

**三维重建后端说明**: 本模块全部算法作用于"表面几何场" (深度/
法线/曲率), 不关心场从哪来 — luminance 伪深度 / YOLO26 单目深度
/ TripoSplat 三维重建渲染出的深度图均可喂入. OilPaintingStudio
的 TripoSplat 阶段 (revive/stage2) 当前为深度反投影 mock, 其
真实 3DGS 输出渲染成深度图后即可无缝接入本管线.

纯 numpy + cv2, 无 DL 依赖, 全部可独立单测.
"""

from __future__ import annotations

import numpy as np
import cv2
from typing import Optional


# ---------------------------------------------------------------------------
# 1. 深度局部极大极小 → 点大小特征场
# ---------------------------------------------------------------------------

def local_extrema_field(d_norm: np.ndarray,
                        window: int = 9,
                        min_prominence: float = 0.005) -> np.ndarray:
    """深度局部极大极小 → 特征场 ∈ [0, 1].

    高度场 h = 1 - d̂ (近=高):
    - **局部极大** = window×window 邻域内最高, 且高出窗口内最低处
      min_prominence (地形学突出度, 排除平坦台面) — 表面鼓点 (近);
    - **局部极小** = 对称定义 — 表面凹陷 (远).

    每个像素的取值 = 到最近极大/最近极小的距离插值::

        field = d_max / (d_max + d_min + ε)
        d_max = dist(像素, 最近的局部极大),  d_min = dist(…, 局部极小)

    - field=0: 位于局部极大上 (近端鼓点 → 按"低值=大点"约定得大点)
    - field=1: 位于局部极小上 (远端凹陷 → 小点)
    - 介于二者之间平滑过渡 — 波点大小沿"鼓点→凹陷"自然衰减.

    window 控制极值的邻域尺度 (取奇数; 越大提取的鼓点越稀疏).
    min_prominence 为突出度阈值 (相对窗口内基线的高度; 0.005 ≈
    1 个 uint8 级, 兼容缓坡极值). 平坦图 (无有效极值) 返回 0.5
    中性场.
    """
    h = 1.0 - d_norm.astype(np.float32)
    h8 = np.clip(h * 255.0, 0, 255).astype(np.uint8)
    w = max(3, int(window) | 1)  # 奇数化, 最小 3
    k = np.ones((w, w), np.uint8)

    local_max = cv2.dilate(h8, k)
    local_min = cv2.erode(h8, k)

    # 极值掩码: 邻域最值 + 地形学突出度 (极值高出/低于窗口内基线),
    # 排除平坦台面 (h - erode = 0). 缓坡极值 (正弦表面) 仅高出基线
    # 1-3 级, 故默认阈值取 1 级.
    prom8 = max(1, int(round(min_prominence * 255)))
    hi = h8.astype(np.int16)
    maxima = (h8 >= local_max) & ((hi - local_min.astype(np.int16)) >= prom8)
    minima = (h8 <= local_min) & ((local_max.astype(np.int16) - hi) >= prom8)

    if not maxima.any() or not minima.any():
        # 平坦或单调场景: 无有效局部极值 → 中性场 (半径映射退化为中值)
        return np.full(d_norm.shape, 0.5, dtype=np.float32)

    # distanceTransform 计算到最近零像素的距离 → 掩码取反
    d_max = cv2.distanceTransform((~maxima).astype(np.uint8),
                                  cv2.DIST_L2, 5).astype(np.float32)
    d_min = cv2.distanceTransform((~minima).astype(np.uint8),
                                  cv2.DIST_L2, 5).astype(np.float32)
    field = d_max / (d_max + d_min + 1e-6)
    return np.clip(field, 0.0, 1.0).astype(np.float32)


# ---------------------------------------------------------------------------
# 2. 纹理梯度走向 → 流线点位置
# ---------------------------------------------------------------------------

def texture_flow_field(gray: np.ndarray,
                       sigma: float = 2.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """结构张量 → 纹理走向场.

    Parameters
    ----------
    gray : uint8 或 float 灰度图 (表面纹理, 通常为输入图像灰度)

    Returns
    -------
    (flow_x, flow_y, coherence):
        flow_x / flow_y : (H, W) 单位向量场 — **沿纹理线**的方向
            (结构张量小特征值 λ2 的特征向量; 大特征值方向横穿纹理
            边缘, 小特征值方向顺着纹理走向). 各向同性区域方向
            不确定, 由 coherence≈0 标记, 使用方应按一致性剪枝.
        coherence : (H, W) ∈ [0, 1] — 各向异性度
            (λ1-λ2)/(λ1+λ2): 1 = 强方向性纹理 (条纹/织物肌理),
            0 = 各向同性 (平坦/噪点).
    """
    g = gray.astype(np.float32)
    if g.max() > 1.5:  # uint8 量程
        g = g / 255.0
    ix = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    iy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    jxx = cv2.GaussianBlur(ix * ix, (0, 0), max(sigma, 0.3))
    jxy = cv2.GaussianBlur(ix * iy, (0, 0), max(sigma, 0.3))
    jyy = cv2.GaussianBlur(iy * iy, (0, 0), max(sigma, 0.3))

    tr = jxx + jyy + 1e-12
    det = jxx * jyy - jxy * jxy
    disc = np.sqrt(np.maximum((0.5 * (jxx - jyy)) ** 2 + jxy * jxy, 0.0))
    lam1 = 0.5 * tr + disc          # 大特征值 (跨纹理方向能量)
    lam2 = 0.5 * tr - disc          # 小特征值 (沿纹理方向能量)
    coherence = np.clip((lam1 - lam2) / tr, 0.0, 1.0).astype(np.float32)

    # λ2 的特征向量: (Jxy, λ2 - Jxx). 退化防护 — 纯横向/纵向梯度时
    # 该向量可为零 (如横条纹: Jxx=Jxy=0), 回退用 λ1 特征向量旋转
    # 90° (λ1 方向横穿纹理, 旋转后即沿纹理走向); 双退化 (平坦) 方向
    # 任意, coherence≈0 由使用方剪枝.
    v2x, v2y = jxy, lam2 - jxx
    mag2 = np.sqrt(v2x * v2x + v2y * v2y)
    v1x, v1y = jxy, lam1 - jxx
    mag1 = np.sqrt(v1x * v1x + v1y * v1y)
    degenerate = mag2 < 1e-9
    vx = np.where(degenerate, -v1y, v2x)
    vy = np.where(degenerate, v1x, v2y)
    mag = np.where(degenerate, mag1, mag2)
    # 双退化: 取 (1, 0) 任意方向 (coherence≈0 处会被剪枝)
    both_zero = mag < 1e-9
    vx = np.where(both_zero, 1.0, vx)
    vy = np.where(both_zero, 0.0, vy)
    mag = np.where(both_zero, 1.0, mag)
    return (vx / mag).astype(np.float32), (vy / mag).astype(np.float32), coherence


def _bilinear(field: np.ndarray, x: float, y: float) -> float:
    """双线性采样 (越界钳位)."""
    h, w = field.shape
    x = min(max(x, 0.0), w - 1.001)
    y = min(max(y, 0.0), h - 1.001)
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    v = (field[y0, x0] * (1 - fx) * (1 - fy) + field[y0, x0 + 1] * fx * (1 - fy)
         + field[y0 + 1, x0] * (1 - fx) * fy + field[y0 + 1, x0 + 1] * fx * fy)
    return float(v)


def trace_flow_lines(flow_x: np.ndarray,
                     flow_y: np.ndarray,
                     coherence: np.ndarray,
                     seeds: np.ndarray,
                     step: float = 2.0,
                     max_len: int = 200,
                     min_coherence: float = 0.3,
                     seed_separation: float = 0.0) -> list[np.ndarray]:
    """从种子点沿走向场追踪流线 (二阶 Runge-Kutta, 双向).

    每个种子前向 + 后向各追踪一条半线, 拼接为完整折线链. 终止条件:
    出界 / 一致性 < min_coherence / 长度达 max_len 步.

    seed_separation > 0 时启用 **均匀间距流线** (Jobard–Leedom):
    已接受流线的走廊 (宽 seed_separation) 内的新种子被跳过, 避免
    流线相互重叠导致布点爆量 — 流线总长 ≈ 图像面积 / 间距,
    布点总数 ≈ 总长 / spacing, 与种子数量无关.

    seeds : (N, 2) float — 种子坐标 (x, y), 建议已按 coherence 过滤.
    返回链列表, 每条链 (M, 2) 折线坐标 (按轨迹顺序).
    """
    h, w = flow_x.shape
    chains: list[np.ndarray] = []
    visited = np.zeros((h, w), np.uint8) if seed_separation > 0 else None
    for sx, sy in seeds:
        if visited is not None:
            xi, yi = int(sx), int(sy)
            if 0 <= xi < w and 0 <= yi < h and visited[yi, xi]:
                continue    # 种子落在已有流线走廊内 → 跳过
        half = []  # 后向 (reverse) + 前向
        for sign in (-1.0, 1.0):
            pts = []
            x, y = float(sx), float(sy)
            if _bilinear(coherence, x, y) < min_coherence:
                continue
            for _ in range(max_len):
                pts.append((x, y))
                # 二阶 RK: 中点方向
                ux = sign * _bilinear(flow_x, x, y)
                uy = sign * _bilinear(flow_y, x, y)
                mx, my = x + 0.5 * step * ux, y + 0.5 * step * uy
                if not (0 <= mx < w - 1 and 0 <= my < h - 1):
                    break
                ux = sign * _bilinear(flow_x, mx, my)
                uy = sign * _bilinear(flow_y, mx, my)
                nx, ny = x + step * ux, y + step * uy
                if not (0 <= nx < w - 1 and 0 <= ny < h - 1):
                    break
                if _bilinear(coherence, nx, ny) < min_coherence:
                    break
                x, y = nx, ny
            if sign < 0:
                half = pts  # 后向段暂存
            else:
                fwd = pts
                # 后向反转 + 前向拼接 (跳过重复的种子点)
                chain = (list(reversed(half)) + fwd) if half else fwd
                if len(chain) >= 2:
                    chain = np.array(chain, dtype=np.float64)
                    chains.append(chain)
                    if visited is not None:
                        # 标记走廊: 沿链画粗线, 后续种子落入即跳过
                        cv2.polylines(
                            visited,
                            [np.clip(np.round(chain), 0,
                                     [w - 1, h - 1]).astype(np.int32)],
                            False, 1,
                            thickness=max(1, int(round(seed_separation))))
    return chains


def chains_to_dots(chains: list[np.ndarray],
                   spacing: float = 8.0,
                   rng: Optional[np.random.Generator] = None,
                   jitter: float = 0.5) -> np.ndarray:
    """链列表 → 等弧长重采样的波点坐标 (N, 2).

    沿每条折线按弧长 spacing 均匀取点 (线性插值), 加小幅位置抖动
    (有机感). 短于 spacing 的链丢弃.
    """
    if rng is None:
        rng = np.random.default_rng()
    pts: list[list[float]] = []
    for chain in chains:
        seg = np.diff(chain, axis=0)
        seg_len = np.hypot(seg[:, 0], seg[:, 1])
        s = np.concatenate([[0.0], np.cumsum(seg_len)])
        total = s[-1]
        if total < spacing:
            continue
        n = int(total // spacing) + 1
        targets = np.linspace(0.0, total, n)
        # 每个弧长目标 → 所在线段内插
        idx = np.searchsorted(s, targets, side="right") - 1
        idx = np.clip(idx, 0, len(seg) - 1)
        t = (targets - s[idx]) / np.maximum(seg_len[idx], 1e-9)
        px = chain[idx, 0] + t * seg[idx, 0]
        py = chain[idx, 1] + t * seg[idx, 1]
        if jitter > 0:
            px = px + rng.normal(0, jitter, px.shape)
            py = py + rng.normal(0, jitter, py.shape)
        pts.extend(np.column_stack([px, py]).tolist())
    if not pts:
        return np.empty((0, 2), dtype=np.float64)
    return np.array(pts, dtype=np.float64)


# ---------------------------------------------------------------------------
# 3. 结构曲线检测: 脊线 / 谷线 / 坡折线 (2026-12 二期)
# ---------------------------------------------------------------------------

def _bilinear_vec(field: np.ndarray,
                  ox: np.ndarray,
                  oy: np.ndarray) -> np.ndarray:
    """向量化双线性采样: 每像素偏移 (ox, oy), 越界钳位."""
    h, w = field.shape
    xs = np.clip(np.arange(w, dtype=np.float64)[None, :] + ox, 0.0, w - 1.001)
    ys = np.clip(np.arange(h, dtype=np.float64)[:, None] + oy, 0.0, h - 1.001)
    x0 = xs.astype(np.int32)
    y0 = ys.astype(np.int32)
    fx = xs - x0
    fy = ys - y0
    return (field[y0, x0] * (1 - fx) * (1 - fy)
            + field[y0, x0 + 1] * fx * (1 - fy)
            + field[y0 + 1, x0] * (1 - fx) * fy
            + field[y0 + 1, x0 + 1] * fx * fy)


def _hessian_h(d_norm: np.ndarray, smooth_sigma: float) -> tuple:
    """平滑高度场 h=1-d̂ 的 (hs, hxx, hyy, hxy). 复用 geometry 导数核."""
    from .geometry import _gaussian_smooth, _central_diff_1d, _second_diff
    hs = _gaussian_smooth(1.0 - d_norm.astype(np.float64), smooth_sigma)
    hxx = _second_diff(hs, axis=1)
    hyy = _second_diff(hs, axis=0)
    hxy = _central_diff_1d(_central_diff_1d(hs, axis=1), axis=0)
    return hs, hxx, hyy, hxy


def _eigvec_strongest(a: np.ndarray, b: np.ndarray, c: np.ndarray,
                      lam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """2×2 对称阵 [[a,b],[b,c]] 中特征值 lam 的特征向量 (取模大者).

    两个候选公式 (b, λ−a) 与 (λ−c, b) 均为特征向量, 但各自在
    λ=a 或 λ=c 时退化为零向量 (如纯 x 方向变化的场: b=0, λ=a) —
    取模较大者保证非退化; 双退化 (各向同性 λa=λc, b=0) 返回 (0,0),
    由调用方按退化处理.
    """
    v1x, v1y = b, lam - a
    v2x, v2y = lam - c, b
    m1 = v1x * v1x + v1y * v1y
    m2 = v2x * v2x + v2y * v2y
    use2 = m2 > m1
    vx = np.where(use2, v2x, v1x)
    vy = np.where(use2, v2y, v1y)
    return vx, vy


def ridge_valley_lines(d_norm: np.ndarray,
                       smooth_sigma: float = 1.5,
                       tau: float = 0.2) -> tuple[np.ndarray, np.ndarray]:
    """高度场 h=1-d̂ 的脊线与谷线 (Hessian 特征值分析 + 沿特征向量 NMS).

    - **脊线**: h 沿最负曲率方向 (λ_min 的特征向量) 取得**局部最大**
      的曲线 — 表面棱/鼓包顶线 (南瓜的棱). 判据::

        λ_min < -τ·max|λ_min|  且  h(x) ≥ h(x±v_min)

    - **谷线**: 对称定义 — λ_max > +τ·max λ_max 且 h 沿 v_max 方向
      **局部最小** — 表面凹槽/接缝.

    τ 为相对阈值 (0-1, 相对全图最强曲率, 与 geometry.mean_curvature
    的归一约定一致); 平坦图 (最强曲率 < 1e-6) 返回空掩码.
    λ 各向同性退化处 (v_min 为零向量) NMS 采样退化为自身, 由阈值
    项把关.

    Returns
    -------
    (ridge_mask, valley_mask) : uint8 0/1, 与 d_norm 同形 (~1px 宽曲线,
    供 :func:`chain_pixels` 链化).
    """
    hs, hxx, hyy, hxy = _hessian_h(d_norm, smooth_sigma)

    disc = np.sqrt(((hxx - hyy) * 0.5) ** 2 + hxy * hxy)
    mid = (hxx + hyy) * 0.5
    l_min = mid - disc          # 最负曲率 (脊线方向的横截曲率)
    l_max = mid + disc          # 最正曲率

    empty = np.zeros(d_norm.shape, np.uint8)
    # --- 脊线 ---
    peak_neg = np.abs(l_min).max()
    ridge = empty
    if peak_neg >= 1e-6:
        vx, vy = _eigvec_strongest(hxx, hxy, hyy, l_min)
        mag = np.sqrt(vx * vx + vy * vy)
        degenerate = mag < 1e-9              # 各向同性: 方向未定
        vx = np.where(degenerate, 0.0, vx)
        vy = np.where(degenerate, 0.0, vy)
        mag = np.where(degenerate, 1.0, mag)
        h_plus = _bilinear_vec(hs, vx / mag, vy / mag)
        h_minus = _bilinear_vec(hs, -vx / mag, -vy / mag)
        ridge = ((l_min < -tau * peak_neg)
                 & (hs >= h_plus) & (hs >= h_minus)).astype(np.uint8)

    # --- 谷线 ---
    peak_pos = l_max.max()
    valley = empty
    if peak_pos >= 1e-6:
        vx, vy = _eigvec_strongest(hxx, hxy, hyy, l_max)
        mag = np.sqrt(vx * vx + vy * vy)
        degenerate = mag < 1e-9
        vx = np.where(degenerate, 0.0, vx)
        vy = np.where(degenerate, 0.0, vy)
        mag = np.where(degenerate, 1.0, mag)
        h_plus = _bilinear_vec(hs, vx / mag, vy / mag)
        h_minus = _bilinear_vec(hs, -vx / mag, -vy / mag)
        valley = ((l_max > tau * peak_pos)
                  & (hs <= h_plus) & (hs <= h_minus)).astype(np.uint8)

    return ridge, valley


def depth_slope_break_lines(d_norm: np.ndarray,
                            smooth_sigma: float = 1.5,
                            tau: float = 0.2) -> np.ndarray:
    """坡折线: |∇d̂| 沿梯度方向的局部极大曲线 ("深度版 Canny").

    平滑 d̂ → Sobel 梯度 → 模 |∇d̂| 沿梯度方向 (跨线方向) NMS →
    相对阈值 τ·max|∇d̂|. 深度陡变带 (遮挡轮廓 / 表面朝向突变) 处
    |∇d̂| 出现沿梯度方向的局部极大 → 检出为单像素曲线.

    τ 为相对阈值 (0-1); 平坦图 (max|∇| < 1e-9) 返回空掩码.

    Returns
    -------
    mask : uint8 0/1 (~1px 宽曲线).
    """
    hs, _, _, _ = _hessian_h(d_norm, smooth_sigma)
    gx = cv2.Sobel(hs, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(hs, cv2.CV_64F, 0, 1, ksize=3)
    mag = np.hypot(gx, gy)
    peak = mag.max()
    if peak < 1e-9:
        return np.zeros(d_norm.shape, np.uint8)
    norm = mag + 1e-12
    m_plus = _bilinear_vec(mag, gx / norm, gy / norm)
    m_minus = _bilinear_vec(mag, -gx / norm, -gy / norm)
    return ((mag >= tau * peak)
            & (mag >= m_plus) & (mag >= m_minus)).astype(np.uint8)


def chain_pixels(mask: np.ndarray, min_len: int = 4) -> list[np.ndarray]:
    """~1px 宽曲线掩码 → 有序折线链列表 (8-连通游走).

    - **端点游走**: 从 1-邻居端点出发, 沿 8-连通未访问像素走,
      **方向延续优先** — 在交叉点/拐角处选与来向同向的邻居穿过去
      (L 拐角在 8-连通下对角邻接会伪造成交叉点, 断链反而破坏拐角;
      交叉点像素由首条到达的链消费, 其余链止于其邻);
    - **环游走**: 端点走完后, 剩余未访问像素 (闭合环 / 2px 宽
      线 / 粗线团块) 任取一点单向游走到无路可走 — 蛇形覆盖粗线,
      布点仍落在掩码上 (对称 NMS 会产生 2px 宽线, 端点游走对
      其无能为力, 由环游走兜底).

    短于 min_len 的链丢弃 (噪点滤除). 返回链列表, 每条 (M, 2)
    折线坐标 **(x, y)** (与 chains_to_dots 约定一致).
    """
    m = mask.astype(bool)
    if not m.any():
        return []
    H, W = m.shape
    padded = np.pad(m, 1)
    n8 = np.zeros((H, W), np.int32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            n8 += padded[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
    visited = np.zeros((H, W), bool)
    NEIGH = ((-1, -1), (-1, 0), (-1, 1), (0, -1),
             (0, 1), (1, -1), (1, 0), (1, 1))

    def nb(y, x):
        out = []
        for dy, dx in NEIGH:
            yy, xx = y + dy, x + dx
            if 0 <= yy < H and 0 <= xx < W and m[yy, xx] \
                    and not visited[yy, xx]:
                out.append((yy, xx))
        return out

    chains: list[list[tuple]] = []

    # 端点游走 (确定性: 端点按 (y, x) 排序)
    endpoints = sorted((int(y), int(x)) for y, x in
                       zip(*np.where(m & (n8 == 1))))
    for sy, sx in endpoints:
        if visited[sy, sx]:
            continue
        chain = [(sy, sx)]
        visited[sy, sx] = True
        cur = (sy, sx)
        while True:
            nbrs = nb(*cur)
            if not nbrs:
                break
            if len(chain) >= 2:   # 方向延续优先: 穿拐角/交叉点走直线
                dy = chain[-1][0] - chain[-2][0]
                dx = chain[-1][1] - chain[-2][1]
                nbrs.sort(key=lambda p: 0
                          if (p[0] - cur[0] == dy and p[1] - cur[1] == dx)
                          else 1)
            nxt = nbrs[0]
            chain.append(nxt)
            visited[nxt] = True
            cur = nxt
        chains.append(chain)

    # 环游走: 任意剩余未访问像素 (闭合环 / 2px 宽线 / 粗线团块)
    loop_starts = sorted((int(y), int(x)) for y, x in
                         zip(*np.where(m & ~visited)))
    for sy, sx in loop_starts:
        if visited[sy, sx]:
            continue
        chain = [(sy, sx)]
        visited[sy, sx] = True
        cur, prev = (sy, sx), None
        while True:
            nbrs = nb(*cur)
            if prev is not None:
                nbrs = [p for p in nbrs if p != prev]
            if not nbrs:
                break
            nxt = nbrs[0]
            chain.append(nxt)
            visited[nxt] = True
            prev, cur = cur, nxt
        chains.append(chain)

    # (y, x) → (x, y), 过滤短链
    out = []
    for c in chains:
        if len(c) >= max(2, min_len):
            out.append(np.array(c, np.float64)[:, ::-1])
    return out
