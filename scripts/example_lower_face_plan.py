"""Worked example: from the lines read by `surface_lines.py` on a lower face to a stroke plan for
`blender_sculpt_strokes.py`. A starting point to adapt and duel, not a recipe: replayed as is on the same base by a
fresh agent it was rejected, and the agent's softer second plan won. This is the plan that won a blind duel against an artist's base mesh (and the owner's
blind pick), written so it can be adapted to another zone.

    python3 example_lower_face_plan.py curves.json plan.json [--center 0,-0.012,-0.004] [--asym 0.06] [--seed 7]

Input: the output of `surface_lines.py` with the lines "mouth line", "upper border", "lower border" and
"under-lip fold" (see the spec in `references/sculpt-brushes.md`). The face looks along +y, up is +z, x across, in
metres. Output: the JSON plan, in a sculptor's order: planes, edges, hollows, polish. Left and right strokes differ a
little (`--asym`), because a perfectly mirrored result is the first thing a reviewer calls automatic.
Pure Python (no NumPy needed).
"""
import json
import random
import sys


def lerp(a, b, t):
    return [a[k] + (b[k] - a[k]) * t for k in range(3)]


def resample(points, n):
    """`n` points evenly spaced along a polyline."""
    if len(points) < 2:
        return points
    d = [0.0]
    for a, b in zip(points, points[1:]):
        d.append(d[-1] + sum((a[k] - b[k]) ** 2 for k in range(3)) ** 0.5)
    out, j = [], 0
    for i in range(n):
        s = d[-1] * i / (n - 1)
        while j < len(d) - 2 and d[j + 1] < s:
            j += 1
        t = 0 if d[j + 1] == d[j] else (s - d[j]) / (d[j + 1] - d[j])
        out.append(lerp(points[j], points[j + 1], t))
    return out


def offset(points, dz=0.0, dy=0.0):
    return [[p[0], p[1] + dy, p[2] + dz] for p in points]


def at_x(points, x):
    """The point of a line nearest to a given x (lines run across the face)."""
    return min(points, key=lambda p: abs(p[0] - x))


def trim(points, frac):
    k = int(len(points) * frac)
    return points[k:len(points) - k] if k else points


def main():
    args = sys.argv[1:]
    curves, out = args[0], args[1]
    opts = {args[i][2:]: args[i + 1] for i in range(2, len(args) - 1, 2)}
    rnd = random.Random(int(opts.get('seed', 7)))
    asym = float(opts.get('asym', 0.06))
    lines = {k: v['points'] for k, v in json.load(open(curves))['lines'].items()}
    mouth, upper, lower, fold = (lines[k] for k in ('mouth line', 'upper border', 'lower border', 'under-lip fold'))
    xs = [p[0] for p in mouth]
    cx = (min(xs) + max(xs)) / 2
    # the vermilion edge used for strokes: from the mouth line at the corners to the border in the middle
    n = len(upper)
    edge = []
    for i, (m, u) in enumerate(zip(resample(mouth, n), upper)):
        w = min(i, n - 1 - i) / 12
        w = min(1.0, w)
        edge.append(lerp(m, u, 0.25 + 0.75 * w))
    strokes = []

    def add(name, brush, pts, radius, strength, invert=False, side=0):
        j = 1 + (rnd.uniform(-asym, asym) if side else 0)
        strokes.append({'name': name, 'brush': brush, 'radius_mm': round(radius * j, 3),
                        'strength': round(strength * j, 3), 'invert': invert, 'points': pts})

    # 1. planes: the two planes of the upper lip either side of the philtrum; the front of the chin
    for s in (-1, 1):
        x = cx + s * 0.0075
        b = at_x(upper, x)
        add(f'upper lip plane {s:+d}', 'Flatten/Contrast',
            [[x - s * 0.002, b[1] - 0.004, b[2] + 0.004], [x + s * 0.002, b[1] - 0.004, b[2] + 0.006]], 2.5, 0.35, side=s)
    f0 = at_x(fold, cx)
    add('chin front', 'Flatten/Contrast', [[cx - 0.008, f0[1] - 0.004, f0[2] - 0.029], [cx + 0.008, f0[1] - 0.004, f0[2] - 0.029]], 5.0, 0.3)
    # 2. edges: flatten the skin just above the vermilion edge, then pinch the edge (no crease: it digs a trench)
    k = max(1, len(edge) // 12)
    add('skin above the edge', 'Flatten/Contrast', offset(edge[k:-k], dz=0.0016), 1.6, 0.22)
    add('vermilion edge', 'Pinch/Magnify', edge, 1.0, 0.25)
    for s in (-1, 1):
        x0 = cx + s * 0.0042
        b = at_x(upper, x0)
        add(f'philtrum column {s:+d}', 'Clay Strips', [[x0, b[1], b[2] + 0.0008], [cx + s * 0.0033, b[1] + 0.002, b[2] + 0.010]], 2.0, 0.12, side=s)
    # 3. hollows: the corners, the fold under the lower lip (wide and soft, then smoothed)
    for s, c in ((-1, mouth[0]), (1, mouth[-1])):
        if (c[0] - cx) * s < 0:
            c = mouth[-1] if s == -1 else mouth[0]
        add(f'corner {s:+d}', 'Clay', [c, [c[0] + s * 0.0025, c[1], c[2] - 0.0005]], 1.4, 0.2, invert=True, side=s)
    add('under-lip fold', 'Clay', fold, 4.0, 0.12, invert=True)
    add('under-lip fold, polish', 'Smooth', fold, 3.0, 0.25)
    # 4. polish: the lower lip a little fuller; its lower edge stays soft
    mid = [lerp(m, l, 0.45) for m, l in zip(resample(mouth, len(lower)), lower)]
    add('lower lip, fuller', 'Inflate/Deflate', trim(mid, 0.1), 2.5, 0.12)
    add('lower edge, soft', 'Smooth', lower, 1.5, 0.3)
    center = [float(v) for v in opts.get('center', f'{cx},-0.012,-0.004').split(',')]
    json.dump({'view': {'target': center, 'direction': [0, 1, 0], 'height': 0.075, 'lens': 100}, 'strokes': strokes},
              open(out, 'w'))
    print('PLAN', len(strokes), 'strokes ->', out)


if __name__ == '__main__':
    main()
