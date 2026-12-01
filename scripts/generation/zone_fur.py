"""Real strands on a generated model's fur zones, in Blender (Cycles renders them as curves).

Used by `blender_hero_lookdev.py --plan` for every zone of the plan with a `fur` entry:

    {"name": "fur", "hint": [...], "look": "fur", "fur": {"length": 0.025, "density": 250000, "comb": 0.6}}

Why: an image-to-3D model sculpts fur as chunky plates (a stag-wolf head came out in carved slabs; no material
changes that). Strands grown on the zone cover the plates and catch the light as fur does.

- `length`: strand length as a share of the subject's height (0.025 = 2.5 %), varied per strand (60 to 140 %).
- `density`: strands per square unit of the subject's height (H x H): the count follows the zone's area.
- `comb`: how much the strands lie down along the surface towards `comb_dir` (default downwards): 0 stands up, 1
  lies flat. A little noise per strand keeps them from looking combed by a machine.
- Colour: each strand takes the generated albedo at its root, darker at the root, lighter at the tip; `saturation`
  pulls it towards grey (a generated texture made a grey wolf brown), `value` scales it.
- `avoid`: [[u0, v0, u1, v1], ...] regions of the zone board's front tile with no strands (the eyes, a bark collar:
  fur over the eyes hid them); `short`: [[[u0, v0, u1, v1], factor], ...] regions with shorter strands (a muzzle).
- `max` (default 400 000): a cap on the strand count; `points` (5): points per strand; `root_radius`, `tip_radius`
  (0.0007 and 0.00008 of the subject's height): strand thickness; `roughness` (0.35): of the hair shader.
Strands are placed where the zone's mask is above 0.5 (sampled by area, through the UVs), and only there.
"""
import json
import os

import bpy
import numpy as np
from mathutils import Vector


def _image_array(path_or_image):
    im = path_or_image if isinstance(path_or_image, bpy.types.Image) else bpy.data.images.load(path_or_image, check_existing=True)
    w, h = im.size
    return np.array(im.pixels[:], np.float32).reshape(h, w, 4), w, h


def _sample(arr, w, h, uv):
    x = np.clip((uv[:, 0] % 1.0) * (w - 1), 0, w - 1).astype(int)
    y = np.clip((uv[:, 1] % 1.0) * (h - 1), 0, h - 1).astype(int)
    return arr[y, x]


def grow(obj, zdir, zone, height, albedo_image=None, seed=0):
    fur = zone['fur']
    me = obj.data
    me.calc_loop_triangles()
    tris = np.array([t.vertices[:] for t in me.loop_triangles], np.int64)
    loops = np.array([t.loops[:] for t in me.loop_triangles], np.int64)
    co = np.array([v.co[:] for v in me.vertices], np.float64)
    mw = np.array(obj.matrix_world)
    co = co @ mw[:3, :3].T + mw[:3, 3]
    uvl = me.uv_layers.active.data
    uv = np.array([d.uv[:] for d in uvl], np.float64)
    mask, mw_, mh_ = _image_array(os.path.join(os.path.abspath(zdir), f'zone-{zone["name"]}.png'))
    # triangles of the zone: mask at the triangle's UV centroid
    cuv = uv[loops].mean(1)
    inz = _sample(mask, mw_, mh_, cuv)[:, 0] > 0.5
    tris, loops = tris[inz], loops[inz]
    a, b, c = co[tris[:, 0]], co[tris[:, 1]], co[tris[:, 2]]
    nrm = np.cross(b - a, c - a)
    area = 0.5 * np.linalg.norm(nrm, axis=1)
    nrm /= np.maximum(2 * area[:, None], 1e-12)
    total = area.sum()
    n = int(min(fur.get('max', 400000), fur.get('density', 250000) * total / height ** 2))
    if n < 10:
        return None
    rng = np.random.default_rng(seed)
    # front-tile coordinates of the triangles (the zone board's: 0-1 from the top-left, orthographic front view of the
    # bounding box), for `avoid` (no strands: eyes, a collar) and `short` (shorter strands: a muzzle)
    lo, hi = co.min(0), co.max(0)
    Cc, S = (lo + hi) / 2, 2.1 * np.linalg.norm(hi - lo) / 2
    cen = (a + b + c) / 3
    tu, tv = (cen[:, 0] - Cc[0]) / S + 0.5, 0.5 - (cen[:, 2] - Cc[2]) / S
    inbox = lambda bx: (tu >= bx[0]) & (tu <= bx[2]) & (tv >= bx[1]) & (tv <= bx[3])
    keep = np.ones(len(area), bool)
    for bx in fur.get('avoid', []):
        keep &= ~inbox(bx)
    ej = os.path.join(os.path.abspath(zdir), 'eyes.json')
    eye_short = np.ones(len(cen))
    if os.path.exists(ej):
        # no strands on the eye, and short ones right around it: kept 2 radii away, the fur left a bald pale ring
        # around a wolf's eye; grown over it, it hid the eye
        for e in json.load(open(ej))['eyes']:
            ec = np.array(e['centre'])
            r_e = max(e['rx'], e['ry'])
            d_e = np.linalg.norm(cen - ec, axis=1)
            keep &= d_e > 1.05 * r_e
            eye_short = np.minimum(eye_short, np.clip((d_e - 1.05 * r_e) / (1.6 * r_e), 0.12, 1.0))
    area = np.where(keep, area, 0.0)
    total = area.sum()
    n = int(min(fur.get('max', 400000), fur.get('density', 250000) * total / height ** 2))
    if n < 10:
        return None
    lscale = eye_short.copy()
    for bx, f in fur.get('short', []):
        lscale = np.where(inbox(bx), np.minimum(lscale, f), lscale)
    pick = rng.choice(len(area), size=n, p=area / total)
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    w0, w1, w2 = 1 - s, s * (1 - r2), s * r2
    root = a[pick] * w0[:, None] + b[pick] * w1[:, None] + c[pick] * w2[:, None]
    ruv = uv[loops[pick, 0]] * w0[:, None] + uv[loops[pick, 1]] * w1[:, None] + uv[loops[pick, 2]] * w2[:, None]
    N = nrm[pick]
    # comb: lie towards `comb_dir` projected on the surface
    g = np.array(fur.get('comb_dir', [0, 0, -1]), np.float64)
    t = g[None, :] - (N @ g)[:, None] * N
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    k = float(fur.get('comb', 0.6))
    jit = rng.normal(0, 0.25, (n, 3))
    jit -= (jit * N).sum(1, keepdims=True) * N
    d0 = N * (1 - k) + (t + jit) * k
    d0 /= np.linalg.norm(d0, axis=1, keepdims=True)
    L = float(fur.get('length', 0.025)) * height * rng.uniform(0.6, 1.4, n) * lscale[pick]
    P = int(fur.get('points', 5))
    # each strand bends further towards the comb direction along its length (gravity), and stays off the surface
    pts = np.empty((n, P, 3))
    for j in range(P):
        f = j / (P - 1)
        dj = d0 * (1 - 0.5 * f * k) + t * (0.5 * f * k)
        dj /= np.linalg.norm(dj, axis=1, keepdims=True)
        pts[:, j] = root + dj * (L * f)[:, None] + N * (0.002 * height)
    curves = bpy.data.hair_curves.new(f'fur-{zone["name"]}')
    curves.add_curves([P] * n)
    curves.position_data.foreach_set('vector', pts.reshape(-1).astype(np.float32))
    rad = np.linspace(float(fur.get('root_radius', 0.0007)), float(fur.get('tip_radius', 0.00008)), P) * height
    radius = curves.attributes.get('radius') or curves.attributes.new('radius', 'FLOAT', 'POINT')
    radius.data.foreach_set('value', np.tile(rad, n).astype(np.float32))
    # colour: the generated albedo at the root, darker at the root, lighter at the tip
    alb = albedo_image
    if alb is not None:
        arr, aw, ah = _image_array(alb)
        col = _sample(arr, aw, ah, ruv)[:, :3]
        col = np.where(col <= 0.04045, col / 12.92, ((col + 0.055) / 1.055) ** 2.4)    # sRGB pixels to linear
    else:
        col = np.full((n, 3), 0.1)
    sat = float(fur.get('saturation', 1.0))
    if sat != 1.0:
        lum = (col * np.array([0.2126, 0.7152, 0.0722])).sum(1, keepdims=True)
        col = lum + (col - lum) * sat
    shade = np.linspace(0.55, 1.25, P)
    pc = np.clip(col[:, None, :] * shade[None, :, None] * float(fur.get('value', 1.0)), 0, 1)
    ca = curves.attributes.new('fur_color', 'FLOAT_COLOR', 'POINT')
    rgba = np.concatenate([pc.reshape(-1, 3), np.ones((n * P, 1))], 1).astype(np.float32)
    ca.data.foreach_set('color', rgba.reshape(-1))
    ob = bpy.data.objects.new(f'fur-{zone["name"]}', curves)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new(f'fur-{zone["name"]}')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    hb = nt.nodes.new('ShaderNodeBsdfHairPrincipled')
    hb.parametrization = 'COLOR'
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'fur_color'
    nt.links.new(at.outputs['Color'], hb.inputs['Color'])
    hb.inputs['Roughness'].default_value = float(fur.get('roughness', 0.35))
    hb.inputs['Radial Roughness'].default_value = 0.6
    hb.inputs['Coat'].default_value = 0.0
    nt.links.new(hb.outputs['BSDF'], nt.nodes['Material Output'].inputs['Surface'])
    curves.materials.append(m)
    print(f'FUR {zone["name"]}: {n} strands, {P} points, length {fur.get("length", 0.025)} H', flush=True)
    return ob
