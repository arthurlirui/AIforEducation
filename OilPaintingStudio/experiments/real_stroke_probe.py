"""Evaluates the color-only stroke optimizer on sampled observed real surfaces."""
from __future__ import annotations

import numpy as np

from oilpainting_studio.canvas3d.pipeline import Canvas3DPrototype
from oilpainting_studio.canvas3d.refinement import optimize_stroke_colors, stroke_coherence_loss


def sample_real_strokes(pipeline: Canvas3DPrototype, *, max_points: int = 64, iterations: int = 60) -> dict:
    """Bind actual source-visible color and mark IDs to immutable 3D positions."""
    positions = []
    labels = []
    colors = []
    for obj in pipeline.scene.objects:
        confidence = np.asarray(obj.source_confidence)
        for vertex, uv in zip(obj.vertices[confidence >= 0.999], obj.source_uv[confidence >= 0.999]):
            x = int(np.rint(uv[0] * pipeline.field.image.shape[1] - 0.5))
            y = int(np.rint(uv[1] * pipeline.field.image.shape[0] - 0.5))
            x = int(np.clip(x, 0, pipeline.field.image.shape[1] - 1))
            y = int(np.clip(y, 0, pipeline.field.image.shape[0] - 1))
            label = int(pipeline.field.stroke_id[y, x])
            if label > 0:
                positions.append(vertex)
                labels.append(label)
                colors.append(pipeline.field.image[y, x])
    if not positions:
        raise ValueError("no source-visible real strokes to evaluate")
    a = np.linspace(0, len(positions) - 1, min(len(positions), max_points), dtype=int)
    positions = np.asarray(positions, dtype=np.float64)[a]
    labels = np.asarray(labels, dtype=np.int32)[a]
    colors = np.asarray(colors, dtype=np.float64)[a]
    original_positions = positions.copy()
    initial, _ = stroke_coherence_loss(colors, positions, labels, k=8)
    optimized, history = optimize_stroke_colors(
        initial_colors=colors, positions=positions, labels=labels,
        steps=iterations, learning_rate=0.02,
    )
    final, _ = stroke_coherence_loss(optimized, positions, labels, k=8)
    assert np.array_equal(original_positions, positions)
    return {
        "sample_count": len(positions),
        "sample_selection": "uniform index subsample of actual source-visible vertices with nonzero marked regions",
        "geometry_positions_preserved": True,
        "initial_loss": initial,
        "final_loss": final,
        "iterations": iterations,
        "history": history,
        "loss_decreased": bool(final < initial),
    }
