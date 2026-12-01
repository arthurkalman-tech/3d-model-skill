"""Find the camera of the concept image on the generated model: the view whose silhouette matches the concept's.

    blender -b --factory-startup --python blender_concept_camera.py -- model.glb concept-rgba.png out_dir/ \
        [--project 2048] [--exclude-eyes eyes-plan.json]

`--project N` also projects the concept's pixels into an N x N texture (`albedo-proj.png`) on the faces the concept
saw; `--exclude-eyes` leaves the plan's eyes out of it (they are rebuilt as domes, see blender_eyes.py).

An image-to-3D model turns its subject to a canonical front: the concept's three-quarter view is lost. This renders
the model's silhouette (orthographic, flat) over a grid of yaw and pitch, fits each to the concept's alpha (same
bounding box), keeps the best overlap (IoU), refines around it, and writes `camera.json` (yaw, pitch in degrees, the
orthographic scale and offset that put the model on the concept's pixels) and `camera-check.png` (the concept with
the model's silhouette outline). With the camera known, the concept's own pixels can be projected onto the model.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
glb, concept, out = argv[:3]
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
lo = Vector((1e9,) * 3)
hi = -lo
for o in ms:
    for c in o.bound_box:
        p = o.matrix_world @ Vector(c)
        lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
C, R = (lo + hi) / 2, (hi - lo).length / 2

ci = bpy.data.images.load(os.path.abspath(concept))
CW, CH = ci.size
ca = np.array(ci.pixels[:], np.float32).reshape(CH, CW, 4)[::-1, :, 3] > 0.5     # rows from the top


def bbox(m):
    ys, xs = np.nonzero(m)
    return xs.min(), ys.min(), xs.max(), ys.max()


N = 160                     # silhouettes compared at 160 x 160, each fitted into the concept's bounding box
cb = bbox(ca)
cm = np.array(bpy.data.images.load(os.path.abspath(concept)).pixels[:], np.float32)  # (kept for the check image)


def norm_mask(m):
    x0, y0, x1, y1 = bbox(m)
    crop = m[y0:y1 + 1, x0:x1 + 1].astype(np.float32)
    s = max(crop.shape)
    pad = np.zeros((s, s), np.float32)
    oy, ox = (s - crop.shape[0]) // 2, (s - crop.shape[1]) // 2
    pad[oy:oy + crop.shape[0], ox:ox + crop.shape[1]] = crop
    idx = (np.arange(N) + 0.5) * s / N
    return pad[idx.astype(int)][:, idx.astype(int)] > 0.5, (x0, y0, x1, y1)


cn, _ = norm_mask(ca)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'FLAT'
sc.display.shading.color_type = 'SINGLE'
sc.display.shading.single_color = (1, 1, 1)
sc.render.film_transparent = True
sc.render.image_settings.color_mode = 'RGBA'
sc.render.resolution_x = sc.render.resolution_y = 320
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 2.2 * R
tmp = os.path.join(os.path.abspath(out), '_sil.png')


def silhouette(yaw, pitch):
    # yaw 0: the canonical front (camera on -Y looking +Y); positive yaw turns the camera to the model's left
    d = Vector((math.sin(math.radians(yaw)) * math.cos(math.radians(pitch)), -math.cos(math.radians(yaw)) * math.cos(math.radians(pitch)),
                math.sin(math.radians(pitch))))
    cam.location = C + d * 4 * R
    cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(tmp)
    a = np.array(im.pixels[:], np.float32).reshape(320, 320, 4)[::-1, :, 3] > 0.5
    bpy.data.images.remove(im)
    return a


def score(yaw, pitch):
    m = silhouette(yaw, pitch)
    if not m.any():
        return 0.0
    mn, _ = norm_mask(m)
    return float((mn & cn).sum() / max((mn | cn).sum(), 1))


best = (-1, 0, 0)
# the whole turn: a full-body animal comes out of image-to-3D side-on (a salamander seen three-quarter-front in its
# concept faced +X on the model), so its concept camera can be past 90 degrees from the canonical front. But a
# silhouette seen from behind is the mirror of the front one: on a nearly symmetric head the back view tied and won
# (a dragon-turtle at 167 degrees, its concept projected onto the back of its head). A view behind (|yaw| > 95)
# must beat the best front one by 0.04 of overlap.
BEHIND = 0.04
for yaw in range(-170, 181, 10):
    for pitch in (-20, -10, 0, 10, 20, 30):
        s = score(yaw, pitch) - (BEHIND if abs((yaw + 180) % 360 - 180) > 95 else 0.0)
        if s > best[0]:
            best = (s, yaw, pitch)
for step in (5, 2):
    s0, y0, p0 = best
    for dy in (-step, 0, step):
        for dp in (-step, 0, step):
            s = score(y0 + dy, p0 + dp) - (BEHIND if abs((y0 + dy + 180) % 360 - 180) > 95 else 0.0)
            if s > best[0]:
                best = (s, y0 + dy, p0 + dp)
_, yaw, pitch = best
iou = score(yaw, pitch)
yaw = (yaw + 180) % 360 - 180
print(f'CAMERA yaw {yaw}, pitch {pitch}, silhouette IoU {iou:.3f}', flush=True)
json.dump({'yaw': yaw, 'pitch': pitch, 'iou': round(iou, 4), 'concept_bbox': [int(x) for x in cb],
           'concept_size': [CW, CH], 'note': 'orthographic; yaw 0 = canonical front (-Y), positive = to the left'},
          open(os.path.join(out, 'camera.json'), 'w'), indent=1)
# check image: the concept with the best silhouette's outline in magenta
m = silhouette(yaw, pitch)
mn, _ = norm_mask(m)
edge = mn & ~np.roll(mn, 1, 0) | mn & ~np.roll(mn, 1, 1)
x0, y0, x1, y1 = cb
s = max(x1 - x0, y1 - y0) + 1
ox, oy = x0 - (s - (x1 - x0 + 1)) // 2, y0 - (s - (y1 - y0 + 1)) // 2
rgba = np.array(ci.pixels[:], np.float32).reshape(CH, CW, 4)[::-1].copy()
ys, xs = np.nonzero(edge)
for y, x in zip(ys, xs):
    py, px = int(oy + (y + 0.5) * s / N), int(ox + (x + 0.5) * s / N)
    if 0 <= py < CH and 0 <= px < CW:
        rgba[max(py - 1, 0):py + 2, max(px - 1, 0):px + 2] = (1, 0, 1, 1)
chk = bpy.data.images.new('chk', CW, CH)
chk.pixels[:] = rgba[::-1].ravel()
chk.filepath_raw = os.path.join(os.path.abspath(out), 'camera-check.png')
chk.file_format = 'PNG'
chk.save()

# ——— `--project N`: project the concept's pixels onto the model, into a new N x N albedo in the model's UVs
# (albedo-proj.png): on the faces the concept saw (visible from its camera, facing it), the concept's own pixels;
# elsewhere, the generated texture. The generated texture is limited by the image-to-3D model's voxel grid (cracks,
# painted patterns and glowing dots came out soft or lost); the concept holds them sharp.
if '--project' in argv:
    from mathutils.bvhtree import BVHTree
    size = int(argv[argv.index('--project') + 1])
    obj = ms[0]
    if len(ms) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for o in ms:
            o.select_set(True)
        bpy.context.view_layer.objects.active = ms[0]
        bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
    # the solved camera, exactly as in silhouette(): where its silhouette sits in its 320 px render
    m320 = silhouette(yaw, pitch)
    mx0, my0, mx1, my1 = bbox(m320)
    sm = max(mx1 - mx0, my1 - my0) + 1
    omx, omy = mx0 - (sm - (mx1 - mx0 + 1)) // 2, my0 - (sm - (my1 - my0 + 1)) // 2
    x0, y0, x1, y1 = cb
    sconc = max(x1 - x0, y1 - y0) + 1
    ocx, ocy = x0 - (sconc - (x1 - x0 + 1)) // 2, y0 - (sconc - (y1 - y0 + 1)) // 2
    inv = cam.matrix_world.inverted()
    osc = cam.data.ortho_scale
    view = (C - cam.location).normalized()
    deps = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(obj, deps)
    me = obj.data
    mw = obj.matrix_world
    nv = len(me.vertices)
    cuv = np.zeros((nv, 2), np.float32)
    wgt = np.zeros(nv, np.float32)
    eps = 1e-4 * R
    for v in me.vertices:
        P = mw @ v.co
        q = inv @ P
        px = (q.x / osc + 0.5) * 320
        py = (0.5 - q.y / osc) * 320
        cx = ocx + (px - omx) * sconc / sm
        cy = ocy + (py - omy) * sconc / sm
        cuv[v.index] = (cx / CW, 1 - cy / CH)              # Blender image UV: v from the bottom
        n = (mw.to_3x3() @ v.normal).normalized()
        f = -n.dot(view)
        if f <= 0.1:
            continue
        # occluded only by a surface clearly in front: the ray leaves from just above the surface along its normal,
        # and hits closer than 0.8 % of the size are its own relief (a wrinkled face left 78 % of its skin
        # unprojected when every wrinkle counted as an occluder; at 2 %, hair locks in front of a face were ignored
        # and their black projected onto the skin)
        hit = bvh.ray_cast(P + n * eps * 20 - view * eps * 10, -view)
        if hit[0] is not None and hit[3] > float(os.environ.get('PROJ_NEAR', 0.008)) * R:
            continue
        wgt[v.index] = min(1.0, (f - 0.1) / 0.35)
    if '--exclude-eyes' in argv:
        # (the concept's eyes are rebuilt as domes by blender_eyes.py; projected as well, slightly off, they left a
        # ghost eye beside the dome)
        ep = json.load(open(argv[argv.index('--exclude-eyes') + 1]))
        pxy = np.stack([cuv[:, 0] * CW, (1 - cuv[:, 1]) * CH], 1)
        for e in ep.get('eyes', []):
            ex, ey = e['px']
            rx, ry = 1.7 * float(e.get('rx', 10)), 1.7 * float(e.get('ry', e.get('rx', 10)))
            inside = ((pxy[:, 0] - ex) / rx) ** 2 + ((pxy[:, 1] - ey) / ry) ** 2 < 1
            wgt[inside] = 0
    print(f'PROJECT {int((wgt > 0).sum())} of {nv} vertices seen by the concept', flush=True)
    uv2 = me.uv_layers.new(name='concept')
    loops_v = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('vertex_index', loops_v)
    uv2.data.foreach_set('uv', cuv[loops_v].ravel())
    at = me.attributes.new('proj_w', 'FLOAT', 'POINT')
    at.data.foreach_set('value', wgt)
    albedo = next((n.image for m in me.materials if m and m.use_nodes for n in m.node_tree.nodes
                   if n.type == 'TEX_IMAGE' and n.image and any(l.to_socket.name == 'Base Color' for l in n.outputs['Color'].links)))
    uv0 = me.uv_layers[0].name
    target = bpy.data.images.new('albedo-proj', size, size)
    mat = bpy.data.materials.new('proj')
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    u0 = nt.nodes.new('ShaderNodeUVMap')
    u0.uv_map = uv0
    t0 = nt.nodes.new('ShaderNodeTexImage')
    t0.image = albedo
    nt.links.new(u0.outputs['UV'], t0.inputs['Vector'])
    u2 = nt.nodes.new('ShaderNodeUVMap')
    u2.uv_map = 'concept'
    t2 = nt.nodes.new('ShaderNodeTexImage')
    t2.image = ci
    t2.extension = 'CLIP'
    nt.links.new(u2.outputs['UV'], t2.inputs['Vector'])
    aw = nt.nodes.new('ShaderNodeAttribute')
    aw.attribute_name = 'proj_w'
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(aw.outputs['Fac'], mul.inputs[0])
    nt.links.new(t2.outputs['Alpha'], mul.inputs[1])
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    fac = next(s for s in mx.inputs if s.name == 'Factor' and s.type == 'VALUE')
    A = next(s for s in mx.inputs if s.name == 'A' and s.type == 'RGBA')
    B = next(s for s in mx.inputs if s.name == 'B' and s.type == 'RGBA')
    nt.links.new(mul.outputs['Value'], fac)
    nt.links.new(t0.outputs['Color'], A)
    nt.links.new(t2.outputs['Color'], B)
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(next(s for s in mx.outputs if s.name == 'Result' and s.type == 'RGBA'), em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    tn = nt.nodes.new('ShaderNodeTexImage')
    tn.image = target
    nt.nodes.active = tn
    me.uv_layers.active = me.uv_layers[uv0]
    me.materials.clear()
    me.materials.append(mat)
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 1
    sc.cycles.device = 'CPU'
    sc.render.bake.margin = 96          # (fill the space between UV islands, as the generated texture does: left black,
    sc.render.bake.margin_type = 'EXTEND'   # 43 % of the texture took a zone of its own)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type='EMIT')
    target.filepath_raw = os.path.join(os.path.abspath(out), 'albedo-proj.png')
    target.file_format = 'PNG'
    target.save()
    print('PROJECTED', target.filepath_raw, flush=True)
    # where each texel sits in the concept (R: x / width, G: y / height from the top) and whether the concept saw it
    # (B: the projection's weight): a zone can then be held to a box read on the concept itself
    # (material_zones.py, "where": {"concept_box": [...]}), before any 3D exists; `concept-xy.npy`, size N/2
    for n in list(nt.nodes):
        if n.type not in ('OUTPUT_MATERIAL',):
            nt.nodes.remove(n)
    u2 = nt.nodes.new('ShaderNodeUVMap')
    u2.uv_map = 'concept'
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(u2.outputs['UV'], sep.inputs['Vector'])
    flip = nt.nodes.new('ShaderNodeMath')
    flip.operation = 'SUBTRACT'
    flip.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs['Y'], flip.inputs[1])
    aw = nt.nodes.new('ShaderNodeAttribute')
    aw.attribute_name = 'proj_w'
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(sep.outputs['X'], comb.inputs['X'])
    nt.links.new(flip.outputs['Value'], comb.inputs['Y'])
    nt.links.new(aw.outputs['Fac'], comb.inputs['Z'])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(comb.outputs['Vector'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    xy = bpy.data.images.new('concept-xy', size // 2, size // 2, float_buffer=True)
    xy.colorspace_settings.name = 'Non-Color'
    tn = nt.nodes.new('ShaderNodeTexImage')
    tn.image = xy
    nt.nodes.active = tn
    sc.render.bake.margin = 8
    bpy.ops.object.bake(type='EMIT')
    # (saved as a float array, rows from the top: a PNG would round the positions to 4 concept pixels)
    arr = np.array(xy.pixels[:], np.float32).reshape(size // 2, size // 2, 4)[::-1, :, :3]
    np.save(os.path.join(os.path.abspath(out), 'concept-xy.npy'), arr)
    print('CONCEPT_XY', os.path.join(out, 'concept-xy.npy'), flush=True)
if os.path.exists(tmp):
    os.remove(tmp)
