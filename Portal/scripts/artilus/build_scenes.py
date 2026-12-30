"""Build Artilus' original museum and painterly Starry Night in Blender.

Run from outside the asset directories:
  blender -b --python Portal/scripts/artilus/build_scenes.py -- \
    --repo D:/Code/AIforEducation --mode gallery
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
p = argparse.ArgumentParser()
p.add_argument("--repo", type=Path, required=True)
p.add_argument("--mode", choices=("gallery", "world"), required=True)
p.add_argument("--quick", action="store_true")
p.add_argument("--animate", action="store_true")
p.add_argument("--frames", type=int, default=96)
args = p.parse_args(ARGS)
ROOT = Path(bpy.path.abspath("//"))
OUT = args.repo / "Portal" / "frontend" / "public" / "artilus" / "assets"
SOURCE = args.repo / "Portal" / "assets" / "artilus"
OUT.mkdir(parents=True, exist_ok=True)
SOURCE.mkdir(parents=True, exist_ok=True)
(OUT / "textures").mkdir(exist_ok=True)
random.seed(1889)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError:
    scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 960 if args.quick else 1600
scene.render.resolution_y = 540 if args.quick else 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
scene.render.fps = 12
scene.world = bpy.data.worlds.new("Artilus atmosphere")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.045, .065, .09, 1)
scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .35
scene.world.color = (0.025, 0.025, 0.025)
scene.view_settings.look = "AgX - Medium High Contrast"
try:
    scene.eevee.taa_render_samples = 16 if args.quick else 48
except AttributeError:
    pass


def rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))


def material(name, color, roughness=.6, metallic=0., emission=0., texture=None):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb(color), 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb(color), 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*rgb(color), 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    if texture:
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(texture), check_existing=True)
        m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = .16
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = .26
    return m


def textured_material(name, image_path, roughness=.5, metallic=0.,
                      color=(1., 1., 1.), specular=.34):
    """Principled material driven by an embedded CC0 surface texture (no emission)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(image_path), check_existing=True)
    tex.extension = "REPEAT"
    m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    m.diffuse_color = (*color, 1)
    return m


def han_baiyu_textures():
    """Fine white jade marble, pale-grey veining and hairline floor joints."""
    field = OUT / "textures"
    natural = bpy.data.images.load(str(SOURCE / "textures" / "WainscotCreamMarble.jpg"))
    width, height = natural.size
    pixels = np.empty(width * height * 4, dtype=np.float32)
    natural.pixels.foreach_get(pixels)
    stone = pixels.reshape(height, width, 4).copy()
    luminance = np.mean(stone[:, :, :3], axis=2)
    # Retain the real stone's fine veins, but remove its ochre cast and strong
    # mineral contrast so the dome and paving read as polished Han-baiyu.
    shade = .855 + (luminance - float(np.median(luminance))) * .63
    shade -= np.maximum(.57 - luminance, 0) * .36
    stone[:, :, :3] = np.clip(shade, .66, .94)[:, :, None] * np.array([1.002, 1., .984])
    stone_path = field / "HanBaiyuMarble.png"
    image = bpy.data.images.new("HanBaiyuMarble", width=width, height=height)
    image.pixels.foreach_set(stone.ravel())
    image.filepath_raw = str(stone_path)
    image.file_format = "PNG"
    image.save()
    image.pack()

    size = width * 2
    paving = np.empty((size, size, 4), dtype=np.float32)
    for row in range(2):
        for col in range(2):
            slab = np.flipud(stone) if (row + col) % 2 else np.fliplr(stone)
            if row != col:
                slab = slab[:, :, :].transpose(1, 0, 2)
            paving[row*height:(row+1)*height, col*width:(col+1)*width] = slab
    joint = max(1, round(width * .002))
    coords = np.arange(size)
    joint_mask = (coords < joint) | (coords == width)
    paving[:, joint_mask, :3] = np.array([.70, .72, .70])
    paving[joint_mask, :, :3] = np.array([.70, .72, .70])
    paving_path = field / "HanBaiyuFloor.png"
    floor = bpy.data.images.new("HanBaiyuFloor", width=size, height=size)
    floor.pixels.foreach_set(paving.ravel())
    floor.filepath_raw = str(paving_path)
    floor.file_format = "PNG"
    floor.save()
    floor.pack()
    return stone_path, paving_path


def mesh_obj(name, verts, faces, mat, uvs=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    if mat:
        mesh.materials.append(mat)
    if uvs is not None:
        uv = mesh.uv_layers.new(name="ArtilusUV")
        for poly in mesh.polygons:
            for loop_index in poly.loop_indices:
                uv.data[loop_index].uv = uvs[mesh.loops[loop_index].vertex_index]
    return ob


def box(name, loc, scale, mat, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    if bevel:
        mod = ob.modifiers.new("Hand-finished edges", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        ob.modifiers.new("Weighted surface normals", "WEIGHTED_NORMAL")
    return ob


def box_batch(name, items, mats):
    verts, faces, indices = [], [], []
    signs = [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
    local_faces = [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
    for loc, size, idx in items:
        base = len(verts)
        verts.extend([(loc[0] + x*size[0]/2, loc[1] + y*size[1]/2, loc[2] + z*size[2]/2) for x,y,z in signs])
        faces.extend([tuple(base+j for j in f) for f in local_faces])
        indices.extend([idx] * 6)
    ob = mesh_obj(name, verts, faces, None)
    for mat in mats:
        ob.data.materials.append(mat)
    for poly, idx in zip(ob.data.polygons, indices):
        poly.material_index = int(idx)
    return ob


def cylinder(name, loc, radius, depth, mat, vertices=40):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def sphere(name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def tube(name, coords, radius, mat, cyclic=False):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 16
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    spline.points.add(len(coords)-1)
    for pt, co in zip(spline.points, coords):
        point = (*co, 1) if len(co) == 3 else co
        pt.co = point
        if len(co) == 4:
            pt.radius = co[3]
    spline.use_cyclic_u = cyclic
    ob = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(ob)
    curve.materials.append(mat)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob.select_set(False)
    return bpy.context.object


def light(name, loc, power, color, size=4, target=(0, 0, 0), kind="AREA"):
    data = bpy.data.lights.new(name, kind)
    data.energy = power
    data.color = rgb(color)
    if kind == "AREA":
        data.shape = "DISK"
        data.size = size
    elif kind == "POINT":
        data.shadow_soft_size = size
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    scene.collection.objects.link(ob)
    if kind == "AREA":
        ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()
    return ob


def camera(name, loc, target, lens=32):
    data = bpy.data.cameras.new(name)
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()
    data.lens = lens
    scene.collection.objects.link(ob)
    scene.camera = ob
    return ob


def artwork_nameplate(name, title, artist, year, loc, width, mats):
    """Low reading podium, aligned with its frame and reachable by raycast."""
    bronze, dark, gold = mats
    ivory = material(f"{name} porcelain museum label", "E5DCC5", .55, emission=.12)
    ink = material(f"{name} museum label lettering", "17303A", .8, emission=.2)
    info = bpy.data.objects.new(f"{name}_Info", None)
    scene.collection.objects.link(info)
    info.location = (0, 0, -loc[2])
    for suffix, pos, size, mat in (
        ("Foot", (0, -.88, .06), (min(width * .56 + .25, 1.95), .8, .12), dark),
        ("Stem", (0, -.88, .39), (min(width * .34 + .2, 1.15), .52, .64), dark),
        ("Plaque", (0, -.9, .99), (min(width * .66 + .35, 2.2), .12, .58), ivory),
        ("Plaque_lower_brass", (0, -.968, .715), (min(width * .66 + .35, 2.2), .035, .035), gold),
    ):
        part = box(f"{name}_Info_{suffix}", pos, size, mat, .025)
        part.parent = info
    label = bpy.data.curves.new(f"{name}_Info_Text_curve", "FONT")
    label.body = f"{title.upper()}\n{artist.upper()} · {year}"
    label.align_x = "CENTER"
    label.align_y = "CENTER"
    label.size = .125 if len(title) > 24 else .145
    label.space_line = 1.12
    label.extrude = 0
    label.materials.append(ink)
    text = bpy.data.objects.new(f"{name}_Info_Text", label)
    scene.collection.objects.link(text)
    text.parent = info
    text.location = (0, -.966, .99)
    text.rotation_euler = (math.pi / 2, 0, 0)
    return info


def artwork(name, filename, loc, width, height, mats, rotation=(0, 0, 0), caption=None):
    image = args.repo / "images" / filename
    art = material(f"{name} — original painting texture", "FFFFFF", .72, texture=image)
    # A front-facing X/Z rectangle, with a full image UV; frame is real geometry.
    frame = bpy.data.objects.new(name, None)
    scene.collection.objects.link(frame)
    ob = mesh_obj(f"{name}_Artwork", [(-width/2,0,-height/2),(width/2,0,-height/2),(width/2,0,height/2),(-width/2,0,height/2)], [(0,1,2,3)], art, [(0,0),(1,0),(1,1),(0,1)])
    ob.parent = frame
    frame.location = loc
    frame.rotation_euler = rotation
    bronze, dark, gold = mats
    for layer, factor, depth in ((0, .13, .18), (1, .07, .23), (2, .026, .27)):
        outward = width/2 + factor + .055
        upward = height/2 + factor + .055
        bar = [dark, bronze, gold][layer]
        for idx, (pos, size) in enumerate((
            ((0,-depth/2,upward), (width+2*factor+.22,depth,.11)),
            ((0,-depth/2,-upward), (width+2*factor+.22,depth,.11)),
            ((-outward,-depth/2,0), (.11,depth,height+2*factor+.22)),
            ((outward,-depth/2,0), (.11,depth,height+2*factor+.22)),
        )):
            part = box(f"{name}_Frame_{layer}_{idx}", pos, size, bar, .025)
            part.parent = frame
    arch = tube(f"{name}_Arched_pediment", [
        ((width/2+.29)*math.cos(i*math.pi/32), -.02,
         height/2+.22+.49*math.sin(i*math.pi/32)) for i in range(33)
    ], .035, gold)
    arch.parent = frame
    plaque = artwork_nameplate(name, *(caption or (name, "", "")), loc=loc, width=width, mats=mats)
    plaque.parent = frame
    return frame


def painting_texture(name, base, accents, count=1300):
    rng = np.random.default_rng(sum(map(ord, name)))
    n = 512
    canvas = np.zeros((n, n, 4), dtype=np.float32)
    canvas[:] = (*rgb(base), 1)
    colors = np.array([rgb(c) for c in accents])
    for _ in range(count):
        y, x = rng.integers(0, n, 2)
        w = int(rng.integers(12, 80))
        h = int(rng.integers(1, 5))
        x1, x2 = max(0, x-w//2), min(n, x+w//2)
        y1, y2 = max(0, y-h//2), min(n, y+h//2)
        color = colors[rng.integers(0, len(colors))]
        canvas[y1:y2, x1:x2, :3] = color * rng.uniform(.85, 1.12)
    canvas[:,:,:3] = np.clip(canvas[:,:,:3], 0, 1)
    img = bpy.data.images.new(name, width=n, height=n)
    img.pixels.foreach_set(canvas.ravel())
    path = OUT / "textures" / f"{name}.png"
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    img.pack()
    return path


def arch_points(x, y, z, radius, rise, plane="XZ", steps=36):
    return [(x + radius*math.cos(t*math.pi/steps), y, z + rise*math.sin(t*math.pi/steps)) for t in range(steps+1)]


def circle_points(radius, z, steps=80):
    return [(radius*math.cos(i*math.tau/steps), radius*math.sin(i*math.tau/steps), z) for i in range(steps+1)]


def crystal_prism(verts, faces, x, y, z, height, width):
    """Append one faceted crystal drop (an elongated bipyramid) to a batch mesh."""
    base = len(verts)
    half = height/2
    verts.extend([
        (x, y, z + half),
        (x + width, y, z),
        (x, y + width, z),
        (x - width, y, z),
        (x, y - width, z),
        (x, y, z - half),
    ])
    for i in range(4):
        a = 1 + i
        b = 1 + (i + 1) % 4
        faces.append((base, base + a, base + b))
        faces.append((base + 5, base + b, base + a))


def build_chandelier(gold, ivory, teal_enamel, crystal_mat, core_mat, flame_mat):
    """A three-tier gilded crystal chandelier with a glowing lantern core.

    The first object named Chandelier_Core is looked up by MuseumScene.js so the
    Three.js scene can place its real point light and additive halo at the core.
    """
    # Carved ceiling rose and radiating gilt rays replace the former flat oculus.
    cylinder("Chandelier ceiling rose", (0, 0, 9.20), 1.35, .07, teal_enamel, 64)
    for r, z in ((1.37, 9.155), (1.20, 9.148), (.98, 9.142)):
        tube("Chandelier rose ring", circle_points(r, z), .032, gold, cyclic=True)
    for i in range(32):
        a = math.tau*i/32
        reach = 1.31 if i % 2 == 0 else 1.13
        tube("Chandelier rose ray", [
            (.76*math.cos(a), .76*math.sin(a), 9.135),
            (reach*math.cos(a), reach*math.sin(a), 9.135),
        ], .028, gold)
    cylinder("Chandelier rose boss", (0, 0, 9.12), .47, .14, gold, 48)
    cylinder("Chandelier suspension stem", (0, 0, 8.54), .055, 1.02, gold, 24)
    for z, rad in ((8.98, .095), (8.62, .075)):
        sphere("Chandelier stem knot", (0, 0, z), (rad, rad, .10), gold)
    cylinder("Chandelier crown collar", (0, 0, 8.02), .36, .10, gold, 40)
    tube("Chandelier crown ring", circle_points(.39, 8.02), .03, gold, cyclic=True)

    # Central glowing lantern: collars, gilt ribs and faceted crystal cage.
    cylinder("Chandelier lantern top collar", (0, 0, 7.92), .32, .09, gold, 40)
    cylinder("Chandelier lantern bottom collar", (0, 0, 6.58), .29, .09, gold, 40)
    sphere("Chandelier_Core", (0, 0, 7.25), (.29, .29, .46), core_mat)
    for i in range(8):
        a = math.tau*i/8
        rib = []
        for s in range(11):
            t = s/10
            radius = .27 + .25*math.sin(math.pi*t)**.85
            rib.append((radius*math.cos(a), radius*math.sin(a), 7.88 - 1.26*t))
        tube("Chandelier lantern rib", rib, .023, gold)
    cylinder("Chandelier lower stem", (0, 0, 6.25), .07, .58, gold, 24)
    sphere("Chandelier lower finial", (0, 0, 5.98), (.12, .12, .17), gold)

    crystal_verts, crystal_faces = [], []
    for i in range(16):
        a = math.tau*i/16
        crystal_prism(crystal_verts, crystal_faces,
                      .47*math.cos(a), .47*math.sin(a), 7.25, .82, .055)
    for i in range(24):
        a = math.tau*i/24
        crystal_prism(crystal_verts, crystal_faces,
                      1.06*math.cos(a), 1.06*math.sin(a), 9.09, .12, .05)
    crystal_prism(crystal_verts, crystal_faces, 0, 0, 5.62, .64, .13)

    # Three staggered tiers: sweeping arms, candle flames and crystal swags.
    tiers = (
        (8, 0.98, 8.12, 0.42, 0.20, 0.0),
        (12, 1.56, 7.28, 0.54, 0.26, math.pi/36),
        (16, 2.02, 6.45, 0.68, 0.32, 0.0),
    )
    for count, radius, z, drop_len, sag, offset in tiers:
        tube("Chandelier gold tier ring", circle_points(radius, z), .048, gold, cyclic=True)
        tube("Chandelier tier fillet", circle_points(radius - .11, z + .07), .018, gold, cyclic=True)
        for i in range(count):
            a = math.tau*i/count + offset
            arm = []
            for s in range(11):
                t = s/10
                rr = .34 + (radius - .05 - .34)*t
                zz = (z + .36) + ((z + .10) - (z + .36))*t - sag*math.sin(math.pi*t)
                arm.append((rr*math.cos(a), rr*math.sin(a), zz))
            tube("Chandelier arm", arm, .042, gold)
            cx, cy = radius*math.cos(a), radius*math.sin(a)
            cylinder("Chandelier bobeche", (cx, cy, z + .16), .095, .03, gold, 24)
            cylinder("Chandelier candle", (cx, cy, z + .27), .033, .18, ivory, 12)
            sphere("Chandelier flame", (cx, cy, z + .40), (.048, .048, .085), flame_mat)
            crystal_prism(crystal_verts, crystal_faces,
                          radius*.99*math.cos(a), radius*.99*math.sin(a),
                          z - .12 - drop_len/2, drop_len, .085)
        for i in range(count):
            a0 = math.tau*i/count + offset
            a1 = math.tau*(i + 1)/count + offset
            for j in range(1, 7):
                t = j/7
                a = a0 + (a1 - a0)*t
                zz = z - .10 - sag*.65*math.sin(math.pi*t)
                crystal_prism(crystal_verts, crystal_faces,
                              radius*math.cos(a), radius*math.sin(a), zz, .095, .054)
    mesh_obj("Chandelier crystal prisms", crystal_verts, crystal_faces, crystal_mat)

    # Blender-only rendering lights (GLB omits lights; MuseumScene.js adds the
    # corresponding real point light and halo at Chandelier_Core).
    for name, z, power, size in (
        ("Chandelier core warm light", 7.25, 360, 1.15),
        ("Chandelier upper crystal light", 8.15, 100, .9),
        ("Chandelier lower crystal light", 6.45, 160, 1.35),
    ):
        lamp = light(name, (0, 0, z), power, "FFD39B", size, kind="POINT")
        lamp.data.use_shadow = False


def build_gallery():
    # Blender coordinates: +Y is the far end wall, -Y the entrance wall.
    # The hall is 28 m x 40 m (twice the 20 m x 28 m floor of the first build).
    W, D = 14.0, 20.0
    wall_x = W - .3          # side-wall centres
    art_x = wall_x - .32     # side-wall picture plane
    end_y = D - .34          # far end-wall picture plane
    entrance_y = -D + .34    # entrance-wall picture plane
    textures = SOURCE / "textures"
    teal = material("Petrol-blue wall silk", "183D43", .74)
    ivory = material("Warm limestone", "D3C7A9", .5)
    pale = material("Carved ivory capitals", "F0DEB5", .42)
    gold = material("Brushed museum brass", "B29B62", .29, .68)
    bronze = material("Dark antique gilt", "60503B", .32, .54)
    dark = material("Walnut frame", "221D1A", .4)
    marble_a = material("Honed cream marble", "D7CCB3", .29)
    marble_path, floor_path = han_baiyu_textures()
    floor_mat = textured_material("Polished Han-baiyu marble paving", floor_path, .36, 0., specular=.18)
    grout_mat = material("Recessed warm-grey marble joints", "A9AAA3", .58)
    vault_mat = textured_material("Fine Han-baiyu marble vault", marble_path, .42, 0., specular=.20)
    border_mat = material("Deep green-black marble border", "182C31", .2, .06)
    wall_mat = textured_material("Petrol-blue damask silk wall", textures / "TealDamaskWall.jpg", .56, .04)
    dado_mat = textured_material("Honed cream marble dado", textures / "WainscotCreamMarble.jpg", .26)
    box("Marble foundation", (0,0,-.22), (2*W+.6,2*D+.6,.4), marble_a)
    # Pale marble paving with 1.5 m slabs, fine joints and restrained gold inlay.
    inset = .85
    fx0, fx1, fy0, fy1 = -W + inset, W - inset, -D + inset, D - inset
    floor_tile = 1.5
    mesh_obj("Marble paving joint bed", [
        (fx0, fy0, .004), (fx1, fy0, .004), (fx1, fy1, .004), (fx0, fy1, .004),
    ], [(0, 1, 2, 3)], grout_mat)
    # Actual four-millimetre slab joints stay visible under grazing light. Each
    # slab samples a quadrant of the two-by-two marble atlas with a different
    # orientation, rather than drawing a grid over one large planar texture.
    floor_verts, floor_faces, floor_uvs = [], [], []
    joint = .004
    for ix in range(-8, 9):
        for iy in range(-13, 14):
            cx, cy = ix * floor_tile, iy * floor_tile
            x0, x1 = cx - floor_tile/2 + joint/2, cx + floor_tile/2 - joint/2
            y0, y1 = cy - floor_tile/2 + joint/2, cy + floor_tile/2 - joint/2
            base = len(floor_verts)
            floor_verts.extend([(x0,y0,.012), (x1,y0,.012), (x1,y1,.012), (x0,y1,.012)])
            floor_faces.append(tuple(base + k for k in range(4)))
            cell_u, cell_v = (ix % 2)/2, (iy % 2)/2
            flip_x, flip_y = (ix + iy) % 2 == 0, ix % 3 == 0
            for u, v in ((0,0), (1,0), (1,1), (0,1)):
                if flip_x:
                    u = 1-u
                if flip_y:
                    v = 1-v
                floor_uvs.append((cell_u + u/2, cell_v + v/2))
    mesh_obj("Grand checkered marble floor", floor_verts, floor_faces, floor_mat, floor_uvs)
    box_batch("Deep marble floor border", [
        ((0, (fy1 + D) / 2, -.004), (2*W, inset, .036), 0),
        ((0, -(fy1 + D) / 2, -.004), (2*W, inset, .036), 0),
        (((fx1 + W) / 2, 0, -.004), (inset, 2*fy1, .036), 0),
        ((-(fx1 + W) / 2, 0, -.004), (inset, 2*fy1, .036), 0),
    ], [border_mat])
    for x in (-fx1, fx1):
        box("Floor brass border inlay", (x, 0, .016), (.075, 2*fy1, .012), gold)
    for y in (-fy1, fy1):
        box("Floor brass border inlay", (0, y, .016), (2*fx1, .075, .012), gold)
    for x in (-wall_x,wall_x):
        box("Wall dado", (x,0,.65), (.56,2*D,1.3), ivory)
        box("High gallery wall", (x,0,2.9), (.4,2*D,3.5), teal)
        for z,w in ((1.38,.18),(1.52,.07),(4.72,.2),(4.9,.11)):
            box("Continuous carved cornice", (x,0,z), (.25,2*D,w), pale)
    box("Museum end wall", (0,D,2.7), (2*W,.45,5.4), teal)
    box("Entrance shadow wall", (0,-D,2.7), (2*W,.45,5.4), teal)
    box("End wall dado", (0,D-.3,.65), (2*W,.36,1.3), ivory)
    box("Entrance wall dado", (0,-D+.3,.65), (2*W,.36,1.3), ivory)
    # CC0 damask silk upper walls and cream marble dado panels (UVs repeat in metres).
    damask_tile, marble_tile = 3.5, 1.3
    dado_x = wall_x - .56/2 - .012
    high_x = wall_x - .4/2 - .012
    def textured_wall(name, verts, mat, u_repeat, v_repeat):
        return mesh_obj(name, verts, [(0, 1, 2, 3)], mat, [
            (0, 0), (u_repeat, 0), (u_repeat, v_repeat), (0, v_repeat),
        ])
    textured_wall("Left marble dado panels", [
        (-dado_x, -D, 0), (-dado_x, D, 0), (-dado_x, D, 1.3), (-dado_x, -D, 1.3),
    ], dado_mat, 2*D/marble_tile, 1.3/marble_tile)
    textured_wall("Right marble dado panels", [
        (dado_x, D, 0), (dado_x, -D, 0), (dado_x, -D, 1.3), (dado_x, D, 1.3),
    ], dado_mat, 2*D/marble_tile, 1.3/marble_tile)
    textured_wall("Left damask wall silk", [
        (-high_x, -D, 1.3), (-high_x, D, 1.3), (-high_x, D, 4.65), (-high_x, -D, 4.65),
    ], wall_mat, 2*D/damask_tile, 3.35/damask_tile)
    textured_wall("Right damask wall silk", [
        (high_x, D, 1.3), (high_x, -D, 1.3), (high_x, -D, 4.65), (high_x, D, 4.65),
    ], wall_mat, 2*D/damask_tile, 3.35/damask_tile)
    textured_wall("End marble dado panels", [
        (-13.4, D - .3 - .18 - .012, 0), (13.4, D - .3 - .18 - .012, 0),
        (13.4, D - .3 - .18 - .012, 1.3), (-13.4, D - .3 - .18 - .012, 1.3),
    ], dado_mat, 26.8/marble_tile, 1.3/marble_tile)
    textured_wall("Entrance marble dado panels", [
        (13.4, -D + .3 + .18 + .012, 0), (-13.4, -D + .3 + .18 + .012, 0),
        (-13.4, -D + .3 + .18 + .012, 1.3), (13.4, -D + .3 + .18 + .012, 1.3),
    ], dado_mat, 26.8/marble_tile, 1.3/marble_tile)
    textured_wall("End damask wall silk", [
        (-13.4, D - .45/2 - .012, 1.3), (13.4, D - .45/2 - .012, 1.3),
        (13.4, D - .45/2 - .012, 4.8), (-13.4, D - .45/2 - .012, 4.8),
    ], wall_mat, 26.8/damask_tile, 3.5/damask_tile)
    textured_wall("Entrance damask wall silk", [
        (13.4, -D + .45/2 + .012, 1.3), (-13.4, -D + .45/2 + .012, 1.3),
        (-13.4, -D + .45/2 + .012, 4.8), (13.4, -D + .45/2 + .012, 4.8),
    ], wall_mat, 26.8/damask_tile, 3.5/damask_tile)
    # Dense enough to keep the silhouette continuous, with smooth vertex normals
    # exported to glTF; no flat-shaded highlights across the long barrel surface.
    angular_segments, length_segments = 256, 80
    roof_texture_metres = 2.6
    arc = [0.]
    previous = None
    for i in range(angular_segments + 1):
        theta = math.pi * i / angular_segments
        point = Vector((W*math.cos(theta), 4.8 + 4.6*math.sin(theta)))
        if previous is not None:
            arc.append(arc[-1] + (point - previous).length)
        previous = point
    verts, faces, uvs = [], [], []
    for j in range(length_segments + 1):
        y = -D + 2*D * j / length_segments
        for i in range(angular_segments + 1):
            theta = math.pi * i / angular_segments
            verts.append((W*math.cos(theta), y, 4.8 + 4.6*math.sin(theta)))
            uvs.append((arc[i] / roof_texture_metres, (y + D) / roof_texture_metres))
    row = angular_segments + 1
    faces.extend(
        (j*row + i, j*row + i+1, (j+1)*row + i+1, (j+1)*row + i)
        for j in range(length_segments) for i in range(angular_segments)
    )
    vault = mesh_obj("Elliptical gallery vault", verts, faces, vault_mat, uvs)
    for polygon in vault.data.polygons:
        polygon.use_smooth = True
    for y in (-15,-9,-3,3,9,15):
        tube("Vault limestone rib", arch_points(0,y,4.8,W,4.6,steps=128), .12, ivory)
        tube("Vault gilded inner edge", arch_points(0,y-.035,4.76,W-.18,4.51,steps=128), .032, gold)
    # Longitudinal coffers and gold fillets.
    for fraction in (-.75,-.5,-.25,0,.25,.5,.75):
        x = W*fraction
        z = 4.8 + 4.6*math.sqrt(1-fraction**2)
        box("Longitudinal vault seam", (x,0,z), (.09,2*D,.09), gold)
    # Pilasters and architraves create the neoclassical visual rhythm.
    for side in (-1,1):
        for y in (-12,0,12):
            x = (wall_x-.22)*side
            box("Fluted pilaster shaft", (x,y,2.75), (.5,.54,3.25), ivory, .035)
            for offset in (-.18,0,.18):
                box("Inset shaft flute", (x-side*.266,y+offset,2.8), (.012,.035,2.65), bronze)
            box("Pilaster base", (x-side*.02,y,1.2), (.64,.75,.24), pale, .035)
            box("Corinthian capital", (x-side*.03,y,4.46), (.77,.87,.24), pale, .025)
            box("Capital gilded detail", (x-side*.05,y,4.61), (.82,.92,.055), gold)
    # 21 framed works spaced in equal gaps inside the eleven-metre bays between
    # fitting rooms, pilasters and rentable booth positions (market.json).
    exhibits = [
        # Far end wall: equal gaps around the symmetric Starry Night frame.
        ("StarryNight", "Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg", (0,end_y,3.05), 4.5,3.56,(0,0,0),
         ("The Starry Night", "Vincent van Gogh", "1889")),
        ("MonaLisa", "TheMonaLisa.jpg", (-5.68,end_y,3.05), 2.65,3.93,(0,0,0),
         ("Mona Lisa", "Leonardo da Vinci", "1503–1519")),
        ("PissarroGarden", "GardenOfLesMathurinsAtPontoise.jpg", (5.86,end_y,3.05), 4.1,3.15,(0,0,0),
         ("The Garden at Pontoise", "Camille Pissarro", "1877")),
        ("GinevraDeBenci", "Ginevra de ’ Benci.jpg", (-10.22,end_y,3.0), 2.2,2.34,(0,0,0),
         ("Ginevra de' Benci", "Leonardo da Vinci", "c. 1474–1478")),
        ("MadonnaCarnation", "Madonna mit der Nelke.jpg", (10.67,end_y,3.05), 2.4,3.13,(0,0,0),
         ("Madonna of the Carnation", "Leonardo da Vinci", "c. 1478–1480")),
        # Left wall (x = -13.38): one work in the entrance bay, one between the
        # two left booths, two in the central bay, two in the far bay.
        ("BridgeAtMoret", "TheBridgeAtMoret.jpg", (-art_x,-15.93,3.0), 3.4,2.68,(0,0,math.pi/2),
         ("The Bridge at Moret", "Alfred Sisley", "1893")),
        ("LeonardoSelfPortrait", "Self Portrait.jpg", (-art_x,14.18,3.0), 1.9,2.57,(0,0,math.pi/2),
         ("Self Portrait", "Attributed to Leonardo da Vinci", "c. 1505–1510")),
        ("Annunciation", "Annunciation.jpg", (-art_x,-5.78,3.0), 3.6,4.05,(0,0,math.pi/2),
         ("Annunciation", "Leonardo da Vinci", "1472–1476")),
        ("LastSupper", "LastSupper.jpg", (-art_x,4.19,3.0), 5.5,2.75,(0,0,math.pi/2),
         ("The Last Supper", "Leonardo da Vinci", "1495–1498")),
        ("ProphetJoel", "Joel.jpg", (-art_x,17.43,3.0), 2.4,2.82,(0,0,math.pi/2),
         ("The Prophet Joel", "Michelangelo", "c. 1508–1512")),
        ("ProphetJeremiah", "Jeremiah.jpg", (-art_x,9.41,3.05), 2.3,3.2,(0,0,math.pi/2),
         ("The Prophet Jeremiah", "Michelangelo", "c. 1511–1512")),
        # Right wall (x = +13.38): mirrors the left bays and booth clearance.
        ("TitianPortrait", "Portrait of a Man.jpg", (art_x,-15.93,3.05), 2.3,2.56,(0,0,-math.pi/2),
         ("Portrait of a Man", "Titian", "c. 1512")),
        ("BouguereauRest", "Rest.jpg", (art_x,3.58,2.95), 2.55,3.6,(0,0,-math.pi/2),
         ("Rest", "William-Adolphe Bouguereau", "1879")),
        ("LadyErmine", "Lady with an Ermine.jpg", (art_x,8.37,3.0), 2.65,3.8,(0,0,-math.pi/2),
         ("Lady with an Ermine", "Leonardo da Vinci", "1489–1491")),
        ("PortraitMusician", "Portrait of a Musician.jpg", (art_x,-5.725,3.0), 2.85,3.65,(0,0,-math.pi/2),
         ("Portrait of a Musician", "Leonardo da Vinci", "1483–1487")),
        ("BelliniYoungMan", "Portrait of a Young Man.jpg", (art_x,14.225,3.05), 2.2,2.8,(0,0,-math.pi/2),
         ("Portrait of a Young Man", "Giovanni Bellini", "c. 1480")),
        ("TormentOfSaintAnthony", "TheTormentOfSaintAnthony.jpg", (art_x,17.525,3.05), 2.4,3.3,(0,0,-math.pi/2),
         ("The Torment of Saint Anthony", "Michelangelo", "c. 1487–1488")),
        # Entrance wall (y = -19.66): four works retain their source aspect ratios.
        ("BattledoreShuttlecock", "BattledoreShuttlecock.jpg", (-9.6,entrance_y,3.05), 2.15,3.24,(0,0,math.pi),
         ("Battledore and Shuttlecock", "Attribution under review", "Date unverified")),
        ("CastelfrancoMadonna", "Madonna Enthroned with the Child between St. Francis and St. Libera.jpg", (-3.2,entrance_y,3.05), 2.5,3.45,(0,0,math.pi),
         ("Castelfranco Madonna", "Giorgione", "c. 1503–1504")),
        ("AntonyCleopatra", "antony.jpg", (3.2,entrance_y,3.05), 4.35,3.09,(0,0,math.pi),
         ("Antony and Cleopatra", "Lawrence Alma-Tadema", "1883")),
        ("SonjaKnips", "SonjaKnips.jpg", (9.6,entrance_y,3.05), 3.17,3.20,(0,0,math.pi),
         ("Portrait of Sonja Knips", "Gustav Klimt", "1898")),
    ]
    for name, filename, loc, width, height, rot, caption in exhibits:
        # The painting mesh faces local -Y; both texture and its reading podium
        # must rotate out of the wall toward the visitor, not into the masonry.
        front_normal = Vector((math.sin(rot[2]), -math.cos(rot[2]), 0))
        toward_room = Vector((-loc[0], -loc[1], 0))
        if front_normal.dot(toward_room) <= 0:
            raise ValueError(f"{name} artwork/podium faces into the gallery wall")
        artwork(name, filename, loc, width, height, (bronze,dark,gold), rot, caption=caption)
        spot = Vector(loc) + front_normal*3 + Vector((0,0,2.3))
        light(f"{name} warm museum spot", tuple(spot), 160,"FFE3B0",2,loc)
    # Center exhibit focus ring, seating and barrier-free paths.
    for radius in (2.5,2.58,2.64):
        tube("Artilus floor medallion", [(radius*math.cos(i*math.tau/80),radius*math.sin(i*math.tau/80),.045) for i in range(81)], .024, gold)
    for x in (-4,4):
        for y in (1,-9.5):
            box("Walnut gallery bench", (x,y,.59), (1.05,3.4,.18), dark, .08)
            for foot_y in (y-1.2,y+1.2):
                box("Bench limestone foot", (x,foot_y,.29), (.7,.32,.58), ivory, .025)
    # Cast ceiling rose and three-tier crystal chandelier with an inner lantern.
    chandelier_gold = material("Chandelier gilded brass", "B8893A", .22, .88)
    crystal_mat = material("Chandelier faceted crystal", "A8D6FA", .08, metallic=.12, emission=.14)
    core_mat = material("Chandelier inner warm light", "FFD591", .2, emission=4.0)
    flame_mat = material("Chandelier candle flame", "FFC266", .25, emission=2.2)
    teal_enamel = material("Ceiling rose deep teal enamel", "10343B", .4, .3)
    ivory_candle = material("Chandelier ivory candle sleeve", "EADFC5", .45)
    build_chandelier(chandelier_gold, ivory_candle, teal_enamel, crystal_mat, core_mat, flame_mat)
    # Keep the end-wall arch clear of the artwork focal area.
    light("Soft ambient gallery", (0,0,8.9), 3600, "E2F1F1",16, (0,0,0))
    light("Entrance warm bounce", (0,-14.5,5.6), 2100, "FFDCAA",9, (0,-6,3))
    light("Rear art focus", (0,14,7.5), 2200, "E2EEF4",8, (0,19,3))
    light("Central gallery fill", (0,-2,8), 1400, "E2EEF4",12, (0,0,2))
    camera("MuseumHero", (0,-16.8,3.4), (0,8,3.4), 26)
    return OUT/"museum.blend"


def house(name, x, y, w, d, h, mats):
    wall, roof, window, dark = mats
    z = .6
    box(f"{name}_painted_walls", (x,y,z+h/2), (w,d,h), wall, .055)
    verts = [(x-w*.57,y-d*.57,z+h),(x+w*.57,y-d*.57,z+h),(x-w*.57,y+d*.57,z+h),(x+w*.57,y+d*.57,z+h),
             (x,y-d*.57,z+h+d*.45),(x,y+d*.57,z+h+d*.45)]
    mesh_obj(f"{name}_blue_hip_roof", verts, [(0,1,4),(2,5,3),(0,4,5,2),(1,3,5,4)], roof,
             [(0,0),(1,0),(0,1),(1,1),(.5,0),(.5,1)])
    for side in (-1,1):
        for level in range(2):
            box(f"{name}_warm_window", (x+side*w*.24,y-d/2-.024,z+.55+level*.95),(.32,.035,.47),window,.035)
            box(f"{name}_window_cross", (x+side*w*.24,y-d/2-.049,z+.55+level*.95),(.027,.01,.43),dark)
            box(f"{name}_window_cross", (x+side*w*.24,y-d/2-.05,z+.55+level*.95),(.27,.01,.025),dark)
    box(f"{name}_door",(x,y-d/2-.035,z+.45),(.44,.05,.9),dark,.025)


def curved_hill(name, mat, offset=0):
    verts, faces, uvs = [], [], []
    nx, ny = 65, 70
    for j in range(ny+1):
        y = -27 + j*1.2
        for i in range(nx+1):
            x = -42 + i*1.3
            z = -.8 + .028*(y+20) + .85*math.sin(x*.13+y*.08+offset) + .4*math.cos(x*.23-y*.12)
            z += 5.5*math.exp(-((x-22)**2/360+(y-40)**2/240))
            z += 3.2*math.exp(-((x+22)**2/230+(y-40)**2/320))
            verts.append((x,y,z))
            uvs.append((i/5,j/5))
    for j in range(ny):
        for i in range(nx):
            a = j*(nx+1)+i
            faces.append((a,a+1,a+nx+2,a+nx+1))
    ob = mesh_obj(name,verts,faces,mat,uvs)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def build_world():
    sky = painting_texture("NightSky","12324E",["1A4266","236080","325F8C","0D2949"],1800)
    hilltex = painting_texture("RollingHills","426C71",["507D80","345868","76948B","2C5360"],1400)
    walltex = painting_texture("OchreWalls","B6A17E",["C6B791","9F8667","D0B58C"],1100)
    rooftex = painting_texture("Roofs","2D4D76",["4B6F95","203655","467AA0"],1000)
    cypresstex = painting_texture("Cypress","142E30",["1A4440","2A5950","355B4C","213834"],1300)
    groundtex = painting_texture("VillageGround","727D72",["61736D","849382","4F6967"],1400)
    sky_mat = material("Deep expressive night", "234D77",.9,texture=sky)
    sky_crop = OUT / "textures" / "StarrySkyCrop.png"
    hills_mat = material("Rolling painted terrain", "476F74",.92,texture=hilltex)
    wall_mat = material("Earthen ochre brushwork", "C6B38D",.85,texture=walltex)
    roof_mat = material("Blue brush-stroke roofs", "33577E",.75,texture=rooftex)
    cypress_mat = material("Impasto cypress", "193E36",.85,texture=cypresstex)
    ground_mat = material("Painted village floor", "69796E",.85,texture=groundtex)
    blue = material("Cerulean brush gestures", "2D6D93",.72,emission=.05)
    lightblue = material("Silver-blue brush gestures", "6C9DB3",.72,emission=.06)
    yellow = material("Cadmium stars and lamplight", "F4CA62",.38,emission=2.4)
    warm = material("Warm lit windows", "FFCE70",.35,emission=1.8)
    dark = material("Deep painted shadows", "152F3B",.8)
    # The source painting is shown beside the scene in the user interface;
    # this backdrop reuses its actual upper-sky brushwork, not a fabricated frame.
    cyclorama_mat = material("Original brushwork sky cyclorama", "315B7A",.88,texture=sky_crop)
    mesh_obj("Original painted sky", [(-60,45,-5),(60,45,-5),(60,45,46),(-60,45,46)], [(0,1,2,3)], cyclorama_mat,
             [(0,0),(1,0),(1,1),(0,1)])
    curved_hill("Expanded painted landscape",hills_mat)
    box("Painted village floor",(0,8,-1.3),(84,84,.2),ground_mat)
    # A winding, paint-textured path continues behind the original frame boundary.
    verts,faces,uvs=[],[],[]
    for i in range(90):
        y=-22+i*.83
        cx=4.4*math.sin(y*.071)+2
        width=2.5+.4*math.sin(i*.3)
        for side in (-1,1):
            verts.append((cx+side*width,y,.46))
            uvs.append(((side+1)/2,i/4))
        if i:
            a=2*i
            faces.append((a-2,a-1,a+1,a))
    mesh_obj("A road beyond the painting",verts,faces,wall_mat,uvs)
    # Central village and the larger explorable world beyond it.
    houses=[(-7,1,3.2,3.0,3.0),(-1,3,3.4,3.4,3.5),(6,6,3.1,3.2,3.1),
            (11,12,3.7,3.1,3.4),(-10,11,3.2,3.3,3.0),(-16,17,3.8,3.4,3.3),
            (1,18,3.4,3.3,3.2),(18,24,4.2,3.8,4.0),(-7,26,3.5,3.2,3.6),
            (8,30,4.0,3.5,3.8),(24,34,4.1,3.8,4.0),(-19,33,3.8,3.4,3.5)]
    for i,(x,y,w,d,h) in enumerate(houses):
        house(f"Village_{i:02d}",x,y,w,d,h,(wall_mat,roof_mat,warm,dark))
    house("SaintRemyChurch",1,11,3.2,5,6.1,(wall_mat,roof_mat,warm,dark))
    churchtower = bpy.data.objects.get("SaintRemyChurch_painted_walls")
    churchtower.scale.x *= .65
    box("Church tower",(1,11,7),(1.5,1.7,6.2),wall_mat,.035)
    bpy.ops.mesh.primitive_cone_add(vertices=4,radius1=1.4,radius2=0,depth=4.5,location=(1,11,12),rotation=(0,0,math.pi/4))
    steeple=bpy.context.object
    steeple.name="Church blue steeple"
    steeple.data.materials.append(roof_mat)
    sphere("Church star-cross finial",(1,11,14.55),(.1,.1,.3),yellow)
    # Flame-shaped cypress, built from tapering three-dimensional brush forms.
    tube("CypressMain", [(-9,-1,0,1.1),(-9.4,-.4,3,1.15),(-8.4,-.1,6,1.0),(-9.1,.3,9,.72),(-7.9,.4,12,.4),(-8.4,.6,14.7,.03)],1.0,cypress_mat)
    for i in range(15):
        z = 2.7+i*.67
        side = -1 if i%2 else 1
        reach = 3.4*(1-i/19)
        tube(f"CypressBrush_{i:02d}", [(-9,0,z,.65),(-9+side*reach*.7,-.1,z+1,.38),(-9+side*reach,.4,z+1.7,.12),(-9+side*reach*.8,.6,z+2.5,.015)],.66,cypress_mat)
    tube("CypressCompanion", [(-11,3,0,.65),(-12,3.6,4,.7),(-10.9,4.0,7,.42),(-11.3,4.6,10,.03)],.65,cypress_mat)
    # Sculpted impasto gestures give the moving world actual painted volume.
    for idx,(cx,cz,radius,turns) in enumerate(((-5,23,6.4,1.7),(19,24,4.1,1.55))):
        for stroke in range(2):
            coords=[]
            for i in range(130):
                t=i/129
                a=t*math.tau*turns+stroke*.1
                r=radius*(.25+.75*t)+stroke*.18
                coords.append((cx+r*math.cos(a),29+stroke*.22,cz+.52*r*math.sin(a)))
            tube(f"SkySpiral_{idx}_{stroke}",coords,.11 if stroke else .16,blue if stroke%2 else lightblue)
    for i in range(11):
        x = -25 + i*5.1
        z = 21.4 + 2.8*math.sin(i*1.7)
        y = 30 + math.cos(i)*1.4
        sphere(f"Star_{i:02d}",(x,y,z),(.48,.28,.48),yellow)
        for j in range(3):
            r=.7+j*.28
            tube(f"StarHalo_{i:02d}_{j}",[(x+r*math.cos(t*math.tau/40),y,z+r*math.sin(t*math.tau/40)) for t in range(41)],.035,lightblue)
    sphere("Quiet painted moon",(24,35,27),(1.15,.24,1.15),yellow)
    # Distant visual brush-strokes are scene geometry, not a static backdrop video.
    for i in range(32):
        x=-35+(i%8)*9.1
        z=15+(i//8)*1.35
        tube(f"HorizonDash_{i:02d}",[(x,36,z),(x+3.8,36,z+.5),(x+6.2,36,z+.35)],.095,lightblue if i%3 else blue)
    lantern = material("Tiny path lanterns","FBC879",.4,emission=2.5)
    for i in range(14):
        y=-14+i*4
        x=4.4*math.sin(y*.071)+5
        cylinder(f"LanternPost_{i}",(x,y,1.4),.045,2.7,dark,12)
        sphere(f"LanternGlow_{i}",(x,y,2.9),(.16,.16,.23),lantern)
    light("Moonlit blue world",(0,13,24),4200,"8EBCF0",12,(0,7,2))
    light("Village warm fill",(0,-10,12),2700,"FFBD7C",12,(0,12,4))
    light("Expanded world rim",(22,25,18),3000,"9FCDE0",12,(0,18,5))
    world_camera = camera("StarryWorldCamera",(18,-27,12),(0,13,9),34)
    for frame,loc,target in (
        (1,(18,-27,12),(0,13,9)),
        (48,(8,-22,10),(-3,14,11)),
        (96,(-7,-16,10),(-5,15,12)),
    ):
        world_camera.location=loc
        world_camera.rotation_euler=(Vector(target)-world_camera.location).to_track_quat("-Z","Y").to_euler()
        world_camera.keyframe_insert(data_path="location",frame=frame)
        world_camera.keyframe_insert(data_path="rotation_euler",frame=frame)
    scene.frame_end=args.frames
    scene.frame_set(1)
    return OUT/"starry-world.blend"


blend_path = build_gallery() if args.mode == "gallery" else build_world()
# Text and curves must become meshes before saving/exporting the portable GLB.
for ob in list(scene.objects):
    if ob.type not in {"FONT", "CURVE"}:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
bpy.ops.object.select_all(action="DESELECT")
for ob in list(scene.objects):
    if ob.type == "MESH":
        ob.select_set(True)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/blend_path.name))
bpy.ops.export_scene.gltf(
    filepath=str(OUT/(args.mode+".glb")), export_format="GLB", use_selection=True,
    export_apply=True, export_cameras=False, export_lights=False, export_animations=False,
    export_extras=True,
)
scene.render.resolution_x = 960 if args.quick else 1600
scene.render.resolution_y = 540 if args.quick else 900
if args.mode == "gallery":
    scene.camera=bpy.data.objects["MuseumHero"]
else:
    scene.frame_set(1)
scene.render.filepath=str(OUT/(args.mode+"-poster.png"))
bpy.ops.render.render(write_still=True)
if args.mode == "world":
    for frame,label in ((1,"village"),(48,"sky"),(96,"expanded")):
        scene.frame_set(frame)
        scene.render.filepath=str(OUT/f"world-{label}.png")
        bpy.ops.render.render(write_still=True)
if args.animate and args.mode == "world":
    frames = OUT / "animation-frames"
    frames.mkdir(exist_ok=True)
    scene.render.resolution_x=960
    scene.render.resolution_y=540
    scene.render.image_settings.color_mode="RGB"
    for frame in range(1,args.frames+1):
        scene.frame_set(frame)
        scene.render.filepath=str(frames/f"frame_{frame:04d}.png")
        bpy.ops.render.render(write_still=True)
print(f"ARTILUS_ASSET_COMPLETE {blend_path}",flush=True)
