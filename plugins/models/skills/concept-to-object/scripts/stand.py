"""Write a copy of a model that stands on the floor, centred, at its real size. The original is not changed.

usage: blender --background --factory-startup --python stand.py -- IN.glb OUT.glb [--width-cm N]

Width is the model's size from left to right, seen from the front. Exit 0 when the copy is written, 2 on wrong use.
"""
import argparse
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Matrix
except ImportError:
    print("run this inside Blender: blender --background --python stand.py -- IN.glb OUT.glb [--width-cm N]")
    sys.exit(3)

p = argparse.ArgumentParser(prog="stand.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("src", type=Path)
p.add_argument("out", type=Path)
p.add_argument("--width-cm", type=float)
o = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
if o.src.resolve() == o.out.resolve():
    p.error("OUT is IN: the original must stay")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(o.src))
pts = [ob.matrix_world @ v.co for ob in bpy.context.scene.objects if ob.type == "MESH" for v in ob.data.vertices]
if not pts:
    p.error("the file holds no mesh")
lo, hi = [min(q[i] for q in pts) for i in range(3)], [max(q[i] for q in pts) for i in range(3)]
k = o.width_cm / 100 / (hi[0] - lo[0]) if o.width_cm else 1
move = Matrix.Scale(k, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
for ob in [ob for ob in bpy.context.scene.objects if not ob.parent]:
    ob.matrix_world = move @ ob.matrix_world
bpy.context.view_layer.update()
# Put the move and the size into the points, so the model's own zero point is on the floor under its middle.
parts = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for ob in parts:
    ob.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.make_single_user(object=True, obdata=True)
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.export_scene.gltf(filepath=str(o.out))
print("STAND " + " x ".join(f"{(hi[i] - lo[i]) * k * 100:.1f}" for i in range(3)) + f" cm (wide, deep, tall), wrote {o.out}")
