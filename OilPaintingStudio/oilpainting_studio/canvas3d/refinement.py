"""Source-anchored detail transfer and stroke-coherent appearance refinement."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fields import ArtField
from .rasterize import GBuffer, SourceRegion


def sample_image(image: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """Bilinearly sample an H,W[,C] image at normalized (x,y) coordinates."""
    if image.ndim not in (2, 3) or uv.shape != (*image.shape[:2], 2):
        raise ValueError("image and UV shapes are incompatible")
    valid = np.isfinite(uv).all(axis=-1) & (uv[..., 0] >= 0) & (uv[..., 0] <= 1) & (uv[..., 1] >= 0) & (uv[..., 1] <= 1)
    height, width = image.shape[:2]
    coords = uv * np.array([width, height]) - 0.5
    coords = np.where(valid[..., None], coords, 0)
    x = np.clip(coords[..., 0], 0, width - 1)
    y = np.clip(coords[..., 1], 0, height - 1)
    x0, y0 = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    x1, y1 = np.minimum(x0 + 1, width - 1), np.minimum(y0 + 1, height - 1)
    wx = (x - x0) if image.ndim == 2 else (x - x0)[..., None]
    wy = (y - y0) if image.ndim == 2 else (y - y0)[..., None]
    result = ((1 - wx) * (1 - wy) * image[y0, x0] + wx * (1 - wy) * image[y0, x1] +
              (1 - wx) * wy * image[y1, x0] + wx * wy * image[y1, x1])
    return np.where(valid if image.ndim == 2 else valid[..., None], result, 0)


@dataclass(frozen=True)
class RefinementResult:
    image: np.ndarray
    applied_weight: np.ndarray
    observed_pixels: int
    disoccluded_pixels: int
    unobserved_pixels: int


def refine_surface_details(
    base: np.ndarray,
    field: ArtField,
    gbuffer: GBuffer,
    *,
    strength: float = 1.0,
    disocclusion_strength: float = 0.0,
    confidence_threshold: float = 0.999,
) -> RefinementResult:
    """Transfer fixed source details, without inventing UV evidence off-surface."""
    if np.asarray(base).shape != field.image.shape or base.shape[:2] != gbuffer.shape:
        raise ValueError("base, artistic field and G-buffer shapes differ")
    if not 0 <= strength <= 1 or not 0 <= disocclusion_strength <= 1:
        raise ValueError("detail strengths must be in [0, 1]")
    weight = np.zeros(gbuffer.shape, dtype=np.float32)
    reliable = gbuffer.source_confidence >= confidence_threshold
    observed = reliable & (gbuffer.region == SourceRegion.SOURCE_VISIBLE)
    disoccluded = reliable & (gbuffer.region == SourceRegion.DISOCCLUDED)
    weight[observed] = strength
    weight[disoccluded] = disocclusion_strength
    sampled_detail = sample_image(field.detail, gbuffer.source_uv)
    image = np.clip(np.asarray(base, dtype=np.float32) + weight[..., None] * sampled_detail, 0, 1)
    return RefinementResult(
        image=image,
        applied_weight=weight,
        observed_pixels=int(observed.sum()),
        disoccluded_pixels=int(disoccluded.sum()),
        unobserved_pixels=int((gbuffer.region == SourceRegion.UNOBSERVED).sum()),
    )


def _spatial_neighbors(points: np.ndarray, k: int) -> np.ndarray:
    """Deterministic geometric kNN; never substitute arbitrary random pairs."""
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 1:
        raise ValueError("points must have shape (N, 3)")
    k = min(max(1, int(k)), max(1, len(points) - 1))
    if len(points) == 1:
        return np.zeros((1, 0), dtype=np.int32)
    try:
        from scipy.spatial import cKDTree
        _, indices = cKDTree(points).query(points, k=k + 1)
        return np.asarray(indices[:, 1:], dtype=np.int32)
    except ImportError:
        distances = np.linalg.norm(points[:, None, :] - points[None, :, :], axis=-1)
        order = np.argsort(distances, axis=1, kind="stable")
        return order[:, 1 : k + 1]


def stroke_coherence_loss(
    colors: np.ndarray,
    points: np.ndarray,
    labels: np.ndarray,
    *,
    intra_weight: float = 0.05,
    inter_weight: float = 0.02,
    margin: float = 0.05,
    k: int = 8,
) -> tuple[float, np.ndarray]:
    """Return spatially local coherent-color loss and its exact gradient.

    Colors are optimized only at fixed sample positions.  Thus this loss cannot
    move meshes, violate occlusion, or introduce arbitrary geometric drift.
    """
    colors = np.asarray(colors, dtype=np.float64)
    labels = np.asarray(labels)
    if colors.ndim != 2 or labels.shape != (len(colors),) or len(points) != len(colors):
        raise ValueError("colors (N,C), points (N,3), labels (N,) required")
    gradient = np.zeros_like(colors)
    if len(colors) < 2:
        return 0.0, gradient
    neighbors = _spatial_neighbors(np.asarray(points), k)
    same_pairs: list[tuple[int, int, float]] = []
    inter_pairs: list[tuple[int, int, float]] = []
    for i, js in enumerate(neighbors):
        for j in np.asarray(js, dtype=np.int32):
            if labels[i] <= 0 or labels[j] <= 0:
                continue
            squared_distance = float(np.mean((colors[i] - colors[j]) ** 2))
            if labels[i] == labels[j]:
                same_pairs.append((i, j, squared_distance))
            else:
                hinge = margin - squared_distance
                if hinge > 0:
                    inter_pairs.append((i, j, hinge))
    same_term = intra_weight * sum(pair[2] for pair in same_pairs) / max(len(same_pairs), 1)
    inter_term = inter_weight * sum(pair[2] for pair in inter_pairs) / max(len(inter_pairs), 1)
    scale = colors.shape[1]
    for i, j, _ in same_pairs:
        delta = (colors[i] - colors[j]) / scale
        gradient[i] += (2 * intra_weight / max(len(same_pairs), 1)) * delta
        gradient[j] -= (2 * intra_weight / max(len(same_pairs), 1)) * delta
    for i, j, _ in inter_pairs:
        delta = (colors[i] - colors[j]) / scale
        gradient[i] -= (2 * inter_weight / max(len(inter_pairs), 1)) * delta
        gradient[j] += (2 * inter_weight / max(len(inter_pairs), 1)) * delta
    return float(same_term + inter_term), gradient


def optimize_stroke_colors(
    initial_colors: np.ndarray,
    positions: np.ndarray,
    labels: np.ndarray,
    *,
    steps: int = 100,
    learning_rate: float = 0.02,
    intra_weight: float = 0.05,
    inter_weight: float = 0.02,
) -> tuple[np.ndarray, list[float]]:
    """Small deterministic optimizer used by controlled tests and experiments."""
    colors = np.asarray(initial_colors, dtype=np.float64).copy()
    if not 0 < learning_rate <= 1 or steps < 0:
        raise ValueError("steps must be nonnegative and learning_rate in (0,1]")
    history = []
    for _ in range(steps):
        loss, gradient = stroke_coherence_loss(
            colors, positions, labels,
            intra_weight=intra_weight, inter_weight=inter_weight,
        )
        history.append(loss)
        colors = np.clip(colors - learning_rate * gradient, -2, 2)
    final_loss, _ = stroke_coherence_loss(
        colors, positions, labels, intra_weight=intra_weight, inter_weight=inter_weight,
    )
    history.append(final_loss)
    return colors, history


def painting_view_l1(image: np.ndarray, field: ArtField, source: GBuffer) -> float:
    """Reference-view reconstruction error on surfaces observed in the painting."""
    mask = (source.region == SourceRegion.SOURCE_VISIBLE) & (source.source_confidence >= 0.999)
    if not mask.any():
        return float("nan")
    return float(np.abs(image[mask] - field.image[mask]).mean())


def anchored_detail_error(image: np.ndarray, field: ArtField, target: GBuffer) -> float:
    """How well target-frame high-frequency detail agrees with its source UV."""
    mask = (target.region == SourceRegion.SOURCE_VISIBLE) & (target.source_confidence >= 0.999)
    if not mask.any():
        return float("nan")
    blurred = image - cv2_gaussian(image)
    expected = sample_image(field.detail, target.source_uv)
    return float(np.abs(blurred[mask] - expected[mask]).mean())


def cv2_gaussian(image: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    import cv2
    return cv2.GaussianBlur(np.asarray(image, dtype=np.float32), (0, 0), sigma, borderType=cv2.BORDER_REFLECT101)
