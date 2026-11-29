"""cv.resize — 缩放图片 (PIL)."""

import json
from pathlib import Path

from PIL import Image

params = json.loads(Path("params.json").read_text(encoding="utf-8"))
img = Image.open(params["image"]).convert("RGB")
width = params.get("width")
height = params.get("height")
keep = params.get("keep_aspect", True)

if not width and not height:
    raise SystemExit("width 与 height 至少给一个")
if keep:
    if width and not height:
        height = round(img.height * width / img.width)
    elif height and not width:
        width = round(img.width * height / img.height)
out = img.resize((width, height), Image.LANCZOS)

out_dir = Path("out")
out_dir.mkdir(exist_ok=True)
out.save(out_dir / "result.png")
print(f"resize: {img.size} -> {out.size}")
