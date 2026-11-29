"""cv.denoise — 中值/高斯去噪 (PIL)."""

import json
from pathlib import Path

from PIL import Image, ImageFilter

params = json.loads(Path("params.json").read_text(encoding="utf-8"))
img = Image.open(params["image"]).convert("RGB")
method = params.get("method", "median")
size = params.get("size", 3)

if method == "gaussian":
    out = img.filter(ImageFilter.GaussianBlur(radius=size))
else:
    out = img.filter(ImageFilter.MedianFilter(size=size))

out_dir = Path("out")
out_dir.mkdir(exist_ok=True)
out.save(out_dir / "result.png")
print(f"denoise: method={method} size={size} in={img.size}")
