"""Moving parts from a generated model, without cutting: its pieces that were already separate (pendants, loose
leaves, horns), each with a pivot where it meets the body.

    blender -b --factory-startup --python blender_split_parts.py -- model.glb out_dir/ [--min-verts 400] [--board] \
        [--open 25]      (--open: a check render with every part turned that many degrees about its pivot)

A generated GLB is split along its UV seams (thousands of islands, one per texture chart): the vertices are welded
first (by position), and what is still separate then is a real piece. The largest piece is the body; every other
piece of at least `--min-verts` vertices becomes `part-NN` (largest first), the smaller ones go back to the body.
Each part's origin is set to its pivot: the point of the part closest to the body (where a pendant hangs, where a
leaf is attached). Writes `out_dir/parts.glb` (body and parts as separate nodes, same material and UVs), `parts.json`
(for each part: vertex count, size, pivot, the direction from pivot to the part's centre) and, with `--board`,
`parts-board.png` (front view, one colour per part, numbered).

On the test models: the leaf mask had 53 pieces after welding (one body, two large leaves, seven pendants), the bust
10 (the body and small ear pieces), the creature head 15 (the body and the hanging charms). Pieces that TRELLIS
fused into the body (a jaw, a visor) are not found this way: they need a cut (see `references/generation.md`).
"""
import json
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index('--') + 1:]
glb, out = argv[:2]
min_verts = int(argv[argv.index('--min-verts') + 1]) if '--min-verts' in argv else 400
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
src = [o for o in bpy.context.scene.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in src:
    o.select_set(True)
bpy.context.view_layer.objects.active = src[0]
if len(src) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# weld the UV seams, keeping the UVs (merging vertices keeps each face corner's own UV)
bm = bmesh.new()
bm.from_mesh(obj.data)
size = max(obj.dimensions)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5 * size)
bm.to_mesh(obj.data)
bm.free()
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.separate(type='LOOSE')
bpy.ops.object.mode_set(mode='OBJECT')
pieces = sorted([o for o in bpy.context.scene.objects if o.type == 'MESH'], key=lambda o: -len(o.data.vertices))
body, rest = pieces[0], pieces[1:]
small = [o for o in rest if len(o.data.vertices) < min_verts]
parts = [o for o in rest if len(o.data.vertices) >= min_verts]
if small:
    bpy.ops.object.select_all(action='DESELECT')
    for o in small + [body]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
body.name = 'body'

kd = KDTree(len(body.data.vertices))
for i, v in enumerate(body.data.vertices):
    kd.insert(body.matrix_world @ v.co, i)
kd.balance()
info = []
for k, p in enumerate(parts):
    p.name = f'part-{k:02d}'
    best, pivot = 1e9, None
    for v in p.data.vertices:
        w = p.matrix_world @ v.co
        _, _, d = kd.find(w)
        if d < best:
            best, pivot = d, w.copy()
    centre = sum((p.matrix_world @ v.co for v in p.data.vertices), Vector()) / len(p.data.vertices)
    # origin at the pivot
    bpy.context.scene.cursor.location = pivot
    bpy.ops.object.select_all(action='DESELECT')
    p.select_set(True)
    bpy.context.view_layer.objects.active = p
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    lo = Vector((1e9,) * 3)
    hi = -lo
    for v in p.data.vertices:
        w = p.matrix_world @ v.co
        lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    info.append({'name': p.name, 'verts': len(p.data.vertices), 'size': round((hi - lo).length, 4),
                 'pivot': [round(x, 5) for x in pivot], 'gap_to_body': round(best, 5),
                 'hang': [round(x, 4) for x in (centre - pivot).normalized()]})
    print(f'PART {p.name}: {len(p.data.vertices)} verts, size {(hi - lo).length:.3f}, gap {best:.4f}', flush=True)
json.dump({'body_verts': len(body.data.vertices), 'parts': info,
           'note': 'Blender coordinates (Z up); glTF/three.js: (x, z, -y)'},
          open(os.path.join(out, 'parts.json'), 'w'), indent=1)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'parts.glb'), export_format='GLB', use_selection=False)
print('PARTS', len(parts), 'body', len(body.data.vertices), 'verts', flush=True)

if '--board' in argv:
    PAL = [(0.9, 0.25, 0.25), (0.25, 0.8, 0.35), (0.3, 0.5, 1.0), (1.0, 0.8, 0.15), (0.8, 0.3, 0.9), (0.15, 0.85, 0.9),
           (1.0, 0.55, 0.1), (0.6, 0.9, 0.3), (0.9, 0.5, 0.7), (0.5, 0.4, 1.0)]
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'
    # (OBJECT and MATERIAL colour types left the parts grey in a headless render; RANDOM works)
    sc.display.shading.color_type = 'RANDOM'
    lo = Vector((1e9,) * 3)
    hi = -lo
    for o in [body] + parts:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    C, R = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 2.1 * R
    sc.render.resolution_x = sc.render.resolution_y = 700
    sc.world = bpy.data.worlds.new('w')
    sc.world.color = (0.1, 0.1, 0.1)
    # front with everything, front with the parts alone, and three-quarters with every part opened by `--open` degrees
    # around its pivot (outwards, away from the body's centre): what an opening would reveal
    import math
    ang = math.radians(float(argv[argv.index('--open') + 1]) if '--open' in argv else 15.0)
    shots = [('front', Vector((0, -1, 0.05)), False, 0.0), ('parts', Vector((0, -1, 0.05)), True, 0.0),
             ('open-front', Vector((0, -1, 0.05)), False, ang), ('open-34', Vector((0.6, -0.8, 0.15)), False, ang)]
    base = {p.name: p.matrix_world.copy() for p in parts}
    for v, d, alone, a in shots:
        body.hide_render = alone
        for p in parts:
            p.matrix_world = base[p.name]
            if a:
                piv = p.matrix_world.translation.copy()
                out_dir = (piv - C)
                out_dir.y = 0
                axis = out_dir.cross(Vector((0, -1, 0))).normalized() if out_dir.length > 1e-6 else Vector((1, 0, 0))
                from mathutils import Matrix
                rot = Matrix.Translation(piv) @ Matrix.Rotation(-a, 4, axis) @ Matrix.Translation(-piv)
                p.matrix_world = rot @ base[p.name]
        cam.location = C + d.normalized() * 4 * R
        cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(os.path.abspath(out), f'parts-board-{v}.png')
        bpy.ops.render.render(write_still=True)
    body.hide_render = False
    print('BOARD', out, flush=True)
