"""Inspect exported GLB metadata without executing the model or any source code."""
import json
import struct
from pathlib import Path

path = Path(r"D:/Code/AIforEducation/Portal/frontend/public/artilus/assets/world.glb")
data = path.read_bytes()
length, kind = struct.unpack("<I4s", data[12:20])
model = json.loads(data[20:20 + length])
print("mesh count:", len(model.get("meshes", [])))
print("image count:", len(model.get("images", [])))
print("extensions required:", model.get("extensionsRequired", []))
for image in model.get("images", []):
    print("image:", {key: image.get(key) for key in ("name", "uri", "mimeType", "bufferView")})
