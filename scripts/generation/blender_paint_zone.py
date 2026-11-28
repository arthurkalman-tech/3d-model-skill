"""Paint a material zone that is not in the generated texture, from a view, into the model's UV space.

    blender -b --factory-startup --python blender_paint_zone.py -- model.glb plan.json zones_dir/

For every zone of the plan with a `paint` entry:

    {"name": "core", "look": "emission", "emission": [1.0, 0.45, 0.1, 8.0],
     "paint": {"view": "front", "polygon": [[0.497, 0.18], [0.515, 0.30], [0.497, 0.45], [0.479, 0.30]],
               "facing": 0.0, "front_half": true}}

the polygon is drawn in the coordinates of that view's tile on the zone board (`blender_zone_board.py`: 0-1, from
the top-left corner; same framing). `"soft": 0.7` makes the mask fall off from the centre to the edge (over 70 % of
the half-width): a glowing core fades into its rim, and its material ramps from a deep colour at the edge to a hot
one at the centre. Surfaces seen through it, facing the view (`facing`: minimum cosine) and, with
`front_half`, on the near half of the model, are baked into `zone-<name>.png`. `zone-id.png` gets the zone's colour
on top, so the board shows it. The polygon's mask (`paint-<name>.png`, 2048, with an exact distance to the edge) and
its projection are also written to `zones.json`: the hero still and the engine project it directly, sharp at any
resolution; the baked UV mask (as coarse as the texture: a thin slit came out in steps) only serves the board. Why: an image-to-3D model rendered a concept's glowing core dark, so no colour
segmentation can find it; the eye can, on the board.
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zone_material  # noqa: E402

argv = sys.argv[sys.argv.index('--') + 1:]
glb, plan_path, zdir = argv[:3]
plan = json.load(open(plan_path))
painted = [z for z in plan['zones'] if z.get('paint')]
if not painted:
    sys.exit('no zone with "paint" in the plan')
PALETTE = [(230, 60, 60), (60, 200, 90), (70, 120, 255), (250, 200, 40), (200, 70, 220), (40, 210, 220),
           (255, 140, 30), (150, 150, 150)]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
lo = Vector((1e9,) * 3)
hi = -lo
for o in meshes:
    for c in o.bound_box:
        p = o.matrix_world @ Vector(c)
        lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
C, R = (lo + hi) / 2, (hi - lo).length / 2
S = 2.1 * R                       # the board's orthographic scale: a tile spans S in world units
albedo = None
for o in meshes:
    for m in o.data.materials:
        for n in (m.node_tree.nodes if m and m.use_nodes else []):
            if n.type == 'TEX_IMAGE' and n.image and any(l.to_socket.name == 'Base Color' for l in n.outputs['Color'].links):
                albedo = n.image
W, H = albedo.size
# view: (horizontal world axis, sign), (vertical world axis), viewing direction (towards the model)
VIEWS = {'front': ('x', 1, Vector((0, 1, 0))), 'back': ('x', -1, Vector((0, -1, 0))),
         'side': ('y', -1, Vector((-1, 0, 0)))}

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 1
sc.cycles.device = 'CPU'
idimg = np.asarray(bpy.data.images.load(os.path.join(zdir, 'zone-id.png')).pixels[:], np.float32).reshape(H, W, 4)
n_base = len([z for z in plan['zones'] if not z.get('paint')])

for zi, z in enumerate(painted):
    pz = z['paint']
    axis, sign, look = VIEWS[pz.get('view', 'front')]
    # the polygon rasterised at 2048 in tile coordinates (image rows go up in Blender: row 0 is the tile's bottom)
    N = 2048
    yy, xx = np.mgrid[0:N, 0:N]
    u, v = (xx + 0.5) / N, 1 - (yy + 0.5) / N
    poly = np.array(pz['polygon'], np.float64)
    inside = np.zeros((N, N), bool)
    dist = np.full((N, N), np.inf)
    j = len(poly) - 1
    for i in range(len(poly)):       # even-odd rule, and the exact distance to each edge
        (xi, yi), (xj, yj) = poly[i], poly[j]
        inside ^= ((yi > v) != (yj > v)) & (u < (xj - xi) * (v - yi) / (yj - yi + 1e-12) + xi)
        ex, ey = xj - xi, yj - yi
        t = np.clip(((u - xi) * ex + (v - yi) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
        dist = np.minimum(dist, np.hypot(u - xi - t * ex, v - yi - t * ey))
        j = i
    val = inside.astype(np.float32)
    if pz.get('soft'):
        # 0 at the edge, 1 from `soft` of the largest inner distance on: a glowing core fades into its rim and gets a
        # hot centre (the material ramps its colour on this value)
        d = np.where(inside, dist, 0)
        val = np.clip(d / (d.max() * float(pz['soft'])), 0, 1).astype(np.float32)
        val = val * val * (3 - 2 * val)
    mask_img = bpy.data.images.new(f'paint-{z["name"]}', N, N)
    px = np.ones((N, N, 4), np.float32)
    px[..., :3] = val[..., None]
    mask_img.pixels[:] = px.ravel()
    mask_img.filepath_raw = os.path.join(os.path.abspath(zdir), f'paint-{z["name"]}.png')
    mask_img.file_format = 'PNG'
    mask_img.save()
    proj = {'image': f'paint-{z["name"]}.png', 'h': {'x': 'X', 'y': 'Y'}[axis], 'sign': sign, 'S': S,
            'C': [C.x, C.y, C.z], 'look': list(look), 'facing': float(pz.get('facing', 0.0)),
            'front_half': bool(pz.get('front_half', True))}
    z['proj'] = proj

    target = bpy.data.images.new(f'zone-{z["name"]}', W, H)
    target.colorspace_settings.name = 'Non-Color'     # (store the mask value itself, not its sRGB encoding)
    mat = bpy.data.materials.new('paint')
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    out_val = zone_material.projected_mask(nt, proj, mask_img)
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(out_val, em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    tnode = nt.nodes.new('ShaderNodeTexImage')
    tnode.image = target
    nt.nodes.active = tnode
    for o in meshes:
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    sc.render.bake.margin = 4
    bpy.ops.object.bake(type='EMIT')
    m = np.asarray(target.pixels[:], np.float32).reshape(H, W, 4)[..., 0]
    share = float((m > 0.5).mean())
    out = bpy.data.images.new('save', W, H)
    out.colorspace_settings.name = 'Non-Color'
    sv = np.ones((H, W, 4), np.float32)
    sv[..., :3] = m[..., None]
    out.pixels[:] = sv.ravel()
    out.filepath_raw = os.path.join(os.path.abspath(zdir), f'zone-{z["name"]}.png')
    out.file_format = 'PNG'
    out.save()
    col = np.array(PALETTE[(n_base + zi) % len(PALETTE)], np.float32) / 255
    sel = m > 0.5
    idimg[sel, :3] = col
    print(f'PAINTED {z["name"]}: {share:.2%} of the texture', flush=True)

idout = bpy.data.images.new('zid', W, H)
idout.pixels[:] = idimg.ravel()
idout.filepath_raw = os.path.join(os.path.abspath(zdir), 'zone-id.png')
idout.file_format = 'PNG'
idout.save()
zj = os.path.join(zdir, 'zones.json')
rep = json.load(open(zj))
names = {r['name'] for r in rep['zones']}
rep['zones'] = [r for r in rep['zones'] if not r.get('paint')]
for zi, z in enumerate(painted):
    rep['zones'].append(dict(z, id_colour=PALETTE[(n_base + zi) % len(PALETTE)]))
json.dump(rep, open(zj, 'w'), indent=1)
