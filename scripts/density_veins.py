"""A density engine: a branching vein network grown inside a panel by space colonisation (the way leaf veins, river
deltas and blood vessels fill a surface). Hundreds of branches, each one different, thick near the roots and thin at
the tips, are produced from a handful of parameters: richness that would take thousands of hand-written decisions.

Why it exists: assets built one scripted feature at a time stayed "simple" every time (about fifteen features where
a professional asset has thousands). The project's richest asset owed its density to a generator (a three-scale
filigree), not to more features written by hand.

Pure Python + NumPy, 2D, in the plane of the panel. Use it from Blender to engrave or inlay the result:

    import density_veins as DV
    net = DV.grow(panel, roots, attractors=500, step=0.0015, influence=0.008, kill=0.0025, seed=3)
    for chain in net.chains(min_points=2):
        # chain.points: [(u, v), ...]; chain.widths: per point, from DV.width_of(...)
        ...

`panel`: a polygon [(u, v), ...] (the area to fill, already shrunk by its margin). `roots`: polylines the network
grows from (a midrib, a ridge, an edge). The network stops where it meets itself (`kill`), so the panel is filled
evenly with rest areas wherever no attractor was placed. `holes`: polygons kept empty (eyes, a medallion).
"""
import math

import numpy as np


def inside(poly, pts):
    """Even-odd test of many points against one polygon."""
    poly = np.asarray(poly, float)
    x, y = pts[:, 0], pts[:, 1]
    res = np.zeros(len(pts), bool)
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        cond = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi + 1e-18) + xi)
        res ^= cond
        j = i
    return res


class Network:
    def __init__(self, pos, parent, is_root):
        self.pos = np.asarray(pos)
        self.parent = np.asarray(parent)
        self.is_root = np.asarray(is_root)
        n = len(self.pos)
        self.children = [[] for _ in range(n)]
        for i, p in enumerate(self.parent):
            if p >= 0:
                self.children[p].append(i)
        # leaves below each node (for vein thickness, as in Murray's law: thicker where more branches drain into it)
        self.load = np.ones(n)
        for i in range(n - 1, -1, -1):
            for c in self.children[i]:
                self.load[i] += self.load[c]

    def width_of(self, i, w_min, w_max, exponent=2.5, load_max=None):
        lm = load_max or self.load[~self.is_root].max()
        t = (self.load[i] ** (1 / exponent) - 1) / max(lm ** (1 / exponent) - 1, 1e-9)
        return w_min + (w_max - w_min) * min(max(t, 0.0), 1.0)

    def chains(self, min_points=2):
        """Polylines from each branching point to the next (or to a tip); roots excluded, but a chain starts at its
        root node so that it connects to what it grew from."""
        out = []
        starts = [i for i in range(len(self.pos)) if not self.is_root[i] and
                  (self.parent[i] < 0 or self.is_root[self.parent[i]] or len(self.children[self.parent[i]]) > 1)]
        for s in starts:
            idx = [self.parent[s]] if self.parent[s] >= 0 else []
            i = s
            while True:
                idx.append(i)
                if len(self.children[i]) != 1:
                    break
                i = self.children[i][0]
            if len(idx) >= min_points:
                out.append(Chain(self, idx))
        return out


class Chain:
    def __init__(self, net, idx):
        self.net = net
        self.idx = idx
        self.points = [tuple(net.pos[i]) for i in idx]

    def smoothed(self, iterations=2):
        """Points relaxed towards their neighbours (ends fixed): growth steps leave small kinks that read as a
        nervous, crack-like line once engraved."""
        P = np.array(self.points, float)
        for _ in range(iterations):
            if len(P) > 2:
                P[1:-1] = 0.25 * P[:-2] + 0.5 * P[1:-1] + 0.25 * P[2:]
        return [tuple(p) for p in P]

    def rank(self):
        """The share of the network that drains through this chain, 0 to 1 (1 for the trunk)."""
        return float(self.net.load[self.idx[1] if len(self.idx) > 1 else self.idx[0]] / self.net.load[~self.net.is_root].max())

    def widths(self, w_min, w_max, exponent=2.5):
        return [self.net.width_of(i, w_min, w_max, exponent) for i in self.idx]

    @property
    def load(self):
        return float(self.net.load[self.idx[-1] if len(self.idx) == 1 else self.idx[1]])


def grow(panel, roots, attractors=500, step=0.0015, influence=0.008, kill=0.0025, seed=1, holes=(),
         max_iterations=400, jitter=0.15, root_spacing=None, bias=(0.0, 0.0)):
    """`bias`: a constant direction added to every growth step (for leaf veins, towards the tip: secondary veins
    then leave the midrib at an acute angle instead of a comb of perpendicular teeth)."""
    rnd = np.random.default_rng(seed)
    panel = np.asarray(panel, float)
    lo, hi = panel.min(0), panel.max(0)
    pts = []
    while len(pts) < attractors:
        cand = lo + rnd.random((attractors * 2, 2)) * (hi - lo)
        ok = inside(panel, cand)
        for h in holes:
            ok &= ~inside(h, cand)
        pts.extend(cand[ok].tolist())
    A = np.array(pts[:attractors])
    # root nodes sampled along the root polylines
    pos, parent, is_root = [], [], []
    rs = root_spacing or step
    for poly in roots:
        poly = np.asarray(poly, float)
        prev = -1
        for a, b in zip(poly[:-1], poly[1:]):
            n = max(1, int(np.linalg.norm(b - a) / rs))
            for k in range(n):
                pos.append(a + (b - a) * k / n)
                parent.append(prev if prev >= 0 else -1)
                is_root.append(True)
                prev = len(pos) - 1
    P = np.array(pos)
    parent = list(parent)
    is_root = list(is_root)
    alive = np.ones(len(A), bool)
    for _ in range(max_iterations):
        if not alive.any():
            break
        Aa = A[alive]
        d = np.linalg.norm(Aa[:, None, :] - P[None, :, :], axis=2)
        nearest = d.argmin(1)
        close = d[np.arange(len(Aa)), nearest] < influence
        if not close.any():
            break
        grow_dir = {}
        for a_i in np.nonzero(close)[0]:
            n_i = nearest[a_i]
            v = Aa[a_i] - P[n_i]
            grow_dir.setdefault(n_i, []).append(v / (np.linalg.norm(v) + 1e-12))
        new = []
        for n_i, vs in grow_dir.items():
            v = np.mean(vs, 0)
            v = v / (np.linalg.norm(v) + 1e-12)
            v = v + np.asarray(bias, float) + rnd.normal(0, jitter, 2)
            v = v / (np.linalg.norm(v) + 1e-12)
            q = P[n_i] + v * step
            if np.min(np.linalg.norm(P - q, axis=1)) < step * 0.5:
                continue
            new.append((q, n_i))
        if not new:
            break
        P = np.vstack([P] + [q[None] for q, _ in new])
        for q, n_i in new:
            parent.append(int(n_i))
            is_root.append(False)
        # attractors reached are removed
        idx_alive = np.nonzero(alive)[0]
        d2 = np.linalg.norm(A[idx_alive][:, None, :] - P[None, -len(new):, :], axis=2).min(1)
        alive[idx_alive[d2 < kill]] = False
    return Network(P, parent, is_root)


def polygon_from_bounds(left, right, v0, v1, n=40):
    """A panel between two boundary functions u = left(v) and u = right(v), from v0 to v1."""
    vs = [v0 + (v1 - v0) * k / n for k in range(n + 1)]
    return [(left(v), v) for v in vs] + [(right(v), v) for v in reversed(vs)]
