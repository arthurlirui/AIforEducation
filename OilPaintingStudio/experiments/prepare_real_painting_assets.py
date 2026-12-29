"""Read an authored Starry Night Blender scene without executing project code.

Run through Blender --background --disable-autoexec --python-exit-code 1
--python experiments/prepare_real_painting_assets.py -- --output <directory>.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def main() -> None:
    output = Path(sys.argv[sys.argv.index("--") + 1])
    output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    objects = []
    for index, obj in enumerate(sorted(scene.objects, key=lambda item: item.name), start=1):
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        world_vertices = [list(obj.matrix_world @ vertex.co) for vertex in mesh.vertices]
        faces = [tuple(int(i) for i in triangle.vertices) for triangle in mesh.loop_triangles]
        objects.append({
            "id": index,
            "name": obj.name,
            "vertices": world_vertices,
            "faces": faces,
            "source": "artist_authored",
            "model_name": "Artilus curated Starry Night scene",
        })
    camera = scene.camera
    width, height = 384, 304
    focal_px = camera.data.lens * width / camera.data.sensor_width

    def camera_at_frame() -> dict:
        rotation = camera.matrix_world.to_quaternion()
        eye = camera.location.copy()
        target = eye + rotation @ Vector((0, 0, -1))
        return {
            "frame": scene.frame_current,
            "f_x": focal_px,
            "f_y": focal_px,
            "c_x": width / 2,
            "c_y": height / 2,
            "eye": list(eye),
            "target": list(target),
            "up": list(rotation @ Vector((0, 1, 0))),
            "near": float(camera.data.clip_start),
            "far": float(camera.data.clip_end),
            "view_matrix": [list(row) for row in camera.matrix_world.normalized().inverted()],
            "source": "author_keyframed_camera_not_estimated",
        }

    scene.frame_set(1)
    payload = {
        "schema_version": 1,
        "scene_provenance": "artist_authored_curated_recreation_not_automatic_reconstruction",
        "source_blend": bpy.data.filepath,
        "coordinate_system": "blender_world_right_handed_with_camera_minus_z",
        "units": "artist_scene_units_not_verified_metric",
        "width": width,
        "height": height,
        "camera": camera_at_frame(),
        "camera_trajectory": [camera_at_frame() for frame in (1, 48, 96) for _ in (scene.frame_set(frame),)],
        "objects": objects,
    }
    path = output / "scene_spec.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({
        "objects": len(objects),
        "triangles": sum(len(item["faces"]) for item in objects),
        "vertices": sum(len(item["vertices"]) for item in objects),
        "camera": payload["camera"],
        "trajectory": [(item["frame"], item["eye"], item["up"]) for item in payload["camera_trajectory"]],
    }, indent=2))


if __name__ == "__main__":
    main()
