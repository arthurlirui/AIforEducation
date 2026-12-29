"""Runs inside Blender with one caller-supplied SceneSpec JSON argument."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector


def emission_material(name: str, color: tuple[float, float, float, float]):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = color
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])
    material["canvas3d_color_source"] = emission.name
    return material, emission


def camera_material(name: str, camera, kind: str):
    material, emission = emission_material(name, (0, 0, 0, 1))
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    if kind == "depth":
        geometry = nodes.new("ShaderNodeNewGeometry")
        dot = nodes.new("ShaderNodeVectorMath")
        dot.operation = "DOT_PRODUCT"
        forward = np.asarray(camera["target"]) - np.asarray(camera["eye"])
        forward = forward / np.linalg.norm(forward)
        links.new(geometry.outputs["Position"], dot.inputs[0])
        dot.inputs[1].default_value = tuple(forward)
        shift = nodes.new("ShaderNodeMath")
        shift.operation = "SUBTRACT"
        shift.inputs[1].default_value = float(np.dot(camera["eye"], forward))
        links.new(dot.outputs["Value"], shift.inputs[0])
        links.new(shift.outputs[0], emission.inputs["Color"])
    elif kind == "normal":
        geometry = nodes.new("ShaderNodeNewGeometry")
        # Explicit n_camera = R @ n_world, avoiding version-dependent
        # VectorTransform/shading-space conventions and normal flipping.
        for axis in range(3):
            dot = nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            dot.inputs[1].default_value = tuple(camera["world_to_camera_rotation"][axis])
            links.new(geometry.outputs["True Normal"], dot.inputs[0])
            combine_name = "normal_combine"
            if combine_name not in nodes:
                combine = nodes.new("ShaderNodeCombineXYZ")
                combine.name = combine_name
            else:
                combine = nodes[combine_name]
            links.new(dot.outputs["Value"], combine.inputs[axis])
        scale = nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (0.5, 0.5, 0.5)
        offset = nodes.new("ShaderNodeVectorMath")
        offset.operation = "ADD"
        offset.inputs[1].default_value = (0.5, 0.5, 0.5)
        links.new(combine.outputs[0], scale.inputs[0])
        links.new(scale.outputs[0], offset.inputs[0])
        links.new(offset.outputs[0], emission.inputs["Color"])
    elif kind == "source_uv":
        attribute = nodes.new("ShaderNodeAttribute")
        attribute.attribute_name = "source_anchor"
        links.new(attribute.outputs["Vector"], emission.inputs["Color"])
    return material


def main():
    payload_path = Path(sys.argv[sys.argv.index("--") + 1])
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    root = Path(payload["output"])
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    if hasattr(scene.cycles, "filter_width"):
        scene.cycles.filter_width = 0.01
    scene.view_settings.view_transform = "Standard"
    try:
        scene.view_settings.look = "None"
    except TypeError:
        pass
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.world.color = (0.02, 0.02, 0.02)
    camera_data = bpy.data.cameras.new("Canvas3D_SourceCamera")
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    parameters = payload["camera"]
    import math
    inverse_view = np.eye(4)
    eye = np.asarray(parameters["eye"], dtype=float)
    target = np.asarray(parameters["target"], dtype=float)
    up = np.asarray(parameters["up"], dtype=float)
    forward = (target - eye) / np.linalg.norm(target - eye)
    right = np.cross(forward, up)
    right /= np.linalg.norm(right)
    true_up = np.cross(right, forward)
    view = np.eye(4)
    view[:3, 0] = right
    view[:3, 1] = true_up
    view[:3, 2] = -forward
    view[:3, 3] = -eye
    camera.matrix_world = Matrix(np.linalg.inv(view).tolist())
    camera_data.type = "PERSP"
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.sensor_width = 36
    camera_data.lens = parameters["f_x"] * 36 / parameters["width"]
    camera_data.clip_start = parameters["near"]
    camera_data.clip_end = parameters["far"]
    camera_data.shift_x = (parameters["width"] / 2 - parameters["c_x"]) / parameters["width"]
    camera_data.shift_y = (parameters["c_y"] - parameters["height"] / 2) / parameters["width"]
    scene.render.resolution_x = parameters["width"]
    scene.render.resolution_y = parameters["height"]
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene["canvas3d_units"] = payload["units"]
    scene["canvas3d_coordinate_system"] = payload["coordinate_system"]
    scene["canvas3d_note"] = "Geometry and UV only; no neural anisotropic reconstruction is claimed."
    light_data = bpy.data.lights.new("ClayKey", type="AREA")
    light_data.energy = 150
    light_data.shape = "DISK"
    light_data.size = 3
    light = bpy.data.objects.new(light_data.name, light_data)
    scene.collection.objects.link(light)
    light.location = eye + true_up * 0.6 + right * -0.4
    light.rotation_euler = (Vector(target) - light.location).to_track_quat("-Z", "Y").to_euler()
    objects = []
    clay_materials = []
    for record in payload["objects"]:
        mesh = bpy.data.meshes.new(record["label"] + "_mesh")
        mesh.from_pydata(record["vertices"], [], record["faces"])
        mesh.update()
        obj = bpy.data.objects.new(f"object_{record['id']:03d}_{record['label']}", mesh)
        scene.collection.objects.link(obj)
        obj["canvas3d_object_id"] = record["id"]
        obj["canvas3d_geometry_source"] = record["source"]
        obj["canvas3d_reconstruction_model"] = record["model_name"]
        attribute = mesh.attributes.new(name="source_anchor", type="FLOAT_VECTOR", domain="POINT")
        for index, item in enumerate(record["source_uv"]):
            confidence = record["source_confidence"][index]
            attribute.data[index].vector = (item[0], item[1], confidence)
        clay = bpy.data.materials.new(f"Clay_{record['id']}")
        clay.diffuse_color = (0.7, 0.7, 0.7, 1)
        clay.use_nodes = True
        bsdf = clay.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.7, 0.7, 0.7, 1)
            bsdf.inputs["Roughness"].default_value = 1
        obj.data.materials.append(clay)
        objects.append(record)
        clay_materials.append(clay)
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "scene.blend"))
    glb_path = root / "scene.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb_path), export_format="GLB", export_animations=False, export_cameras=True)
    for obj, clay in zip(scene.objects, clay_materials):
        if obj.type == "MESH":
            obj.data.materials.clear()
            obj.data.materials.append(clay)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.filepath = str(root / "clay.png")
    bpy.ops.render.render(write_still=True)
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        record = next(item for item in objects if item["id"] == obj["canvas3d_object_id"])
        obj.data.materials.clear()
        depth = camera_material(f"Depth_{record['id']}", parameters, "depth")
        obj.data.materials.append(depth)
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "32"
    scene.render.image_settings.color_mode = "RGBA"
    for kind, filename in (("depth", "depth.exr"), ("normal", "normal.exr"), ("source_uv", "source_uv.exr")):
        for obj in scene.objects:
            if obj.type != "MESH":
                continue
            material = obj.data.materials[0]
            if kind != "depth":
                record = next(item for item in objects if item["id"] == obj["canvas3d_object_id"])
                new_material = camera_material(f"{kind}_{record['id']}", parameters, kind)
                obj.data.materials.clear()
                obj.data.materials.append(new_material)
        scene.render.filepath = str(root / filename)
        bpy.ops.render.render(write_still=True)
    for obj in scene.objects:
        if obj.type != "MESH":
            continue
        index = obj["canvas3d_object_id"]
        normalized = index / 255.0
        material, _ = emission_material(f"ID_{index}", (normalized, normalized, normalized, 1))
        obj.data.materials.clear()
        obj.data.materials.append(material)
    scene.render.filepath = str(root / "object_id.exr")
    bpy.ops.render.render(write_still=True)
    manifest = {
        "backend": "blender_cycles_cpu",
        "blender_version": bpy.app.version_string,
        "artificial_intelligence_inferred_video": False,
        "units": payload["units"],
        "object_provenance": [{key: obj[key] for key in ("id", "label", "source", "model_name")} for obj in objects],
        "files": ["scene.blend", "scene.glb", "clay.png", "depth.exr", "normal.exr", "source_uv.exr", "object_id.exr"],
        "depth": "linear_scene_depth_along_camera_forward_inf_background",
        "normal": "camera_space_normal_encoded_0.5n_plus_0.5_in_EXR",
        "source_uv": "R=source_u, G=source_v, B=source_confidence; native float EXR",
        "object_id": "R=object_id_divided_by_255; zero denotes background",
        "no_texture_materials": True,
    }
    (root / "blender_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
