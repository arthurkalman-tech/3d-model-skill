"""Find the camera of the concept image on the generated model: the view whose silhouette matches the concept's.

    blender -b --factory-startup --python blender_concept_camera.py -- model.glb concept-rgba.png out_dir/ \
        [--project 2048] [--exclude-eyes eyes-plan.json] [--exclude-boxes boxes.json] [--no-refine] [--no-warp]

`--project N` also projects the concept's pixels into an N x N texture (`albedo-proj.png`) on the faces the concept
saw; `--exclude-eyes` leaves the plan's eyes out of it (they are rebuilt as domes, see blender_eyes.py);
`--exclude-boxes` (a JSON list of [x0, y0, x1, y1] boxes in concept pixels, the plan's `no_projection`) leaves those
parts to the model's own texture: parts the image-to-3D model rebuilt at other places or sizes than the concept.
`--no-refine` keeps the silhouette's camera, `--no-warp` projects without the row and column warp (see below).

An image-to-3D model turns its subject to a canonical front: the concept's three-quarter view is lost. This renders
the model's silhouette (orthographic, flat) over a grid of yaw and pitch, fits each to the concept's alpha (same
bounding box), keeps the best overlap (IoU), refines around it, and writes `camera.json` (yaw, pitch in degrees, the
orthographic scale and offset that put the model on the concept's pixels) and `camera-check.png` (the concept with
the model's silhouette outline). With the camera known, the concept's own pixels can be projected onto the model.

A silhouette can hold still while the camera turns: a hooded bust fitted at IoU 0.964 was 8 degrees off in pitch,
and its concept's eyes landed on the model's eyelids. So the camera is then refined on the model's own texture,
compared edge for edge with the concept over a window of 14 degrees around it, and moves only for a clear peak
(`TEXTURE agreement` in the log; `camera.json` keeps the silhouette's camera under "silhouette").

The model can also rebuild parts at other heights than the concept (a diving helmet's taller dome put its band 50
pixels lower): the concept is then warped onto the model along its rows and columns before it is projected (`WARP`
in the log, `camera.json` "warp", which blender_eyes.py follows), when that measurably helps.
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


# ——— the camera refined on what is painted inside the silhouette. A hooded bust's outline hardly changes over a few
# degrees: its silhouette fit (IoU 0.964) was 8 degrees off in pitch, the concept's eyes cast onto the eyelids and
# its mouth onto the chin. The model's own texture (flat, unlit) is compared with the concept, edge for edge, over a
# window around the silhouette's camera; the camera moves only for a clear peak.
def box(x, r):
    p = np.pad(x, ((r + 1, r + 1), (r + 1, r + 1)), mode='edge')
    c = p.cumsum(0).cumsum(1)
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k])[:x.shape[0], :x.shape[1]] / (k * k)


def edge_feature(rgba, r):
    """Edges that survive a change of light: the luminance's gradient magnitude, normalised locally (the concept is lit
    and shaded, the model's texture is not), zero outside the alpha."""
    L = box(rgba[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32), 1)
    gy, gx = np.gradient(L)
    g = np.sqrt(gx * gx + gy * gy)
    d = g - box(g, r)
    return d / np.sqrt(np.maximum(box(d * d, r), 0) + 1e-6) * (rgba[..., 3] > 0.5)


def bilinear(img, X, Y):
    H_, W_ = img.shape[:2]
    X, Y = np.clip(X, 0, W_ - 1.001), np.clip(Y, 0, H_ - 1.001)
    x0, y0 = X.astype(int), Y.astype(int)
    fx, fy = X - x0, Y - y0
    if img.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def textured_view(yaw_d, pitch_d, n, res=512):
    """The model's own texture (flat, unlit) seen from (yaw, pitch), resampled into the concept's pixels at n x n,
    with the same bounding-box fit as the silhouettes."""
    sh = sc.display.shading
    sh.color_type = 'TEXTURE'
    sc.view_settings.view_transform = 'Standard'
    sc.render.resolution_x = sc.render.resolution_y = res
    y_, p_ = math.radians(yaw_d), math.radians(pitch_d)
    cam.location = C + Vector((math.sin(y_) * math.cos(p_), -math.cos(y_) * math.cos(p_), math.sin(p_))) * 4 * R
    cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(tmp)
    A = np.array(im.pixels[:], np.float32).reshape(res, res, 4)[::-1]
    bpy.data.images.remove(im)
    sh.color_type = 'SINGLE'
    sc.render.resolution_x = sc.render.resolution_y = 320
    ys_, xs_ = np.nonzero(A[..., 3] > 0.5)
    if not len(xs_):
        return None
    mx0_, my0_, mx1_, my1_ = xs_.min(), ys_.min(), xs_.max(), ys_.max()
    sm_ = max(mx1_ - mx0_, my1_ - my0_) + 1
    omx_, omy_ = mx0_ - (sm_ - (mx1_ - mx0_ + 1)) / 2, my0_ - (sm_ - (my1_ - my0_ + 1)) / 2
    x0_, y0_, x1_, y1_ = cb
    sc_ = max(x1_ - x0_, y1_ - y0_) + 1
    ocx_, ocy_ = x0_ - (sc_ - (x1_ - x0_ + 1)) / 2, y0_ - (sc_ - (y1_ - y0_ + 1)) / 2
    yy_, xx_ = np.mgrid[0:n, 0:n]
    gx_ = omx_ + ((xx_ + 0.5) * CW / n - ocx_) * sm_ / sc_
    gy_ = omy_ + ((yy_ + 0.5) * CH / n - ocy_) * sm_ / sc_
    return bilinear(A, gx_, gy_)


has_texture = any(n.type == 'TEX_IMAGE' and n.image for o in ms for m in o.data.materials if m and m.use_nodes
                  for n in m.node_tree.nodes)
concept_rgba = np.array(ci.pixels[:], np.float32).reshape(CH, CW, 4)[::-1].copy()
c256 = np.stack([bilinear(concept_rgba[..., i], *np.meshgrid((np.arange(256) + 0.5) * CW / 256 - 0.5,
                                                             (np.arange(256) + 0.5) * CH / 256 - 0.5))
                 for i in range(4)], -1)
fc256 = edge_feature(c256, 6)


def agreement(yaw_d, pitch_d):
    v = textured_view(yaw_d, pitch_d, 256)
    if v is None:
        return -1.0
    fm = edge_feature(v, 6)
    both = (c256[..., 3] > 0.5) & (v[..., 3] > 0.5)
    return float((fc256 * fm)[both].mean())


sil_yaw, sil_pitch, sil_iou, agree0 = yaw, pitch, iou, None
if has_texture and '--no-refine' not in argv:
    agree0 = agreement(yaw, pitch)
    seen = {(yaw, pitch): agree0}
    for step, span in ((3, 12), (1, 2)):
        y0_, p0_ = max(seen, key=seen.get)
        for dy in range(-span, span + 1, step):
            for dp in range(-span, span + 1, step):
                k = (y0_ + dy, p0_ + dp)
                if k not in seen and abs(k[0] - yaw) <= 14 and abs(k[1] - pitch) <= 14:
                    seen[k] = agreement(*k)
    (ry, rp), agree = max(seen.items(), key=lambda kv: kv[1])
    # a clear peak only: well above the silhouette's camera, and the outline still fitting
    if agree >= 0.08 and agree - agree0 >= 0.04 and score(ry, rp) >= iou - 0.03:
        print(f'CAMERA refined on the texture: yaw {yaw} -> {ry}, pitch {pitch} -> {rp}, '
              f'agreement {agree0:.3f} -> {agree:.3f}', flush=True)
        yaw, pitch, iou = ry, rp, score(ry, rp)
    else:
        agree = agree0
    # (near 0 on most subjects: the image-to-3D model's texture is too soft to share the concept's edges, and the
    # silhouette's camera stays; a face whose texture kept its features reached 0.16)
    print(f'TEXTURE agreement {agree:.3f}', flush=True)


# ——— a warp of the concept along its rows and its columns, onto the model. The image-to-3D model can rebuild parts at
# other heights than the concept (a diving helmet's dome came out taller: its band 50 pixels lower, its portholes 25):
# projected as is, the concept's band and rings were painted beside the model's, doubled. Rows (and columns) of edges
# are matched by dynamic time warping, monotonic, within 8 % of the image: it cannot tear or smear, only slide. Kept
# only where it measurably helps, on a texture that shares the concept's edges at all (agreement 0.06 or more after
# it, and 0.008 above before): on soft generated textures the profiles are noise, and it made a marble bust worse.
def dtw_map(pc, pm, band):
    n = len(pc)
    D = np.full((n + 1, n + 1), 1e18)
    D[0, 0] = 0
    B = np.zeros((n + 1, n + 1), np.int8)
    for i in range(1, n + 1):
        for j in range(max(1, i - band), min(n, i + band) + 1):
            o = (D[i - 1, j - 1], D[i - 1, j] + 0.5, D[i, j - 1] + 0.5)
            k = int(np.argmin(o))
            D[i, j] = (pc[i - 1] - pm[j - 1]) ** 2 + o[k]
            B[i, j] = k
    i, j, pairs = n, n, []
    while i > 0 and j > 0:
        pairs.append((i - 1, j - 1))
        k = B[i, j]
        i, j = (i - 1, j - 1) if k == 0 else ((i - 1, j) if k == 1 else (i, j - 1))
    pairs = np.array(pairs[::-1], np.float64)
    m = np.array([pairs[pairs[:, 1] == jj, 0].mean() if (pairs[:, 1] == jj).any() else np.nan for jj in range(n)])
    ok = ~np.isnan(m)
    m = np.interp(np.arange(n), np.arange(n)[ok], m[ok])
    m = np.convolve(np.pad(m, 8, mode='edge'), np.ones(17) / 17, 'valid')
    return np.maximum.accumulate(m)


def edge_profiles(rgba):
    L = box(rgba[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32), 1)
    gy, gx = np.gradient(L)
    inner = box((rgba[..., 3] > 0.5).astype(np.float32), 4) > 0.999

    def prof(g, axis):
        d = g - box(g, 6)
        e = np.maximum(d / np.sqrt(np.maximum(box(d * d, 6), 0) + 1e-6), 0) * inner
        p = e.sum(axis) / np.maximum(inner.sum(axis), 1)
        p = np.convolve(p, np.ones(5) / 5, 'same')
        return (p - p.mean()) / (p.std() + 1e-6)
    return prof(np.abs(gy), 1), prof(np.abs(gx), 0)


warp = None
if has_texture and '--no-warp' not in argv:
    v256 = textured_view(yaw, pitch, 256)
    if v256 is not None:
        rc, cc = edge_profiles(c256)
        rm, cm_ = edge_profiles(v256)
        fy, fx = dtw_map(rc, rm, 20), dtw_map(cc, cm_, 20)
        gx_, gy_ = np.meshgrid(fx, fy)
        cw = np.stack([bilinear(c256[..., i], gx_, gy_) for i in range(4)], -1)
        fm = edge_feature(v256, 6)
        both = (c256[..., 3] > 0.5) & (v256[..., 3] > 0.5)
        a0 = float((fc256 * fm)[both].mean())
        fcw = edge_feature(cw, 6)
        both = (cw[..., 3] > 0.5) & (v256[..., 3] > 0.5)
        a1 = float((fcw * fm)[both].mean())
        s_ = (np.arange(256) + 0.5)
        shift = max(np.abs((fy - np.arange(256)) * CH / 256).max(), np.abs((fx - np.arange(256)) * CW / 256).max())
        if a1 >= max(0.06, a0 + 0.008):
            warp = {'model_rows': (s_ * CH / 256).round(2).tolist(), 'rows': ((fy + 0.5) * CH / 256).round(2).tolist(),
                    'model_cols': (s_ * CW / 256).round(2).tolist(), 'cols': ((fx + 0.5) * CW / 256).round(2).tolist()}
            print(f'WARP of the concept onto the model, rows and columns, up to {shift:.0f} pixels: agreement '
                  f'{a0:.3f} -> {a1:.3f}', flush=True)
        else:
            print(f'WARP not kept (agreement {a0:.3f} -> {a1:.3f})', flush=True)


def warp_xy(x, y):
    """Model-view position (concept pixels, before the warp) -> concept pixels."""
    if warp is None:
        return x, y
    return np.interp(x, warp['model_cols'], warp['cols']), np.interp(y, warp['model_rows'], warp['rows'])


json.dump({'yaw': yaw, 'pitch': pitch, 'iou': round(iou, 4), 'concept_bbox': [int(x) for x in cb],
           'concept_size': [CW, CH], 'silhouette': {'yaw': sil_yaw, 'pitch': sil_pitch, 'iou': round(sil_iou, 4)},
           'texture_agreement': None if agree0 is None else round(agree, 4), 'warp': warp,
           'note': 'orthographic; yaw 0 = canonical front (-Y), positive = to the left'},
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
    if warp is not None:
        wx, wy = warp_xy(cuv[:, 0] * CW, (1 - cuv[:, 1]) * CH)
        cuv[:, 0], cuv[:, 1] = wx / CW, 1 - wy / CH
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
    if '--exclude-boxes' in argv:
        # concept boxes left to the model's own texture: parts the image-to-3D model rebuilt in relief at other places
        # or sizes than the concept (a diving helmet's portholes, smaller and spaced otherwise); projected, the
        # concept's rings were painted beside the model's, and the portholes read doubled and out of line. The weight
        # fades over 3 % of the concept's subject outside each box (no seam).
        pxy = np.stack([cuv[:, 0] * CW, (1 - cuv[:, 1]) * CH], 1)
        feather = 0.03 * max(cb[2] - cb[0], cb[3] - cb[1])
        for bx0, by0, bx1, by1 in json.load(open(argv[argv.index('--exclude-boxes') + 1])):
            dx = np.maximum(np.maximum(bx0 - pxy[:, 0], pxy[:, 0] - bx1), 0)
            dy = np.maximum(np.maximum(by0 - pxy[:, 1], pxy[:, 1] - by1), 0)
            wgt *= np.clip(np.hypot(dx, dy) / feather, 0, 1)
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
    if os.path.exists(os.path.join(out, 'albedo-proj-raw.png')):
        os.remove(os.path.join(out, 'albedo-proj-raw.png'))      # (material_zones.py's copy of the previous one)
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
