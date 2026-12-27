"""Prepare a transparent, word-free Artilus mark from the supplied painting."""
from pathlib import Path
import argparse
import math

import cv2
import numpy as np
from PIL import Image, ImageFilter


def prepare(source: Path, output_dir: Path) -> None:
    with Image.open(source) as image:
        original = np.asarray(image.convert("RGB"))
        filtered = np.asarray(image.convert("RGB").filter(ImageFilter.GaussianBlur(2.2)))

    source_rgb = original.astype(np.float32)
    filtered_rgb = filtered.astype(np.float32)
    height, width, _ = source_rgb.shape
    edge = 12
    edge_pixels = np.concatenate(
        (
            filtered_rgb[:edge].reshape(-1, 3),
            filtered_rgb[-edge:].reshape(-1, 3),
            filtered_rgb[:, :edge].reshape(-1, 3),
            filtered_rgb[:, -edge:].reshape(-1, 3),
        )
    )
    paper = np.median(edge_pixels, axis=0)
    difference = np.linalg.norm(filtered_rgb - paper, axis=2)

    # Only pale areas connected to the canvas edge become transparent. Cream
    # highlights enclosed by painted chambers must not disappear with the paper.
    candidate = (difference < 42).astype(np.uint8)
    if not candidate[0, 0]:
        raise ValueError("Source corners are not a pale canvas background")
    flood_mask = np.zeros((height + 2, width + 2), dtype=np.uint8)
    cv2.floodFill(candidate, flood_mask, (0, 0), 0)
    pale_background = flood_mask[1:-1, 1:-1].astype(bool)

    # JPEG grain outside the painted silhouette is not brand texture. Keep the
    # main connected painted region, then allow a narrow transition around it.
    painted = (difference > 36).astype(np.uint8)
    painted = cv2.morphologyEx(painted, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(painted, connectivity=8)
    if count <= 1:
        raise ValueError("No painted mark detected in source")
    main_label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[main_label, cv2.CC_STAT_AREA] < 10000:
        raise ValueError("Main painted region is unexpectedly small")
    support = cv2.dilate((labels == main_label).astype(np.uint8), np.ones((9, 9), np.uint8))

    alpha = np.clip((difference - 4) / 26, 0, 1)
    alpha = np.where(pale_background, alpha, 1)
    alpha = np.where(support > 0, alpha, 0).astype(np.float32)
    # Keep straight RGB from the supplied painting instead of amplifying JPEG
    # grain through aggressive background decontamination.
    rgba = np.dstack((original, np.rint(alpha * 255).astype(np.uint8)))

    ys, xs = np.where(rgba[..., 3] > 10)
    if not len(xs):
        raise ValueError("No painted mark detected in source")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    center_x, center_y = (x0 + x1) / 2, (y0 + y1) / 2
    side = math.ceil(max(x1 - x0, y1 - y0) * 1.12)
    crop_box = (
        round(center_x - side / 2),
        round(center_y - side / 2),
        round(center_x + side / 2),
        round(center_y + side / 2),
    )
    square = Image.fromarray(rgba, "RGBA").crop(crop_box)
    output_dir.mkdir(parents=True, exist_ok=True)
    square.resize((1024, 1024), Image.Resampling.LANCZOS).save(
        output_dir / "artilus-mark.png", optimize=True
    )
    square.resize((64, 64), Image.Resampling.LANCZOS).save(
        output_dir / "artilus-favicon.png", optimize=True
    )
    print(f"source={source} size={width}x{height} paper={paper.astype(int).tolist()}")
    print(f"painted_area={int(stats[main_label, cv2.CC_STAT_AREA])} region={x0},{y0},{x1},{y1}")
    print(f"square_crop={crop_box} side={side} alpha_range={int(rgba[..., 3].min())}..{int(rgba[..., 3].max())}")
    print(f"outputs={output_dir / 'artilus-mark.png'}, {output_dir / 'artilus-favicon.png'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output_dir)


if __name__ == "__main__":
    main()
