"""Read the lines of a form from its surface (a crease, a ridge, a convex edge), fitted smooth and laid on the surface,
ready to be used as stroke paths by `blender_sculpt_strokes.py`.

    blender -b model.blend --python surface_lines.py -- --object Head --spec lines.json --out curves.json

The spec (JSON):

    {"view": {"center": [0, -0.012, 0], "direction": [0, 1, 0], "up": [0, 0, 1]},
     "grid": {"u": [-0.034, 0.034], "v": [-0.020, 0.020], "step": 0.00025},
     "lines": [
       {"name": "mouth line", "kind": "deepest", "band": [-0.007, 0.007],
        "trim": {"fraction": 0.25, "max_u": 0.032}},
       {"name": "upper border", "kind": "most_forward", "relative_to": "mouth line", "band": [0.0015, 0.011]},
       {"name": "lower border", "kind": "most_convex", "relative_to": "mouth line", "band": [-0.011, -0.0015],
        "below_forward": true},
       {"name": "under-lip fold", "kind": "most_concave", "relative_to": "lower border", "band": [-0.014, -0.002]}
     ]}

- `u` runs across the view (right), `v` up the view; both in metres from `center`. The script ray-casts a depth map
  along `direction` at `step` spacing and, for every column `u`, finds the line inside its band of `v`:
  `deepest` (furthest along the view: a crease, a mouth line), `most_forward` (nearest: a lip's front, a ridge),
  `most_convex` (sharpest outward turn: an edge), `most_concave` (sharpest inward turn: a fold).
- `relative_to` makes the band relative to another line, column by column. With `below_forward`, the band starts
  below the most forward point inside it (the convex turn under a lower lip, not its front).
- `trim` keeps only the columns where the line is still a feature: its depth contrast (how far it stands out from
  the surface 1.5 mm on either side) stays above `fraction` of the contrast over the central third (the mouth
  corners are where the mouth line stops being a crease). Contrast, unlike curvature, does not depend on the mesh
  density. It is capped (`cap`, 5 mm by default, in scene units): where a mouth is slightly open, rays pass through
  the slit and measure a false crease ten centimetres deep. The other lines are cut
  to the same span when they are `relative_to` it.
- Every line is fitted with a polynomial (`degree`, default 6) before output: raw detections zigzag, and strokes laid
  along a zigzag read as a segmented contour.

Lines that run up the view (a philtrum column) are read by turning `up` so that they run across it.
Output: {"lines": {name: {"points": [[x, y, z], ...], "u": [...], "v": [...]}}} in world space.
Checked headless on Blender 4.5 against hand-tuned landmarks of a lower face.
"""
import json
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def depth_map(obj, center, direction, up, u_range, v_range, step):
    d = Vector(direction).normalized()
    upv = (Vector(up) - d * Vector(up).dot(d)).normalized()
    right = upv.cross(d).normalized()                  # (looking along d with upv up, this points to the right)
    c = Vector(center)
    us = np.arange(u_range[0], u_range[1] + step / 2, step)
    vs = np.arange(v_range[0], v_range[1] + step / 2, step)
    depth = np.full((len(vs), len(us)), np.nan)
    for j, v in enumerate(vs):
        for i, u in enumerate(us):
            o = c + right * u + upv * v - d * 0.5
            hit = cast(obj, o, d)
            if hit is not None:
                depth[j, i] = (hit - o).dot(d) - 0.5
    return us, vs, depth, (c, d, upv, right)


_BVH = {}


def cast(obj, origin, direction):
    """Ray-cast in world space against the evaluated mesh (the tree is built in object space)."""
    if obj.name not in _BVH:
        _BVH[obj.name] = BVHTree.FromObject(obj, bpy.context.evaluated_depsgraph_get())
    m = obj.matrix_world
    inv = m.inverted()
    hit = _BVH[obj.name].ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized(), 10.0)
    return None if hit[0] is None else m @ hit[0]


def smooth(a, n=5):
    k = np.ones(n) / n
    return np.convolve(np.pad(a, n // 2, mode='edge'), k, mode='valid')


def find_line(kind, us, vs, depth, lo, hi, below_forward=False, cap=0.005):
    forward = -depth                                     # (how far the surface comes towards the viewer)
    d2 = np.gradient(np.gradient(forward, axis=0), axis=0)
    v_out, curv = np.full(len(us), np.nan), np.zeros(len(us))
    for i in range(len(us)):
        lo_i, hi_i = lo[i], hi[i]
        if below_forward:
            m0 = (vs >= lo_i) & (vs <= hi_i)
            if not m0.any() or np.all(np.isnan(forward[m0, i])):
                continue
            jf = np.nanargmax(np.where(m0, forward[:, i], np.nan))
            hi_i = vs[jf] - (vs[1] - vs[0]) * 3
        m = (vs >= lo_i) & (vs <= hi_i)
        if not m.any():
            continue
        col = {'deepest': -forward[:, i], 'most_forward': forward[:, i],
               'most_convex': -d2[:, i], 'most_concave': d2[:, i]}[kind]
        col = np.where(m, col, np.nan)
        if np.all(np.isnan(col)):
            continue
        j = np.nanargmax(col)
        v_out[i] = vs[j]
        # (contrast: how much the line stands out from the surface 1.5 mm above and below it, in metres; unlike
        # curvature it does not depend on the mesh density)
        k = max(1, int(round(0.0015 / (vs[1] - vs[0]))))
        a, b = forward[max(j - k, 0), i], forward[min(j + k, len(vs) - 1), i]
        # (capped: where lips part, a ray goes through the slit and finds a false 'crease' 10 cm deep)
        curv[i] = min(abs(forward[j, i] - 0.5 * (a + b)), cap) if np.isfinite(a) and np.isfinite(b) else 0.0
    return v_out, curv


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    opts = {argv[k][2:]: argv[k + 1] for k in range(0, len(argv), 2)}
    spec = json.load(open(opts['spec']))
    obj = bpy.data.objects[opts['object']]
    view, grid = spec['view'], spec['grid']
    us, vs, depth, (c, d, upv, right) = depth_map(obj, view['center'], view.get('direction', (0, 1, 0)),
                                                   view.get('up', (0, 0, 1)), grid['u'], grid['v'], grid.get('step', 0.00025))
    lines, spans = {}, {}
    for L in spec['lines']:
        lo_b, hi_b = L['band']
        if 'relative_to' in L:
            ref = lines[L['relative_to']]['v_raw']
            lo, hi = ref + lo_b, ref + hi_b
        else:
            lo, hi = np.full(len(us), lo_b), np.full(len(us), hi_b)
        v, curv = find_line(L['kind'], us, vs, depth, lo, hi, L.get('below_forward', False),
                            L.get('trim', {}).get('cap', 0.005))
        v = smooth(np.where(np.isnan(v), np.nanmedian(v), v), 9)
        span = np.isfinite(v)
        if 'trim' in L:
            t = L['trim']
            ac = smooth(np.abs(curv), 9)
            ci = len(us) // 2
            # (the reference is the median over the central third: a sharp notch right at the centre would
            # otherwise set the bar too high and cut the line short)
            ref = np.median(ac[len(us) // 3: 2 * len(us) // 3])
            keep = (ac > t.get('fraction', 0.25) * ref) & (np.abs(us) <= t.get('max_u', np.inf))
            i0 = ci - np.argmax(~keep[ci::-1]) if (~keep[ci::-1]).any() else 0
            i1 = ci + np.argmax(~keep[ci:]) - 1 if (~keep[ci:]).any() else len(us) - 1
            span = np.zeros(len(us), bool)
            span[i0:i1 + 1] = True
        if 'relative_to' in L and L['relative_to'] in spans:
            span &= spans[L['relative_to']]
        spans[L['name']] = span
        uu, vv = us[span], v[span]
        if len(uu) > L.get('degree', 6) + 2:
            vv = np.polyval(np.polyfit(uu, vv, L.get('degree', 6)), uu)
        # (lay the line on the surface; a point whose depth jumps away from its neighbours went through a gap, such
        # as a parted mouth, and is put back at the neighbours' depth: otherwise the path zigzags in depth, grows ten
        # times longer and the stroke lands its dabs in the wrong places)
        origins = [c + right * float(u_) + upv * float(v_) - d * 0.5 for u_, v_ in zip(uu, vv)]

        def depth_at(o):
            h = cast(obj, o, d)
            return np.nan if h is None else (h - o).dot(d)
        dep = np.array([depth_at(o) for o in origins])
        side = np.array([np.nanmean([depth_at(o + upv * 0.0015), depth_at(o - upv * 0.0015)]) for o in origins])
        jump = L.get('max_jump', 0.002)
        dep = np.where(np.isfinite(dep), np.clip(dep, side - jump, side + jump), side)
        pts = [list(o + d * float(t)) for o, t in zip(origins, dep) if np.isfinite(t)]
        full = np.full(len(us), np.nan)
        full[span] = vv
        lines[L['name']] = {'points': pts, 'u': uu.tolist(), 'v': vv.tolist(),
                            'v_raw': np.where(span, full, v)}
        print('LINE', L['name'], len(pts), 'points', 'u', round(float(uu.min()), 4) if len(uu) else None,
              round(float(uu.max()), 4) if len(uu) else None, flush=True)
    out = {'lines': {k: {kk: vv for kk, vv in val.items() if kk != 'v_raw'} for k, val in lines.items()}}
    json.dump(out, open(opts['out'], 'w'))


if __name__ == '__main__':
    main()
