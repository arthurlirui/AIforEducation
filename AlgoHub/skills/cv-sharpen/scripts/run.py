"""cv.sharpen — Unsharp Mask 锐化 (PIL)."""

import json
from pathlib import Path

from PIL import Image, ImageFilter

params = json.loads(Path("params.json").read_text(encoding="utf-8"))
img = Image.open(params["image"]).convert("RGB")
percent = params.get("percent", 150)
radius = params.get("radius", 2)

out = img.filter(ImageFilter.UnsharpMask(radius=radius,
                                         percent=percent, threshold=3))
out_dir = Path("out")
out_dir.mkdir(exist_ok=True)
out.save(out_dir / "result.png")
print(f"sharpen: percent={percent} radius={radius}")
