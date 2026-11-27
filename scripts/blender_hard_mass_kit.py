"""A kit for sculpted hard forms (masks, idols, helmets, carved heads): one fused mass with real planes, carved with
exact booleans. It generalises the method that produced the project's best asset (an obsidian mask judged good by
its owner) after welded primitives and height fields had failed. Import it from a headless Blender script:

    import sys; sys.path.insert(0, '<skill>/scripts'); import blender_hard_mass_kit as K

The order of work, as for a sculptor:
1. A designed base volume, drawn as profiles: `loft(...)` (half-width, front profile, depth and squareness along
   the height). Not an ellipsoid: an egg with blades stuck on read as an egg with plates; the base must already
   carry the planes. Not a height field over a flat plane either: it has no volume from the side.
   `Skin(base)` then places every later piece relative to its surface (`skin.at(x, z, offset)`).
2. Faceted volumes added along the forms: `ridge(skin, path, width, height)` (two planes that rise from the skin to
   a crest and die into it again: a brow, a cheekbone, a nose keel), `band(sections)` (the convex hull of each pair of
   neighbouring sections, for shapes of your own), `prism(poly, y0, y1)` (a cut or a step), `terrace(...)`.
3. `fuse(pieces, voxel)`: one surface by voxel remesh, then a light Laplacian smooth (fillets). This is what turns
   "a set of plates" into one carved object.
4. `carve(mass, cutters)` and `add_exact(mass, pieces)`: exact booleans for crisp edges (eye slits, a cleft, steps,
   grooves). `guard=True` refuses a cut that removes more than `max_loss` of the volume (a self-intersecting cutter
   once deleted most of a mass).
5. `sharpen(mass, angle)`: keep shading sharp on edges above `angle`.
6. The tertiary level, last: `groove(...)` engraved lines that thin out at their ends, `inlay(...)` metal filaments
   set in them. Dense inside a panel, smooth outside; sized in pixels at the hero framing.
Materials and light come after the clay passes from three views (`blender_hero_lookdev.py`).

Units are metres; the subject faces -Y, up is +Z (Blender's front view). Checked on Blender 4.5 headless.

What this kit does not do: design. A second mask built with it in five rounds (an ellipsoid with blades, a profile
loft with blades, carved ridges, chiselled planes) stayed far below the project's mask, which took days of rounds
with the owner choosing at each gate. The tools remove known failures; the design comes from decisions taken with
the user on rough clay variants (see the design gate in SKILL.md).
"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _collection(name='kit'):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def from_bmesh(name, bm, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    (coll or _collection()).objects.link(o)
    return o


def apply_all(obj):
    """Apply every modifier of `obj` (evaluated mesh becomes its data)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
    obj.modifiers.clear()
    old = obj.data
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def volume(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v = bm.calc_volume(signed=False)
    bm.free()
    return v


class Skin:
    """Ray-cast access to the surface of a base volume, seen from the front (-Y)."""

    def __init__(self, obj):
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(obj.evaluated_get(dg))
        me.transform(obj.matrix_world)
        self.bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        bpy.data.meshes.remove(me)

    def y(self, x, z, default=None):
        """Depth of the surface at (x, z), seen from the front; `default` if the ray misses."""
        h = self.bvh.ray_cast(Vector((x, -10.0, z)), Vector((0, 1, 0)))
        return h[0].y if h[0] is not None else default

    def at(self, x, z, offset=0.0, strict=False):
        """A point at (x, z) on the skin, moved `offset` metres along Y (negative: in front of the skin). Past the
        silhouette (no surface under (x, z)), the depth of the nearest surface point is used, unless `strict`."""
        y = self.y(x, z)
        if y is None:
            if strict:
                raise ValueError(f'the skin is not under ({x:.3f}, {z:.3f})')
            near = self.bvh.find_nearest(Vector((x, 0.0, z)))[0]
            if near is None:
                raise ValueError(f'no surface near ({x:.3f}, {z:.3f})')
            y = near.y
        return Vector((x, y + offset, z))


def curve(points, t):
    """Catmull-Rom interpolation of (t, value) pairs, increasing in t; constant beyond the ends."""
    ts = [p[0] for p in points]
    vs = [p[1] for p in points]
    if t <= ts[0]:
        return vs[0]
    if t >= ts[-1]:
        return vs[-1]
    i = max(k for k in range(len(ts) - 1) if ts[k] <= t)
    u = (t - ts[i]) / (ts[i + 1] - ts[i])
    p0 = vs[i - 1] if i > 0 else 2 * vs[i] - vs[i + 1]
    p1, p2 = vs[i], vs[i + 1]
    p3 = vs[i + 2] if i + 2 < len(vs) else 2 * vs[i + 1] - vs[i]
    return 0.5 * (2 * p1 + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def loft(name, z0, z1, width, front, depth, squareness, n=128, sections=160, coll=None):
    """The designed base volume of a face-like form, drawn as profiles, the way a designer draws sections.
    Horizontal sections from height z0 to z1; at each height z, a superellipse in (x, y):
      - `width(z)`: half-width; `front(z)`: the y of the front surface (its profile in side view: brow, cheek, chin);
      - `depth(z)`: from the front to the back; `squareness(z)`: the superellipse exponent (2 round, 3 to 4 flat
        planes with turned edges: what made a face read as carved rather than as an egg).
    Each profile is a list of (z, value), interpolated by Catmull-Rom. The ends are closed."""
    bm = bmesh.new()
    rings = []
    for i in range(sections + 1):
        z = z0 + (z1 - z0) * i / sections
        w, yf, d, e = curve(width, z), curve(front, z), curve(depth, z), curve(squareness, z)
        yc = yf + d / 2
        ring = []
        for k in range(n):
            t = 2 * math.pi * k / n
            c, s_ = math.cos(t), math.sin(t)
            x = w * math.copysign(abs(c) ** (2 / e), c)
            y = yc - (d / 2) * math.copysign(abs(s_) ** (2 / e), s_)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((A[k], A[j], B[j], B[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = from_bmesh(name, bm, coll)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def hull(name, points, coll=None):
    bm = bmesh.new()
    vs = [bm.verts.new(Vector(p)) for p in points]
    bmesh.ops.convex_hull(bm, input=vs)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return from_bmesh(name, bm, coll)


def band(name, sections, coll=None):
    """A faceted volume along a path: the convex hull of each pair of neighbouring sections (lists of points)."""
    return [hull(f'{name}-{i}', list(sections[i]) + list(sections[i + 1]), coll) for i in range(len(sections) - 1)]


def ridge(name, skin, path, width, height, crest=0.5, sink=0.02, taper=(0.25, 0.25), coll=None):
    """A carved ridge along `path` [(x, z), ...] on the skin: each section is a foot on the skin on either side, a
    crest raised `height` in front of the skin (towards -Y), and a point `sink` inside the mass to close the hull.
    `width` and `height` are numbers or functions of t in [0, 1] along the path; `crest` places the crest between
    the two feet (0.5 in the middle; lower or higher for an asymmetric blade, such as a brow that overhangs).
    The two planes die into the skin at the feet, so the ridge reads as carved from the mass. A slab with side walls
    stuck on a surface read as "a plate stuck on an egg", even after a voxel fuse. `taper` (start, end), fractions of
    the path: the height falls to zero over them (smoothstep), so the ridge grows out of the surface and dies into it;
    a ridge cut off at full height at its ends read as a bar laid on the face. Use 0 for an end that must stay sharp."""
    import numpy as np
    pts = [Vector((x, 0.0, z)) for x, z in path]
    secs = []
    for i, p in enumerate(pts):
        t = i / max(len(pts) - 1, 1)
        a = pts[max(i - 1, 0)]
        b_ = pts[min(i + 1, len(pts) - 1)]
        tang = (b_ - a)
        tang = Vector((tang.x, 0.0, tang.z)).normalized()
        side = Vector((-tang.z, 0.0, tang.x))            # (in the (x, z) plane, across the path)
        w = width(t) if callable(width) else width
        h = height(t) if callable(height) else height
        for frac, tt in ((taper[0], t), (taper[1], 1 - t)):
            if frac > 0:
                u = min(max(tt / frac, 0.0), 1.0)
                h *= u * u * (3 - 2 * u)
        c = crest(t) if callable(crest) else crest
        f1 = p + side * w * (1 - c) * 2
        f2 = p - side * w * c * 2
        cr = p
        secs.append([skin.at(f1.x, f1.z, 0.0005), skin.at(f2.x, f2.z, 0.0005), skin.at(cr.x, cr.z, -h),
                     skin.at(cr.x, cr.z, sink)])
    return band(name, secs, coll)


def facet(name, point, normal, size_u, size_v, depth=0.5, up=(0, 0, 1), coll=None):
    """A planar cutter: a box whose inner face lies on the plane through `point` with outward `normal`, `size_u` by
    `size_v` across it, `depth` outward. Carved from a mass, it takes off a flat facet with crisp edges: the knapping
    or chisel stroke that divides a face into a few large planes (forehead, two cheek planes, the two sides of a
    chin) before any detail."""
    n = Vector(normal).normalized()
    u = Vector(up).cross(n)
    if u.length < 1e-6:
        u = Vector((1, 0, 0)).cross(n)
    u.normalize()
    v = n.cross(u)
    c = Vector(point) + n * (depth / 2)
    bm = bmesh.new()
    corners = []
    for su in (-1, 1):
        for sv in (-1, 1):
            for sn in (-1, 1):
                corners.append(bm.verts.new(c + u * su * size_u / 2 + v * sv * size_v / 2 + n * sn * depth / 2))
    bmesh.ops.convex_hull(bm, input=corners)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return from_bmesh(name, bm, coll)


def _along(skin, path, width, offset_front, offset_back, taper):
    """Sections across a path laid on the skin: a narrow quad from `offset_front` to `offset_back` (Y offsets from
    the skin; negative is in front), `width(t)` wide, narrowing to a point over the `taper` fractions at the ends."""
    pts = [Vector((x, 0.0, z)) for x, z in path]
    secs = []
    for i, p in enumerate(pts):
        t = i / max(len(pts) - 1, 1)
        a = pts[max(i - 1, 0)]
        b_ = pts[min(i + 1, len(pts) - 1)]
        tang = Vector(((b_ - a).x, 0.0, (b_ - a).z)).normalized()
        side = Vector((-tang.z, 0.0, tang.x))
        w = width(t) if callable(width) else width
        for frac, tt in ((taper[0], t), (taper[1], 1 - t)):
            if frac > 0:
                u = min(max(tt / frac, 0.0), 1.0)
                w *= 0.15 + 0.85 * u * u * (3 - 2 * u)
        q1, q2 = p + side * w / 2, p - side * w / 2
        secs.append([skin.at(q1.x, q1.z, offset_front), skin.at(q2.x, q2.z, offset_front),
                     skin.at(q1.x, q1.z, offset_back), skin.at(q2.x, q2.z, offset_back)])
    return secs


def groove(name, skin, path, width, depth, taper=(0.2, 0.3), coll=None):
    """An engraved line along `path` [(x, z), ...]: a cutter `width` wide reaching `depth` under the skin, that thins
    out at its ends (an engraver's stroke, not a uniform tube). Carve it with `carve`."""
    return band(name, _along(skin, path, width, -0.01, depth, taper), coll)


def inlay(name, skin, path, width, depth, recess=0.0003, taper=(0.2, 0.3), voxel=0.0003, coll=None):
    """A metal filament set in a groove of the same path: from `recess` under the skin down to `depth`, slightly
    narrower than the groove, fused into one object (give it its own material)."""
    secs = _along(skin, path, width, recess, depth, taper)
    return fuse(name, band(name + '-p', secs, coll), voxel=voxel, smooth_iterations=0)


def _resample(path, n):
    import numpy as np
    P = np.asarray(path, float)
    L = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    t = np.linspace(0, L[-1], n)
    return [(float(np.interp(x, L, P[:, 0])), float(np.interp(x, L, P[:, 1]))) for x in t]


def plate(name, skin, path, width, offset=0.0008, thickness=0.004, crown=None, n_along=80, n_across=16,
          min_width=0.0006, coll=None):
    """A clean piece that sits on the skin: a quad grid along `path` [(x, z), ...] and across it, its back face on
    the skin (`offset` behind it: seated, not floating), its front face `thickness` in front, side walls all round.
    `width(t)` is the full width at t in [0, 1] along the path, or a pair (left(t), right(t)) for an asymmetric piece;
    `thickness(t)` may vary; `crown(u, t)` (u in [-1, 1] across) adds a forward profile (a keel, a dome).
    This is how to build in layers without the voxel fuse, whose lumps showed in every reflection: each piece keeps
    analytic, tense surfaces, and `finish()` gives all of them the same crisp bevel."""
    pts = [Vector((x, 0.0, z)) for x, z in _resample(path, n_along)]
    front, back = [], []
    for i, p in enumerate(pts):
        t = i / (len(pts) - 1)
        a, b_ = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        tang = Vector(((b_ - a).x, 0.0, (b_ - a).z)).normalized()
        side = Vector((tang.z, 0.0, -tang.x))           # (to the right of the path, seen from the front)
        if isinstance(width, tuple):
            wl, wr = width[0](t), width[1](t)
        else:
            wl = wr = (width(t) if callable(width) else width) / 2
        if wl + wr < min_width:
            k = min_width / max(wl + wr, 1e-9)
            wl, wr = wl * k if wl > 0 else min_width / 2, wr * k if wr > 0 else min_width / 2
        th = thickness(t) if callable(thickness) else thickness
        rf, rb = [], []
        for j in range(n_across + 1):
            u = -1 + 2 * j / n_across
            q = p + side * (u * (wr if u > 0 else wl))
            bk = skin.at(q.x, q.z, offset)
            c = crown(u, t) if crown else 0.0
            rb.append(bk)
            rf.append(Vector((bk.x, bk.y - th - c, bk.z)))
        front.append(rf)
        back.append(rb)
    bm = bmesh.new()
    F = [[bm.verts.new(v) for v in row] for row in front]
    B = [[bm.verts.new(v) for v in row] for row in back]
    na, nc = len(F), len(F[0])
    for i in range(na - 1):
        for j in range(nc - 1):
            bm.faces.new((F[i][j], F[i][j + 1], F[i + 1][j + 1], F[i + 1][j]))
            bm.faces.new((B[i][j], B[i + 1][j], B[i + 1][j + 1], B[i][j + 1]))
    for i in range(na - 1):                             # (side walls along the two long edges)
        bm.faces.new((F[i][0], F[i + 1][0], B[i + 1][0], B[i][0]))
        bm.faces.new((F[i][-1], B[i][-1], B[i + 1][-1], F[i + 1][-1]))
    for j in range(nc - 1):                             # (end walls)
        bm.faces.new((F[0][j], B[0][j], B[0][j + 1], F[0][j + 1]))
        bm.faces.new((F[-1][j], F[-1][j + 1], B[-1][j + 1], B[-1][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = from_bmesh(name, bm, coll)
    for f in o.data.polygons:
        f.use_smooth = True
    return o


def finish(obj, width=0.0006, angle_deg=30, segments=3):
    """The same crisp bevel on every edge sharper than `angle_deg`, with hardened normals: flat faces stay flat and
    a thin line of light runs along each edge. Consistent bevels across pieces are a large part of what reads as
    finished; mixed soft and jagged edges read as cheap."""
    bv = obj.modifiers.new('finish', 'BEVEL')
    bv.limit_method = 'ANGLE'
    bv.angle_limit = math.radians(angle_deg)
    bv.width = width
    bv.segments = segments
    bv.harden_normals = True
    bv.miter_outer = 'MITER_ARC'
    apply_all(obj)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def prism(name, poly, y0, y1, coll=None):
    """A prism of a polygon of the (x, z) plane, from depth y0 to y1 (a cut, a step)."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in poly]
    b = [bm.verts.new((x, y1, z)) for x, z in poly]
    n = len(poly)
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return from_bmesh(name, bm, coll)


def terrace(name, outer, inner, y0, y1, coll=None):
    """A ring (outer minus inner polygon, same vertex count) from y0 to y1: a stepped socket, a rim."""
    bm = bmesh.new()
    n = len(outer)
    E0 = [bm.verts.new((x, y0, z)) for x, z in outer]
    E1 = [bm.verts.new((x, y1, z)) for x, z in outer]
    I0 = [bm.verts.new((x, y0, z)) for x, z in inner]
    I1 = [bm.verts.new((x, y1, z)) for x, z in inner]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((E0[i], E0[j], I0[j], I0[i]))
        bm.faces.new((E1[j], E1[i], I1[i], I1[j]))
        bm.faces.new((E0[j], E0[i], E1[i], E1[j]))
        bm.faces.new((I0[i], I0[j], I1[j], I1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return from_bmesh(name, bm, coll)


def almond(cx, cz, a, b, tilt=0.0, n=32, point=0.5):
    """An almond outline (eye slit, socket) in the (x, z) plane: half-axes a, b; `point` sharpens the ends."""
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = a * math.cos(t)
        z = b * math.sin(t) * (1 - point * abs(math.cos(t)) ** 2.5)
        out.append((cx + x * math.cos(tilt) - z * math.sin(tilt), cz + x * math.sin(tilt) + z * math.cos(tilt)))
    return out


def scaled(poly, k):
    """A polygon scaled about its centroid by `k` (k > 1 grows it)."""
    cx = sum(p[0] for p in poly) / len(poly)
    cz = sum(p[1] for p in poly) / len(poly)
    return [(cx + (x - cx) * k, cz + (z - cz) * k) for x, z in poly]


def mirror(points):
    return [(-p[0],) + tuple(p[1:]) for p in points]


def fuse(name, pieces, voxel, smooth_iterations=3, smooth_lambda=0.4, keep=False):
    """Join `pieces` into one mesh, voxel-remesh it into a single closed surface, smooth it a little."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in pieces:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    mass = from_bmesh(name, bm)
    rm = mass.modifiers.new('voxels', 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = voxel
    if smooth_iterations:
        ls = mass.modifiers.new('smooth', 'LAPLACIANSMOOTH')
        ls.iterations = smooth_iterations
        ls.lambda_factor = smooth_lambda
        ls.use_volume_preserve = True
    apply_all(mass)
    if not keep:
        for o in pieces:
            bpy.data.objects.remove(o, do_unlink=True)
    return mass


def _boolean(mass, pieces, operation, guard, max_loss, label):
    coll = bpy.data.collections.new(f'{label}-{mass.name}')
    bpy.context.scene.collection.children.link(coll)
    for o in pieces:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        coll.objects.link(o)
    before = volume(mass)
    md = mass.modifiers.new(label, 'BOOLEAN')
    md.operation = operation
    md.operand_type = 'COLLECTION'
    md.collection = coll
    md.solver = 'EXACT'
    md.use_self = True
    md.use_hole_tolerant = True
    keep_data = mass.data.copy()
    apply_all(mass)
    after = volume(mass)
    coll.hide_render = True
    coll.hide_viewport = True
    if guard and operation == 'DIFFERENCE' and before > 0 and (before - after) / before > max_loss:
        old = mass.data
        mass.data = keep_data
        bpy.data.meshes.remove(old)
        raise RuntimeError(f'{label}: the cut removed {100 * (before - after) / before:.0f} % of the volume '
                           f'(limit {100 * max_loss:.0f} %); check the cutters (closed, outward normals)')
    bpy.data.meshes.remove(keep_data)
    # (the cutters are deleted: left hidden in the scene, they still counted in the framing of the clay views)
    for o in list(coll.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(coll)
    return mass


def carve(mass, cutters, guard=True, max_loss=0.25):
    """Exact boolean difference with every cutter (eye slits, clefts, steps, grooves)."""
    return _boolean(mass, cutters, 'DIFFERENCE', guard, max_loss, 'carve')


def add_exact(mass, pieces):
    """Exact boolean union, for pieces that must keep crisp edges where they meet the mass."""
    return _boolean(mass, pieces, 'UNION', False, 1.0, 'add')


def sharpen(mass, angle_deg=35):
    for p in mass.data.polygons:
        p.use_smooth = True
    mass.data.set_sharp_from_angle(angle=math.radians(angle_deg))
    return mass
