"""Read-only diagnostics for Artilus Blender assets."""
import bpy
from mathutils import Vector

for ob in bpy.data.objects:
    if ob.type != "MESH" or not ob.name.startswith("StarryNight"):
        continue
    coords = [ob.matrix_world @ Vector(corner) for corner in ob.bound_box]
    lo = [round(min(v[i] for v in coords), 3) for i in range(3)]
    hi = [round(max(v[i] for v in coords), 3) for i in range(3)]
    print("ARTILUS_BOUNDS", ob.name, "loc", tuple(round(v, 3) for v in ob.location),
          "dims", tuple(round(v, 3) for v in ob.dimensions), "lo", lo, "hi", hi,
          "parent", ob.parent.name if ob.parent else None)
