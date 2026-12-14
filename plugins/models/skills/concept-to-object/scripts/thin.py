"""Make light copies of heavy still models for the web, and refuse any copy that has cracks.

Run it once, at the end, when every model is approved:
  blender --background --factory-startup --python thin.py -- IN.glb OUT.glb TRIANGLES [--size-cm N] [--picture 2048] [--open-ok]
  blender --background --factory-startup --python thin.py -- --batch JOBS.json

JOBS.json is a list of {"in", "out", "triangles", "size_cm", "picture", "open_ok"}; the last three are optional, and
paths are relative to the JSON file.

  size_cm   the model's largest side in the scene. With it, the script prints in mm how far the surface moved.
  picture   the largest side of each texture, in px.
  open_ok   the model has an opening on purpose (a cut foot that stands in another part). Then the copy may have as many
            open edges as the joined original, and no more.

A .glb stores the surface split along its texture seams. Thinning a split surface pulls the two sides of a seam apart into
hairline cracks. So the script joins the points along the seams first. Then it reads the written file back, joins it the
same way and counts the open edges (edges with a face on one side only). Open edges fail the copy, and OUT is not written.

Exit 0: every copy is written. Exit 1: at least one copy failed. Exit 2: wrong use. Exit 3: not inside Blender.
"""
import argparse
import json
import os
import sys
import traceback
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils.bvhtree import BVHTree
except ImportError:
    print("run this inside Blender: blender --background --python thin.py -- IN.glb OUT.glb TRIANGLES")
    sys.exit(3)

JOIN = 1e-6      # points closer than this share of the model's largest side are one point
SAMPLES = 50000  # points of the original that measure how far the surface moved


class Refused(Exception):
    pass


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not obs:
        raise Refused("the file holds no mesh")
    return obs


def side(obs):
    """The model's largest side, in the file's own units."""
    pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
    return max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))


def join(mesh, dist):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(mesh)
    bm.free()


def open_edges(meshes, dist):
    """Edges with a face on one side only, once the points along the texture seams are joined."""
    n = 0
    for me in meshes:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
        n += sum(e.is_boundary for e in bm.edges)
        bm.free()
    return n


def meshes_of(obs):
    """Each mesh once, with one object that uses it."""
    return {o.data.name: o for o in reversed(obs)}


def scale(o):
    return max(abs(s) for s in o.matrix_world.to_scale()) or 1


def thin(job):
    src, out, want = Path(job["in"]), Path(job["out"]), int(job["triangles"])
    if src.resolve() == out.resolve():
        raise Refused("OUT is IN: the original must stay")
    if want < 4:
        raise Refused("TRIANGLES must be 4 or more")
    obs = load(src)
    if any(o.type == "ARMATURE" for o in bpy.context.scene.objects) or any(o.data.shape_keys for o in obs):
        raise Refused("the model has bones or shape keys; this script is for still models")
    size = side(obs)
    first = meshes_of(obs)
    before = sum(len(o.data.polygons) for o in first.values())
    share, moved, was_open = want / before, 0, 0
    for o in first.values():
        full = o.data.copy()  # still split, with its own shading
        dist = JOIN * size / scale(o)
        was_open += open_edges([full], dist)
        join(o.data, dist)
        if share < 1:
            whole = BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons])
            keeper = bpy.data.objects.new("full", full)
            keeper.matrix_world = o.matrix_world
            bpy.context.scene.collection.objects.link(keeper)
            m = o.modifiers.new("thin", "DECIMATE")
            m.ratio, m.use_collapse_triangulate = share, True
            m = o.modifiers.new("shade", "DATA_TRANSFER")  # the light surface keeps the original's shading
            m.object, m.use_loop_data, m.data_types_loops, m.loop_mapping = keeper, True, {"CUSTOM_NORMAL"}, "POLYINTERP_NEAREST"
            dg = bpy.context.evaluated_depsgraph_get()
            light = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            o.modifiers.clear()
            bpy.data.objects.remove(keeper)
            tree = BVHTree.FromPolygons([v.co for v in light.vertices], [p.vertices for p in light.polygons])
            step = max(1, len(full.vertices) // SAMPLES)
            far = [tree.find_nearest(full.vertices[i].co)[3] for i in range(0, len(full.vertices), step)]
            far += [whole.find_nearest(p.center)[3] for p in light.polygons]
            moved = max(moved, max(far) * scale(o))
            old = o.data
            for user in [u for u in obs if u.data == old]:
                user.data = light
    picture = int(job.get("picture") or 2048)
    for im in bpy.data.images:
        if max(im.size) > picture:
            k = picture / max(im.size)
            im.scale(max(1, round(im.size[0] * k)), max(1, round(im.size[1] * k)))
    see_through = any(n.type == "BSDF_PRINCIPLED" and n.inputs["Alpha"].is_linked for m in bpy.data.materials if m.use_nodes for n in m.node_tree.nodes)
    out.parent.mkdir(parents=True, exist_ok=True)
    trial = out.with_name(out.stem + ".trial.glb")
    try:
        bpy.ops.export_scene.gltf(filepath=str(trial), export_apply=True, export_image_format="AUTO" if see_through else "JPEG", export_jpeg_quality=88)
        # The check reads the written file, not the mesh in memory.
        obs = load(trial)
        first = meshes_of(obs)
        after = sum(len(o.data.polygons) for o in first.values())
        left = sum(open_edges([o.data], JOIN * 2 * size / scale(o)) for o in first.values())
        print(f"THIN {src.name}: {before} -> {after} triangles, {src.stat().st_size / 1e6:.1f} -> {trial.stat().st_size / 1e6:.1f} MB")
        line = f"THIN {src.name}: the surface moved at most {moved / size:.3%} of the largest side"
        print(line + (f", {moved / size * float(job['size_cm']) * 10:.2f} mm" if job.get("size_cm") else ""))
        print(f"THIN {src.name}: open edges {was_open} in the original, {left} in the copy")
        allowed = was_open if job.get("open_ok") else 0
        if left > allowed:
            why = "the original is open too: close it, or use open_ok when the opening is on purpose" if was_open else "thinning made cracks"
            raise Refused(f"{left} open edges, {allowed} allowed ({why})")
        os.replace(trial, out)
    finally:
        trial.unlink(missing_ok=True)
    print(f"THIN {src.name}: ok, wrote {out}")


def jobs(argv):
    p = argparse.ArgumentParser(prog="thin.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*", metavar="IN.glb OUT.glb TRIANGLES")
    p.add_argument("--batch", type=Path)
    p.add_argument("--size-cm", type=float)
    p.add_argument("--picture", type=int)
    p.add_argument("--open-ok", action="store_true")
    o = p.parse_args(argv)
    if bool(o.batch) == bool(o.files) or (o.files and len(o.files) != 3):
        p.error("give IN.glb OUT.glb TRIANGLES, or --batch JOBS.json")
    if not o.batch:
        return [{"in": o.files[0], "out": o.files[1], "triangles": o.files[2], "size_cm": o.size_cm, "picture": o.picture, "open_ok": o.open_ok}]
    home = o.batch.resolve().parent
    return [{**j, "in": home / j["in"], "out": home / j["out"]} for j in json.loads(o.batch.read_text())]


def main():
    failed = 0
    todo = jobs(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    for job in todo:
        try:
            thin(job)
        except Refused as e:
            failed += 1
            print(f"THIN {Path(job['in']).name}: FAILED, nothing written: {e}")
        except Exception:
            failed += 1
            traceback.print_exc()
            print(f"THIN {Path(job['in']).name}: FAILED, nothing written: the script broke, see above")
    print(f"THIN {len(todo) - failed} of {len(todo)} copies written")
    sys.stdout.flush()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
