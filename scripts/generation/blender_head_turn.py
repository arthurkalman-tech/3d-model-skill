"""A generated bust that turns its head: retopology (optional), a neck and head skeleton placed from the mesh's own
width profile, weights, a turn, clay frames. A bounded test of whether a generated character can deform.

    blender -b --factory-startup --python blender_head_turn.py -- model.glb out_dir/ [--retopo 20000] \
        [--voxel 0.003] [--weights auto|profile] [--angle 40] [--frames 30]

- `--retopo N`: QuadriFlow remesh to about N faces before rigging (Blender's own, MIT). Generated meshes have small
  holes and intersections, which QuadriFlow does not repair: the script reports failure instead of hiding it.
- The neck is found as the narrowest horizontal slice between the shoulders and the head (width profile along Z).
- `--weights auto`: Blender's bone-heat weights; `profile`: weights by height, a smooth ramp across the neck (no
  solver, never fails, but the whole head turns as one block).
- Renders: clay at 0, half and full angle from the front and three-quarters, then `--frames` consecutive frames of
  the turn (ease in and out) from three-quarters, for the 30-frame check. Writes `head-turn.json` with what worked.
"""
import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
glb, out = argv[:2]
opt = {'retopo': '0', 'weights': 'auto', 'angle': '40', 'frames': '30', 'voxel': '0'}
i = 2
while i < len(argv):
    opt[argv[i][2:]] = argv[i + 1]
    i += 2
os.makedirs(out, exist_ok=True)
report = {'model': glb}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms:
    o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1:
    bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bm = bmesh.new()
bm.from_mesh(body.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5 * max(body.dimensions))
bm.to_mesh(body.data)
bm.free()
report['faces_in'] = len(body.data.polygons)

if int(opt['retopo']):
    t0 = time.time()
    # (QuadriFlow cancelled at once on the raw generated mesh: it needs a manifold one. A voxel remesh first makes it
    # manifold; it drops the UVs, so the texture must then be baked from the original)
    if float(opt.get('voxel', 0)):
        body.data.remesh_voxel_size = max(body.dimensions) * float(opt['voxel'])
        bpy.ops.object.voxel_remesh()
        report['voxel'] = {'faces': len(body.data.polygons), 'seconds': round(time.time() - t0, 1)}
        print('VOXEL', report['voxel'], flush=True)
    try:
        r = bpy.ops.object.quadriflow_remesh(target_faces=int(opt['retopo']), use_preserve_sharp=False,
                                             use_preserve_boundary=False, use_mesh_symmetry=False, seed=0)
        report['retopo'] = {'result': list(r), 'faces': len(body.data.polygons), 'seconds': round(time.time() - t0, 1)}
    except Exception as e:  # noqa: BLE001
        report['retopo'] = {'error': str(e), 'seconds': round(time.time() - t0, 1)}
    print('RETOPO', report['retopo'], flush=True)

# width profile along Z: the neck is the narrowest slice between 30 % and 75 % of the height
co = [v.co.copy() for v in body.data.vertices]
zmin, zmax = min(c.z for c in co), max(c.z for c in co)
H = zmax - zmin
N = 60
width = []
for k in range(N):
    z0, z1 = zmin + H * k / N, zmin + H * (k + 1) / N
    xs = [c.x for c in co if z0 <= c.z < z1]
    width.append((max(xs) - min(xs)) if xs else 0)
lo_k, hi_k = int(0.30 * N), int(0.75 * N)
neck_k = min(range(lo_k, hi_k), key=lambda k: width[k])
neck_z = zmin + H * (neck_k + 0.5) / N
sl = [c for c in co if abs(c.z - neck_z) < H / N]
cx = sum(c.x for c in sl) / len(sl)
cy = sum(c.y for c in sl) / len(sl)
report['neck_height_share'] = round((neck_z - zmin) / H, 3)
print('NECK at', report['neck_height_share'], 'of the height', flush=True)

arm = bpy.data.armatures.new('rig')
rig = bpy.data.objects.new('rig', arm)
bpy.context.scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
neck = arm.edit_bones.new('neck')
neck.head = (cx, cy, neck_z - 0.10 * H)
neck.tail = (cx, cy, neck_z + 0.06 * H)
head = arm.edit_bones.new('head')
head.head = neck.tail
head.tail = (cx, cy, zmax)
head.parent = neck
bpy.ops.object.mode_set(mode='OBJECT')

t0 = time.time()
if opt['weights'] == 'auto':
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    vg = {g.name: g.index for g in body.vertex_groups}
    zero = sum(1 for v in body.data.vertices if not v.groups)
    # bone heat leaves loose pieces (an eyebrow wire, an ear stud: separate islands) without weight, and they stay
    # behind when the head turns (196 vertices on the test bust). They take their nearest weighted vertex's weights.
    if zero:
        from mathutils.kdtree import KDTree
        wv = [v for v in body.data.vertices if v.groups]
        kd = KDTree(len(wv))
        for j, v in enumerate(wv):
            kd.insert(v.co, j)
        kd.balance()
        names = {g.index: g.name for g in body.vertex_groups}
        for v in [v for v in body.data.vertices if not v.groups]:
            _, j, _ = kd.find(v.co)
            for g in wv[j].groups:
                body.vertex_groups[names[g.group]].add([v.index], g.weight, 'REPLACE')
    report['weights'] = {'mode': 'auto', 'groups': list(vg), 'vertices_without_weight': zero,
                         'seconds': round(time.time() - t0, 1)}
else:
    mod = body.modifiers.new('rig', 'ARMATURE')
    mod.object = rig
    body.parent = rig
    gh, gn = body.vertex_groups.new(name='head'), body.vertex_groups.new(name='neck')
    a, b = neck_z - 0.06 * H, neck_z + 0.08 * H
    for v in body.data.vertices:
        t = min(max((v.co.z - a) / (b - a), 0), 1)
        t = t * t * (3 - 2 * t)
        gh.add([v.index], t, 'REPLACE')
        gn.add([v.index], 1 - t, 'REPLACE')
    report['weights'] = {'mode': 'profile', 'seconds': round(time.time() - t0, 1)}
print('WEIGHTS', report['weights'], flush=True)

# a turn: the head bone rotates about the vertical, the neck takes a third of it
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'STUDIO'
sc.display.shading.color_type = 'SINGLE'
sc.display.shading.single_color = (0.7, 0.7, 0.7)
sc.display.shading.show_cavity = True
sc.render.resolution_x = sc.render.resolution_y = 640
sc.world = bpy.data.worlds.new('w')
sc.world.color = (0.12, 0.12, 0.12)
C = Vector((cx, cy, zmin + 0.62 * H))
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 85
dist = H / 0.85 / 2 / math.tan(math.atan(18 / 85))
pb = rig.pose.bones
A = math.radians(float(opt['angle']))


def pose(f):
    pb['head'].rotation_mode = 'XYZ'
    pb['neck'].rotation_mode = 'XYZ'
    pb['head'].rotation_euler = (0, 2 * A * f / 3, 0)     # (bone Y points up the neck: the turn is about Y)
    pb['neck'].rotation_euler = (0, A * f / 3, 0)
    bpy.context.view_layer.update()


def shoot(name, view):
    d = {'front': Vector((0, -1, 0.05)), 'tq': Vector((0.6, -0.8, 0.12))}[view].normalized()
    cam.location = C + d * dist
    cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(os.path.abspath(out), name)
    bpy.ops.render.render(write_still=True)


for f in (0, 0.5, 1):
    pose(f)
    for v in ('front', 'tq'):
        shoot(f'pose-{v}-{int(f * 100):03d}.png', v)
n = int(opt['frames'])
for k in range(n):
    x = k / (n - 1)
    pose(-math.cos(math.pi * x) / 2 + 0.5)
    shoot(f'frame-{k:03d}.png', 'tq')
json.dump(report, open(os.path.join(out, 'head-turn.json'), 'w'), indent=1)
print('HEAD_TURN', json.dumps(report), flush=True)
