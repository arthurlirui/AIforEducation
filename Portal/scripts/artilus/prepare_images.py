"""Prepare source painting crops without relying on Blender image pixel I/O."""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

p = argparse.ArgumentParser()
p.add_argument("--repo", type=Path, required=True)
args = p.parse_args()
root = args.repo.resolve()
out = root / "Portal" / "frontend" / "public" / "artilus" / "assets" / "textures"
out.mkdir(parents=True, exist_ok=True)
with Image.open(root / "images" / "Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg") as image:
    w, h = image.size
    crop = image.crop((int(w * .18), 0, w, int(h * .64)))
    crop.save(out / "StarrySkyCrop.png")
print("Prepared the verified original-sky texture.")
