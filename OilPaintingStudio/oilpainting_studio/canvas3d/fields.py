"""Deterministic artistic fields extracted from a source painting.

The implementation uses image-processing superpixels, not ground-truth stroke
annotations.  ``relief_proxy`` encodes apparent relief, never physical paint
thickness.  This distinction is retained in manifests and experiment labels.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ArtField:
    image: np.ndarray
    low_frequency: np.ndarray
    detail: np.ndarray
    orientation: np.ndarray
    anisotropy: np.ndarray
    stroke_scale: np.ndarray
    edges: np.ndarray
    relief_proxy: np.ndarray
    stroke_id: np.ndarray
    confidence: np.ndarray


def _resize_map(values: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    if values.shape == shape:
        return values
    return cv2.resize(values, (shape[1], shape[0]), interpolation=cv2.INTER_NEAREST)


def _orientation_from_tensor(jxx: np.ndarray, jyy: np.ndarray, jxy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    # Direction is axial: theta and theta + pi denote the same brush mark.
    theta = (0.5 * np.arctan2(2 * jxy, jxx - jyy) + np.pi / 2) % np.pi
    denom = np.sqrt((jxx - jyy) ** 2 + 4 * jxy**2)
    anisotropy = denom / (jxx + jyy + 1e-8)
    return theta.astype(np.float32), anisotropy.astype(np.float32)


def _stroke_superpixels(rgb: np.ndarray, orientation: np.ndarray, confidence: np.ndarray, semantic_mask: np.ndarray | None, cell_size: int) -> np.ndarray:
    """Join color/orientation-compatible cells without crossing semantic IDs."""
    height, width = orientation.shape
    cell_size = max(2, int(cell_size))
    rows = (height + cell_size - 1) // cell_size
    cols = (width + cell_size - 1) // cell_size
    cell_info: dict[tuple[int, int], tuple[np.ndarray, np.ndarray, float, float, np.ndarray]] = {}
    for row in range(rows):
        for col in range(cols):
            ys = slice(row * cell_size, min(height, (row + 1) * cell_size))
            xs = slice(col * cell_size, min(width, (col + 1) * cell_size))
            theta = orientation[ys, xs]
            direction = 0.5 * np.arctan2(np.sin(2 * theta).mean(), np.cos(2 * theta).mean()) % np.pi
            semantic = -1 if semantic_mask is None else int(np.median(semantic_mask[ys, xs]))
            cell_info[(row, col)] = (
                rgb[ys, xs].mean(axis=(0, 1)),
                np.array([np.cos(2 * direction), np.sin(2 * direction)]),
                direction,
                float(confidence[ys, xs].mean()),
                np.array([semantic]),
            )
    parent = {(r, c): (r, c) for r in range(rows) for c in range(cols)}

    def find(node: tuple[int, int]) -> tuple[int, int]:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for (row, col), info in cell_info.items():
        current = (row, col)
        for neighbor in ((row, col - 1), (row - 1, col)):
            if neighbor not in cell_info:
                continue
            other = cell_info[neighbor]
            if np.linalg.norm(info[0] - other[0]) > 0.16:
                continue
            if info[4] != other[4]:
                continue
            # Similar circular orientation is required only in textured zones.
            both_directional = min(info[3], other[3]) >= 0.04
            if both_directional and np.dot(info[1], other[1]) < np.cos(np.pi / 8):
                continue
            left, right = find(current), find(neighbor)
            if left != right:
                parent[right] = left

    groups: dict[tuple[int, int], int] = {}
    labels = np.zeros((height, width), dtype=np.int32)
    for (row, col), _ in cell_info.items():
        root = find((row, col))
        if root not in groups:
            groups[root] = len(groups) + 1
        labels[row * cell_size : min(height, (row + 1) * cell_size), col * cell_size : min(width, (col + 1) * cell_size)] = groups[root]
    return labels


def extract_art_field(
    image: np.ndarray,
    *,
    semantic_mask: np.ndarray | None = None,
    blur_sigma: float = 1.0,
    stroke_cell_size: int | None = None,
) -> ArtField:
    """Extract stable artistic fields from an RGB uint8 or [0,1] float image."""
    rgb = np.asarray(image)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("painting must have shape (H, W, 3)")
    if rgb.dtype == np.uint8:
        rgb = rgb.astype(np.float32) / 255.0
    else:
        rgb = rgb.astype(np.float32)
    if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 1:
        raise ValueError("image must be uint8 or finite float values in [0, 1]")
    height, width = rgb.shape[:2]
    if semantic_mask is not None:
        semantic_mask = np.asarray(semantic_mask)
        if semantic_mask.shape != (height, width):
            raise ValueError("semantic mask and painting shapes differ")
    low = cv2.GaussianBlur(rgb, (0, 0), blur_sigma, borderType=cv2.BORDER_REFLECT101)
    gray = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3) / 8.0
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), blur_sigma)
    jyy = cv2.GaussianBlur(gy * gy, (0, 0), blur_sigma)
    jxy = cv2.GaussianBlur(gx * gy, (0, 0), blur_sigma)
    orientation, anisotropy = _orientation_from_tensor(jxx, jyy, jxy)
    energy = np.sqrt(gx**2 + gy**2)
    reference = max(float(np.percentile(energy, 95)), 1e-5)
    confidence = np.sqrt(anisotropy * np.clip(energy / reference, 0, 1)).astype(np.float32)
    edges = (energy >= max(reference, 1e-4)).astype(np.float32)
    if semantic_mask is not None:
        object_edges = _resize_map(semantic_mask.astype(np.float32), gray.shape)
        edges = np.maximum(edges, (cv2.Sobel(object_edges, cv2.CV_32F, 1, 0, ksize=3) != 0).astype(np.float32))
    low_gray = cv2.GaussianBlur(gray, (0, 0), blur_sigma, borderType=cv2.BORDER_REFLECT101)
    relief = gray - low_gray
    lo, hi = np.percentile(relief, [2, 98])
    relief = np.clip((relief - lo) / max(hi - lo, 1e-5), 0, 1).astype(np.float32)
    cell = stroke_cell_size or max(3, min(height, width) // 12)
    stroke_id = _stroke_superpixels(rgb, orientation, confidence, semantic_mask, cell)
    return ArtField(
        image=rgb,
        low_frequency=low.astype(np.float32),
        detail=(rgb - low).astype(np.float32),
        orientation=orientation,
        anisotropy=anisotropy,
        stroke_scale=1.0 / (energy + 1.0 / max(blur_sigma, 1e-4)),
        edges=edges,
        relief_proxy=relief,
        stroke_id=stroke_id,
        confidence=confidence,
    )
