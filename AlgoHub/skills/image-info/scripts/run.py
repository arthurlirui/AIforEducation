"""image.info — 读取图片元信息 (PIL)."""

import json
from pathlib import Path

from PIL import Image

params = json.loads(Path("params.json").read_text(encoding="utf-8"))
with Image.open(params["image"]) as img:
    info = {"width": img.width, "height": img.height,
            "mode": img.mode, "format": img.format}

out_dir = Path("out")
out_dir.mkdir(exist_ok=True)
(out_dir / "info.json").write_text(
    json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"info: {info}")
