"""Pack every Artilus source image into the editable Blender source, then verify."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import bpy

import sys

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
source = args.source.resolve()
if not source.is_file() or source.suffix != ".blend":
    raise SystemExit("Supply an existing Artilus .blend file")
bpy.ops.wm.open_mainfile(filepath=str(source))
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(source))
images = [image for image in bpy.data.images if image.source == "FILE"]
missing = [image.name for image in images if not image.packed_file]
if missing:
    raise RuntimeError(f"Images still unpacked: {missing}")
print(json.dumps({"file": str(source), "images": len(images), "packed": len(images), "missing": missing}, ensure_ascii=False, indent=2))
