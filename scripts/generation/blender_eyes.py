"""Real eyes on a generated model: placed from the concept image, a wet cornea, an iris with its pupil.

    blender -b --factory-startup --python blender_eyes.py -- model.glb concept-rgba.png zones_dir/ eyes-plan.json

An image-to-3D model leaves the eyes as a dull, dark or smeared patch of its texture: no cornea, no catchlight,
the iris lost. The eyes are the focal point of a creature or a face, so they are rebuilt.

eyes-plan.json (pixel coordinates in the 1024 concept, read on the concept itself):

    {"eyes": [{"px": [495, 453], "rx": 19, "ry": 11, "tilt": -8, "pupil": "round", "pupil_size": 0.38},
              {"px": [332, 456], "rx": 9, "ry": 9}],
     "mirror": false,           (true: add the mirror of each eye across the model's left-right plane, for an eye
                                 hidden in a three-quarter concept; the left-right plane is found on the mesh,
                                 x for a head facing -Y, y for an animal image-to-3D turned side-on, or forced
                                 with "symmetry": "x" | "y")
     "bulge": 0.35, "lift": 0.12}

- `"detect": true, "count": 2`: the eyes are found in the model's own texture (texels of the iris's hue, sampled
  in the concept at the first eye's `px`, grouped in 3D; needs `position.png` and `bbox.json` from
  `blender_bake_surface.py`). Preferred: casting from the concept's camera put an eye beside the model's own eye
  socket when the silhouettes matched at only 0.81.
- `"tile": [u, v], "r_tile": 0.012`: the eye is placed on the zone board's front tile (read the sockets on a clay
  front view), exact; the concept's `px` then only gives its texture.
- Otherwise each eye is cast from the concept's camera (`camera.json` from `blender_concept_camera.py`, which this script
  needs: run it first) onto the model: the hit point and its normal place a dome (a paraboloid cap, `bulge` x its
  radius high, lifted by `lift` x its radius so that it sits on the surface).
- `"sharpen": "<the eye described: species, iris, pupil, lids>"` at the plan's top level (or per eye): `first_render.py
  material` makes a sharp texture for each eye with `eye_sharpen.py` (an edit of a crop of the concept's eye, its
  colours put back) and fills `"sharp"`; `"half"` per eye sets the crop (default 1.6 x the larger radius);
  `"sharp_from": 0` reuses eye 0's texture mirrored (the far eye of a three-quarter concept is barely seen). Given by
  hand, `"sharp": {"image", "centre", "half", "flip"}` does the same with any image.
- Per eye: `"view": "side"` reads `tile` on the board's side tile; `"glow"` (default 0.25): the eye's own light
  (a glowing eye: 1 or more); `"tilt"` in degrees. Plan level, for `detect`: `near` (0.08 of the model's size: how far
  from the guess the iris is searched), `hue_tol` (12 degrees), `chroma_min` (0.75 of the iris's chroma),
  `lightness_tol` (18 L units); `scale` (1.25): the dome's radius against the detected patch;
  `"concept_texture": false` draws a procedural iris instead of the concept's eye.
- The iris colour is sampled in the concept (inside the eye, without the pupil's dark pixels and the catchlight's
  bright ones), unless the plan gives "iris": [r, g, b] (linear).
- Writes `zones_dir/eyes.json`: per eye its centre, axes, radii, iris colour and pupil (Blender coordinates).
  `blender_hero_lookdev.py --plan` and `scripts/three/eyes.js` build the same eyes from it.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:]
glb, concept, zdir, plan_path = argv[:4]
plan = json.load(open(plan_path))
cam_info = json.load(open(os.path.join(zdir, 'camera.json')))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms:
    o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
lo = Vector((1e9,) * 3)
hi = -lo
for c in obj.bound_box:
    p = obj.matrix_world @ Vector(c)
    lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
C, R = (lo + hi) / 2, (hi - lo).length / 2

# ——— the concept's camera, rebuilt exactly as blender_concept_camera.py renders it
sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'FLAT'
sc.render.film_transparent = True
sc.render.image_settings.color_mode = 'RGBA'
sc.render.resolution_x = sc.render.resolution_y = 320
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 2.2 * R
yaw, pitch = math.radians(cam_info['yaw']), math.radians(cam_info['pitch'])
d = Vector((math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
cam.location = C + d * 4 * R
cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
tmp = os.path.join(os.path.abspath(zdir), '_eyes_sil.png')
sc.render.filepath = tmp
bpy.ops.render.render(write_still=True)
im = bpy.data.images.load(tmp)
sil = np.array(im.pixels[:], np.float32).reshape(320, 320, 4)[::-1, :, 3] > 0.5
os.remove(tmp)
ys, xs = np.nonzero(sil)
mx0, my0, mx1, my1 = xs.min(), ys.min(), xs.max(), ys.max()
sm = max(mx1 - mx0, my1 - my0) + 1
omx, omy = mx0 - (sm - (mx1 - mx0 + 1)) // 2, my0 - (sm - (my1 - my0 + 1)) // 2
x0, y0, x1, y1 = cam_info['concept_bbox']
sconc = max(x1 - x0, y1 - y0) + 1
ocx, ocy = x0 - (sconc - (x1 - x0 + 1)) // 2, y0 - (sconc - (y1 - y0 + 1)) // 2
osc = cam.data.ortho_scale
per_px = osc / 320 * sm / sconc                       # world units per concept pixel
view = (C - cam.location).normalized()
cam_right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
cam_up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
bvh = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())


def _symmetry(around):
    """The left-right mirror plane of the head the eyes are on: an axis, 0 (x) or 1 (y), and its position. Judged on
    the surface near the first eye's guess, with the plane's position searched: a head or a bust faces -Y and mirrors
    across x; a full-body salamander came out of image-to-3D side-on, posed (legs and a curled tail differ left and
    right), and only its head mirrored cleanly, across y."""
    vs = obj.data.vertices
    allp = np.array([tuple(obj.matrix_world @ v.co) for v in vs], np.float32)
    diag = float(np.linalg.norm(allp.max(0) - allp.min(0)))
    if around is not None:
        loc = allp[np.linalg.norm(allp - np.array(around), axis=1) < 0.25 * diag]
        if len(loc) < 300:
            loc = allp
    else:
        loc = allp
    loc = loc[np.linspace(0, len(loc) - 1, min(1500, len(loc))).astype(int)]
    best = (1e9, 0, C[0], [1e9, 1e9])
    for ax in (0, 1):
        for t in np.linspace(-0.15, 0.15, 11):
            pl = float(C[ax] + t * diag)
            tot = 0.0
            for q in loc:
                m = Vector(q)
                m[ax] = 2 * pl - q[ax]
                tot += bvh.find_nearest(m)[3]
            gap = tot / len(loc)
            best[3][ax] = min(best[3][ax], gap)
            if gap < best[0]:
                best = (gap, ax, pl, best[3])
    return best[1], best[2], best[3]


AX, PL = 0, C[0]                                     # (set from the surface once the first eye's guess is known)


def mirror_pt(p):
    q = list(p)
    q[AX] = 2 * PL - q[AX]
    return q

ci = bpy.data.images.load(os.path.abspath(concept))
CW, CH = ci.size
cpx = np.array(ci.pixels[:], np.float32).reshape(CH, CW, 4)[::-1]       # rows from the top


def srgb_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def iris_colour(cx, cy, rx, ry):
    yy, xx = np.mgrid[0:CH, 0:CW]
    m = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 < 0.8
    px = cpx[m][:, :3]
    if len(px) < 10:
        return [0.4, 0.25, 0.05]
    v = px.max(1)
    keep = (v > np.percentile(v, 35)) & (v < np.percentile(v, 92))
    c = np.median(srgb_lin(px[keep]), 0)
    return [round(float(x), 4) for x in c]


eyes = []
bulge, lift = float(plan.get('bulge', 0.5)), float(plan.get('lift', 0.12))


def srgb_to_lab(rgb):
    c = srgb_lin(rgb)
    mm = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ mm.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def crop(e, k):
    """The concept's own eye (iris, pupil, eyelid, its catchlight), cropped to the dome's frame (1.15 x the radii):
    drawn as a texture under a wet cornea, it reads as the concept's eye; a procedural iris read as a cartoon."""
    if not plan.get('concept_texture', True):
        return None
    cx, cy = e['px']
    rx, ry = float(e.get('rx', 10)) * 1.15, float(e.get('ry', e.get('rx', 10))) * 1.15
    N = 512
    yy, xx = np.mgrid[0:N, 0:N]
    gx = cx + (xx / (N - 1) * 2 - 1) * rx                                   # concept pixel coordinates
    gy = cy - (yy / (N - 1) * 2 - 1) * ry                                   # (row 0 of the crop: the bottom)
    src, SW, SH, ox, oy, k_ = cpx, CW, CH, 0.0, 0.0, 1.0
    sh = e.get('sharp')
    if sh:
        # a sharp version of the concept's eye (an image edit of a crop of it, its colours put back from the concept):
        # the concept's eye is some 40 pixels wide, a texture cropped from it read blurred on screen
        simg = bpy.data.images.load(os.path.abspath(sh['image']))
        SW, SH = simg.size
        src = np.array(simg.pixels[:], np.float32).reshape(SH, SW, 4)[::-1]
        hx = float(sh['half'])
        ox, oy, k_ = sh['centre'][0] - hx, sh['centre'][1] - hx, SW / (2 * hx)
        if sh.get('flip'):
            # (the far eye of a three-quarter concept is barely seen: it reuses the near eye's sharp image, mirrored)
            gx = 2 * cx - gx
            gx = gx - cx + sh['centre'][0]
            gy = gy - cy + sh['centre'][1]
    sx = np.clip(((gx - ox) * k_).astype(int), 0, SW - 1)
    sy = np.clip(((gy - oy) * k_).astype(int), 0, SH - 1)
    tile = src[sy, sx].copy()
    tile[..., 3] = 1
    img = bpy.data.images.new(f'eye-tex-{k}', N, N)
    img.pixels[:] = tile.ravel()
    path = os.path.join(os.path.abspath(zdir), f'eye-{k}.png')
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return os.path.basename(path)


def tile_hit(e):
    tu, tv = e['tile']
    SB_ = 2.1 * R
    if e.get('view') == 'side':
        o, rd = Vector((C.x + 4 * R, C.y + (tu - 0.5) * SB_, C.z + (0.5 - tv) * SB_)), Vector((-1, 0, 0))
    else:
        o, rd = Vector((C.x + (tu - 0.5) * SB_, C.y - 4 * R, C.z + (0.5 - tv) * SB_)), Vector((0, 1, 0))
    hit = bvh.ray_cast(o, rd)[0]
    return None if hit is None else list(hit)


def unwarp(cx, cy):
    """Concept pixels -> where that point sits on the model's view: the inverse of the projection's row and column
    warp (camera.json "warp", blender_concept_camera.py), so that an eye read on the concept lands on the model's own
    eye socket when the model rebuilt the face a few pixels lower."""
    w_ = cam_info.get('warp')
    if not w_:
        return cx, cy
    return float(np.interp(cx, w_['cols'], w_['model_cols'])), float(np.interp(cy, w_['rows'], w_['model_rows']))


def cast(e):
    cx, cy = unwarp(*e['px'])
    px320 = omx + (cx - ocx) * sm / sconc
    py320 = omy + (cy - ocy) * sm / sconc
    q = Vector(((px320 / 320 - 0.5) * osc, (0.5 - py320 / 320) * osc, 0))
    hit, n, _, _ = bvh.ray_cast(cam.matrix_world @ q, view)
    return None if hit is None else list(hit)


def detect(plan):
    """The eyes where the model painted them: texels of the iris's hue in its own texture, grouped in 3D.
    (Cast from the concept's camera, an eye landed beside the model's own eye socket when the silhouettes matched
    only at 0.81; the model's texture holds its eye exactly where its socket is.)"""
    e0 = plan['eyes'][0]
    ref = np.array(iris_colour(e0['px'][0], e0['px'][1], e0.get('rx', 10), e0.get('ry', e0.get('rx', 10))))
    ref_s = np.where(ref <= 0.0031308, ref * 12.92, 1.055 * ref ** (1 / 2.4) - 0.055)
    rl = srgb_to_lab(ref_s[None])[0]
    alb = next(n.image for m in obj.data.materials for n in m.node_tree.nodes
               if n.type == 'TEX_IMAGE' and n.image and any(l.to_socket.name == 'Base Color' for l in n.outputs['Color'].links))
    W_, H_ = alb.size
    A = np.array(alb.pixels[:], np.float32).reshape(H_, W_, 4)[..., :3]
    lab = srgb_to_lab(A)
    ch = np.hypot(lab[..., 1], lab[..., 2])
    dh = np.abs((np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) - math.degrees(math.atan2(rl[2], rl[1])) + 180) % 360 - 180)
    m = (dh < float(plan.get('hue_tol', 12))) & (ch > float(plan.get('chroma_min', 0.75)) * math.hypot(rl[1], rl[2])) \
        & (np.abs(lab[..., 0] - rl[0]) < float(plan.get('lightness_tol', 18)))
    pos_img = bpy.data.images.load(os.path.join(os.path.abspath(zdir), 'position.png'))
    if tuple(pos_img.size) != (W_, H_):
        pos_img.scale(W_, H_)
    P = np.array(pos_img.pixels[:], np.float32).reshape(H_, W_, 4)[..., :3]
    bb = json.load(open(os.path.join(zdir, 'bbox.json')))
    blo, bhi = np.array(bb['lo']), np.array(bb['hi'])
    P = blo + P * (bhi - blo)
    pts = P[m]
    # near the concept's camera's guess only (the brown of a wolf's fur shares the amber iris's hue): within
    # `near` (share of the model's size) of where each eye of the plan casts onto the model
    near = float(plan.get('near', 0.08)) * float(np.linalg.norm(bhi - blo))
    guesses = []
    for e in plan['eyes']:
        g = tile_hit(e) if 'tile' in e else cast(e)
        if g is not None:
            guesses.append(np.array(g))
            if plan.get('mirror_guess', True) and 'tile' not in e:
                guesses.append(np.array(mirror_pt(g)))
    if guesses:
        dmin = np.min([np.linalg.norm(pts - g, axis=1) for g in guesses], axis=0)
        pts = pts[dmin < near]
    print(f'DETECT candidates: {len(pts)} texels', flush=True)
    if len(pts) < 20:
        return []
    # group in 3D: a coarse voxel grid, connected components
    cell = 0.01 * float(np.linalg.norm(bhi - blo))
    keys = [tuple(k) for k in np.floor((pts - blo) / cell).astype(int)]
    cells = {}
    for i, k in enumerate(keys):
        cells.setdefault(k, []).append(i)
    seen, groups = set(), []
    for k0 in cells:                               # flood fill over occupied cells (26 neighbours, 2 cells apart)
        if k0 in seen:
            continue
        stack, members = [k0], []
        seen.add(k0)
        while stack:
            k = stack.pop()
            members += cells[k]
            for dx in (-2, -1, 0, 1, 2):
                for dy in (-2, -1, 0, 1, 2):
                    for dz in (-2, -1, 0, 1, 2):
                        nb = (k[0] + dx, k[1] + dy, k[2] + dz)
                        if nb in cells and nb not in seen:
                            seen.add(nb)
                            stack.append(nb)
        groups.append(pts[members])
    groups.sort(key=len, reverse=True)
    # the eye's expected radius, from the concept (its pixels at the fitted camera's scale)
    r_exp = max(max(float(e.get('rx', 10)), float(e.get('ry', e.get('rx', 10)))) for e in plan['eyes']) * per_px
    out, ref_n = [], None
    for g in groups:
        if len(out) >= int(plan.get('count', len(plan['eyes']))):
            break
        c = g.mean(0)
        r = float(np.percentile(np.linalg.norm(g - c, axis=1), 85))
        if r > 1.8 * r_exp and guesses:
            # the group took same-hue texels around the eye (a newt's ember markings, as orange as its amber iris):
            # keep the eye-sized patch nearest to the camera's guess, by mean shift
            c = min(guesses, key=lambda q: float(np.linalg.norm(q - c)))
            sel = g
            for _ in range(10):
                sel = g[np.linalg.norm(g - c, axis=1) < 1.3 * r_exp]
                if len(sel) < 10:
                    break
                c = sel.mean(0)
            if len(sel) < 10:
                continue
            r = min(float(np.percentile(np.linalg.norm(sel - c, axis=1), 85)), 1.3 * r_exp)
            g = sel
            print(f'DETECT group too large for an eye: recentred on {len(sel)} texels near the guess', flush=True)
        if ref_n is None:
            ref_n = len(g)
        elif len(g) < 0.15 * ref_n:
            break
        if any(float(np.linalg.norm(np.array(c) - np.array(o[0]))) < r_exp for o in out):
            continue
        print(f'DETECT group of {len(g)} texels', flush=True)
        out.append((Vector(c), r))
    return out


_g0 = (tile_hit(plan['eyes'][0]) if 'tile' in plan['eyes'][0] else cast(plan['eyes'][0])) if plan['eyes'] else None
AX, PL, _sym_err = _symmetry(_g0)
if 'symmetry' in plan:
    AX = {'x': 0, 'y': 1}[plan['symmetry']]
    PL = float(C[AX])
print(f'SYMMETRY across {"xy"[AX]} at {PL:.3f} (mirror gap near the eyes: x {_sym_err[0]:.4f}, y {_sym_err[1]:.4f})',
      flush=True)
found = []
if plan.get('detect'):
    found = detect(plan)
    print(f'DETECT {len(found)} eye(s) in the model\'s own texture', flush=True)
    if 0 < len(found) < int(plan.get('count', len(plan['eyes']))) and plan.get('mirror_guess', True):
        # one eye found (the far one barely painted): the other is its mirror across the head's plane
        c0, r0 = found[0]
        found.append((Vector(mirror_pt(c0)), r0))
        print('DETECT the second eye mirrored from the first', flush=True)
    if not found:
        # (an obsidian owl's gold eyes were not in its generated texture: no dome at all, and the concept's eyes,
        # left out of the projection, were lost. Placed from the concept's camera instead)
        print('DETECT found none: the eyes are placed from the concept\'s camera', flush=True)
    guesses = []
    for e in plan['eyes']:
        g = tile_hit(e) if 'tile' in e else cast(e)
        guesses.append((e, None if g is None else Vector(g)))
    for k, (c, r) in enumerate(found):
        e, best = plan['eyes'][0], 1e9
        for ee, g in guesses:
            if g is not None and (g - c).length < best:
                e, best = ee, (g - c).length
            if g is not None and (Vector(mirror_pt(g)) - c).length < best:
                e, best = ee, (Vector(mirror_pt(g)) - c).length
        _, n, _, _ = bvh.find_nearest(c)
        n = n.normalized()
        hitp = bvh.find_nearest(c)[0]
        out_dir = (hitp - C).normalized()
        if n.dot(out_dir) < 0:
            n = -n
        look = n
        up = Vector((0, 0, 1))
        u = up.cross(look).normalized() if abs(look.z) < 0.95 else Vector((1, 0, 0))
        v = look.cross(u)
        t = math.radians(float(e.get('tilt', 0)))
        u, v = u * math.cos(t) + v * math.sin(t), v * math.cos(t) - u * math.sin(t)
        asp = float(e.get('ry', 1)) / float(e.get('rx', 1)) if 'rx' in e else 1.0
        rx = float(e['r_tile']) * 2.1 * R if 'r_tile' in e else r * float(plan.get('scale', 1.25))
        ry = rx * min(1.0, asp * 1.1)
        rr = max(rx, ry)
        eyes.append({'centre': list(hitp + look * (lift - bulge * 0.5) * rr), 'look': list(look), 'u': list(u),
                     'v': list(v), 'rx': rx, 'ry': ry, 'bulge': bulge * rr,
                     'iris': e.get('iris') or iris_colour(e['px'][0], e['px'][1], e.get('rx', 10), e.get('ry', e.get('rx', 10))),
                     'pupil': e.get('pupil', 'round'), 'pupil_size': float(e.get('pupil_size', 0.38)),
                     'texture': crop(e, len(eyes)), 'surface': (-(lift - bulge * 0.5)) * rr,
                     'lid': float(e.get('lid', plan.get('lid', 0.0))), 'glow': float(e.get('glow', 0.25)),
                     'lid_colour': e.get('lid_colour', plan.get('lid_colour', [0.012, 0.010, 0.009]))})
        print(f'EYE (texture) at {tuple(round(x, 3) for x in hitp)}, radius {rr:.4f}', flush=True)
SB = 2.1 * R                                          # the zone board's front tile: orthographic, this wide
for e in ([] if found else plan['eyes']):
    cx, cy = e['px']
    if 'tile' in e:
        # placed on the zone board's front tile (0-1 from its top-left): an exact projection, unlike the concept's
        # fitted camera (at a silhouette match of 0.82 a dragon-turtle's eye landed beside its face)
        tu, tv = e['tile']
        if e.get('view') == 'side':                   # (the board's side tile: seen from +X, the model's back to the right)
            origin = Vector((C.x + 4 * R, C.y + (tu - 0.5) * SB, C.z + (0.5 - tv) * SB))
            ray = Vector((-1, 0, 0))
        else:
            origin = Vector((C.x + (tu - 0.5) * SB, C.y - 4 * R, C.z + (0.5 - tv) * SB))
            ray = Vector((0, 1, 0))
    else:
        ux, uy = unwarp(cx, cy)
        px320 = omx + (ux - ocx) * sm / sconc
        py320 = omy + (uy - ocy) * sm / sconc
        q = Vector(((px320 / 320 - 0.5) * osc, (0.5 - py320 / 320) * osc, 0))
        origin = cam.matrix_world @ q
        ray = view
    hit, n, _, _ = bvh.ray_cast(origin, ray)
    if hit is None:
        print('EYE missed', e['px'], flush=True)
        continue
    n = n.normalized()
    if n.dot(ray) > 0:
        n = -n
    # the eye looks out between the surface's normal and the view it was placed from (a surface normal on a
    # generated mesh is noisy)
    look = (n * 0.6 - ray * 0.4).normalized()
    u = (cam_right - look * cam_right.dot(look)).normalized()
    t = math.radians(float(e.get('tilt', 0)))
    v = look.cross(u)
    u, v = u * math.cos(t) + v * math.sin(t), v * math.cos(t) - u * math.sin(t)
    if 'tile' in e:
        # (measured on the view it is placed from: no foreshortening to undo; dividing by it made a fish's eye oval)
        rx = float(e.get('r_tile', 0.012)) * SB
        ry = rx * float(e.get('ry', 1)) / float(e.get('rx', 1))
    else:
        rx = float(e.get('rx', 10)) * per_px / max(0.45, abs(look.dot(view)))   # (undo the side view's foreshortening)
        ry = float(e.get('ry', e.get('rx', 10))) * per_px
    r = max(rx, ry)
    centre = hit + look * (lift - bulge * 0.5) * r
    eyes.append({'centre': list(centre), 'look': list(look), 'u': list(u), 'v': list(v), 'rx': rx, 'ry': ry,
                 'bulge': bulge * r, 'iris': e.get('iris') or iris_colour(cx, cy, e.get('rx', 10), e.get('ry', e.get('rx', 10))),
                 'pupil': e.get('pupil', 'round'), 'pupil_size': float(e.get('pupil_size', 0.38)),
                 'texture': crop(e, len(eyes)), 'surface': (-(lift - bulge * 0.5)) * r,
                 'lid': float(e.get('lid', plan.get('lid', 0.0))), 'glow': float(e.get('glow', 0.25)),
                 'lid_colour': e.get('lid_colour', plan.get('lid_colour', [0.012, 0.010, 0.009]))})
    print(f'EYE at {tuple(round(x, 3) for x in hit)}, radius {r:.4f}, iris {eyes[-1]["iris"]}', flush=True)
if plan.get('mirror'):
    for e in list(eyes):
        m = dict(e)
        m['centre'] = mirror_pt(e['centre'])
        for k in ('look', 'u', 'v'):
            m[k] = list(e[k])
            m[k][AX] = -m[k][AX]
        eyes.append(m)
json.dump({'eyes': eyes, 'note': 'Blender coordinates (Z up); glTF: (x, z, -y)'},
          open(os.path.join(zdir, 'eyes.json'), 'w'), indent=1)
print('EYES', len(eyes), flush=True)
