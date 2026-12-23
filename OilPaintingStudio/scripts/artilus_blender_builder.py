"""Build a generic layered GLB from a validated Artilus SceneSpec.

Run only through BlenderBuilder, which supplies trusted script/spec/output paths:
blender --background --python-exit-code 1 --python this_file.py -- spec.json scene.glb
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def rgba(hex_color: str, emissive: bool = False) -> tuple[bpy.types.Material, tuple[float, float, float]]:
    values = tuple(int(hex_color[index:index + 2], 16) / 255.0 for index in (1, 3, 5))
    color = (*values, 1.0)
    material = bpy.data.materials.new(name=f"Artilus_{hex_color[1:]}_{'light' if emissive else 'matte'}")
    material.diffuse_color = color
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = 0.78
    if emissive:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = 2.0
    return material, color


def finish_object(obj, name: str, parent, material) -> None:
    obj.name = name
    obj.parent = parent
    obj.data.materials.append(material)


def cube(name, local_position, local_scale, parent, material):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=local_position)
    obj = bpy.context.object
    obj.scale = local_scale
    finish_object(obj, name, parent, material)
    return obj


def sphere(name, local_position, local_scale, parent, material, subdivisions=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=0.5, location=local_position)
    obj = bpy.context.object
    obj.scale = local_scale
    finish_object(obj, name, parent, material)
    bevel = obj.modifiers.new(name="Soft sculptural normals", type="SMOOTH")
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def make_layer(layer: dict, palette_index: int) -> None:
    color = layer["color"] or layer.get("palette", "#B8B8B8")
    material, _ = rgba(color, emissive=layer["kind"] == "lights")
    root = bpy.data.objects.new(f"layer_{layer['id']}", None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root["artilus_role"] = layer["role"]
    root["artilus_kind"] = layer["kind"]
    root["artilus_name"] = layer["name"]
    root.location = layer["position"]
    root.scale = layer["scale"]
    root.rotation_euler = layer["rotation"]

    kind = layer["kind"]
    if kind == "tree":
        cube(f"{layer['id']}_trunk", (0, 0, 0.7), (0.26, 0.26, 1.4), root, material)
        sphere(f"{layer['id']}_crown_a", (0, 0, 1.65), (1.3, 1.1, 1.5), root, material)
        sphere(f"{layer['id']}_crown_b", (0.35, 0.05, 1.95), (0.95, 0.9, 1.15), root, material)
    elif kind == "architecture":
        cube(f"{layer['id']}_building", (0, 0, 0.65), (1.2, 0.85, 1.3), root, material)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.95, radius2=0.0, depth=0.55,
                                       location=(0, 0, 1.55), rotation=(0, 0, math.pi / 4))
        roof = bpy.context.object
        roof.scale.y = 0.82
        finish_object(roof, f"{layer['id']}_roof", root, material)
    elif kind in {"landscape", "water", "path"}:
        thickness = 0.06 if kind in {"water", "path"} else 0.18
        cube(f"{layer['id']}_surface", (0, 0, 0), (1.8, 1.2, thickness), root, material)
        if kind == "landscape":
            sphere(f"{layer['id']}_hill", (0.35, 0.15, 0.22), (1.1, 0.75, 0.4), root, material)
    else:
        sphere(f"{layer['id']}_form", (0, 0, 0.45), (0.9, 0.9, 0.9), root, material)
        if kind == "lights":
            light_data = bpy.data.lights.new(f"{layer['id']}_light", type="POINT")
            light_data.energy = 35.0
            light_data.color = tuple(material.diffuse_color[:3])
            light_obj = bpy.data.objects.new(f"{layer['id']}_light", light_data)
            bpy.context.collection.objects.link(light_obj)
            light_obj.parent = root
            light_obj.location = (0, 0, 0.6)


def point_at(obj, target=(0, 0, 0)) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) != 2:
        raise SystemExit("expected: -- <validated-spec.json> <scene.glb>")
    spec_path, output_path = map(Path, args)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    if len(spec.get("layers", [])) < 3:
        raise ValueError("at least three layers are required")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)

    for index, layer in enumerate(spec["layers"]):
        make_layer(layer, index)

    world = bpy.data.worlds.new("Artilus World")
    bpy.context.scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (*((int(spec["palette"][0][i:i + 2], 16) / 255.0 for i in (1, 3, 5))), 1.0)
    background.inputs["Strength"].default_value = 0.32

    camera_data = bpy.data.cameras.new("Artilus Camera")
    camera = bpy.data.objects.new("Artilus Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (10, -16, 10)
    point_at(camera)
    bpy.context.scene.camera = camera

    light_data = bpy.data.lights.new("Artilus Softbox", type="AREA")
    light_data.energy = 1200.0
    light_data.shape = "DISK"
    light_data.size = 8.0
    light = bpy.data.objects.new("Artilus Softbox", light_data)
    bpy.context.collection.objects.link(light)
    light.location = (3, -4, 9)
    point_at(light)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.render.engine = "BLENDER_EEVEE"
    scene["artilus_title"] = spec["title"]
    scene["artilus_summary"] = spec["summary"]
    scene["artilus_narration"] = spec.get("narration", "")
    scene["artilus_camera_moves"] = json.dumps(spec["camera_moves"], ensure_ascii=False)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(output_path),
        export_format="GLB",
        export_materials="EXPORT",
        export_cameras=True,
        export_lights=True,
        export_yup=True,
        export_apply=True,
    )
    if not output_path.is_file() or output_path.read_bytes()[:4] != b"glTF":
        raise RuntimeError("GLB export did not produce a valid container")
    print(f"Artilus GLB exported: {output_path}")


if __name__ == "__main__":
    main()
