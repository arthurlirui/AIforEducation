from pathlib import Path
import sys
import bpy
from mathutils import Vector

path = Path(sys.argv[sys.argv.index('--') + 1])
bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
scene = bpy.context.scene
camera = scene.camera
print('CAMERA WORLD', camera.matrix_world)
for obj in scene.objects:
    if obj.type == 'MESH' and obj.get('canvas3d_object_id') == 3:
        print('OBJ', obj.name, 'vertices', [tuple(v.co) for v in obj.data.vertices])
        for p in obj.data.polygons:
            print('LOCAL NORMAL', tuple(p.normal))
            world = obj.matrix_world.to_3x3() @ p.normal
            camera_world = camera.matrix_world.to_3x3()
            camera_basis = camera_world.transposed()
            print('CAMERA BASIS', camera_world)
            print('CAMERA BASIS Z', camera_world.inverted().to_3x3() @ world)
            print('C2W WORLD NORMAL', world)
    print('OBJECT', obj.name, obj.location)
