"""The hero still, with the light and material recipe that held in the project: one script instead of a new
`hero.py` per job (every test run wrote its own, and dropped half of the recipe).

    blender -b model.blend --python blender_hero_lookdev.py -- --out hero.png \
        --materials "Mask=obsidian,Inlay*=bronze" [--view front|three_quarter] [--size 1920x1080] [--samples 128] \
        [--frame 0.72] [--accent 1.0,0.55,0.25] [--inner 1.0,0.35,0.1,3.0] [--front -Y] [--exposure 0] \
        [--key 12] [--fill 1.5] [--only key,strip-left,...] [--match concept-rgba.png] [--alpha 1] \
        [--imperfections /path/Smudges,/path/Fingerprints]     (scanned breakup on glossy coats)
  A material can also be a scanned PBR set, box-mapped without UVs: --materials "Inlay*=pbr:/path/to/Metal048B".

What it sets up, relative to the subject's bounding box (the subject faces `--front`, default -Y):
- materials by object name pattern (fnmatch): `obsidian` (a coated dielectric, near-black, roughness and a warm soot
  driven by cavity, a fine grain), `bronze` (metal with a green-grey patina in the hollows), `chrome`, `porcelain`
  (glazed white, a little subsurface), `lacquer-red`, `clay`;
- a key: a long soft source above and in front, that models the large planes;
- two tall strip lights at the sides, slightly behind: thin highlights along blades and edges;
- a rim in the accent colour, behind and above: it separates the silhouette from the dark background;
- three long, narrow reflection bands, visible only in reflections: what makes a glossy surface read as glossy;
- `--inner`: a light inside the subject, seen only through its openings (eyes, mouth); it needs a hollow subject.
  For a solid one, put small objects at the bottom of the openings and give them the `ember` preset (a hot core in
  the accent colour): the focal point;
- a near-black gradient background; Standard view transform (AgX turned saturated reds to salmon); PNG RGB, 8 bits,
  no chroma subsampling.
Energies are scaled to the subject's size. Adjust with `--exposure` (stops) before touching the rig. On a
near-black glossy subject, the key's diffuse light alone turned the face grey-brown at 45 W (measured: face 39/255
against 10 for the background); the look comes from the strips, the bands and the rim, and the key stays low.
`--only` keeps a few lights to see each contributor alone, which is how that was found.
Checked on Blender 4.5 (Cycles, Metal GPU when available, else CPU).
"""
import fnmatch
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opts = {'out': 'hero.png', 'materials': '', 'view': 'front', 'size': '1920x1080', 'samples': '128', 'frame': '0.72',
        'accent': '1.0,0.55,0.25', 'inner': '', 'front': '-Y', 'exposure': '0', 'lens': '85'}
i = 0
argv_keys = set()
while i < len(argv):
    opts[argv[i][2:]] = argv[i + 1]
    argv_keys.add(argv[i][2:])
    i += 2
sc = bpy.context.scene
FRONT = {'-Y': Vector((0, -1, 0)), '+Y': Vector((0, 1, 0)), '-X': Vector((-1, 0, 0)), '+X': Vector((1, 0, 0))}[opts['front']]


def vec(s):
    return [float(x) for x in s.split(',')]


# ——— the subject: every visible mesh
meshes = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
lo = Vector((1e9, 1e9, 1e9))
hi = -lo
for o in meshes:
    for c in o.bound_box:
        p = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, p))
        hi = Vector(map(max, hi, p))
C = (lo + hi) / 2
H = max(hi.z - lo.z, 1e-3)
W = max(hi.x - lo.x, hi.y - lo.y)


# ——— materials
def principled(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree, m.node_tree.nodes['Principled BSDF']


def cavity(nt, lo_, hi_):
    """0 in hollows, 1 on ridges (Cycles Pointiness), for roughness and dirt."""
    g = nt.nodes.new('ShaderNodeNewGeometry')
    r = nt.nodes.new('ShaderNodeMapRange')
    r.inputs['From Min'].default_value = lo_
    r.inputs['From Max'].default_value = hi_
    nt.links.new(g.outputs['Pointiness'], r.inputs['Value'])
    return r.outputs['Result']


def grain(nt, b, scale, strength):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 8.0
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = strength
    bump.inputs['Distance'].default_value = 0.0005 * H
    nt.links.new(n.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])


def socket(sockets, name, kind):
    """The socket called `name` of type `kind`. ShaderNodeMix has three 'A', three 'B' and three 'Result' sockets
    (float, vector, colour); `inputs['A']` is the float one, so a colour set through it is silently ignored and the
    mix outputs its default grey. That turned an obsidian base colour mid-grey here."""
    return next(x for x in sockets if x.name == name and x.type == kind)


def mix_rgb(nt, fac, a, b_):
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    socket(mx.inputs, 'A', 'RGBA').default_value = (*a, 1)
    socket(mx.inputs, 'B', 'RGBA').default_value = (*b_, 1)
    nt.links.new(fac, socket(mx.inputs, 'Factor', 'VALUE'))
    return socket(mx.outputs, 'Result', 'RGBA')


def mix_val(nt, fac, a, b_):
    r = nt.nodes.new('ShaderNodeMapRange')
    r.inputs['To Min'].default_value = a
    r.inputs['To Max'].default_value = b_
    nt.links.new(fac, r.inputs['Value'])
    return r.outputs['Result']


def mat_obsidian():
    m, nt, b = principled('obsidian')
    cav = cavity(nt, 0.44, 0.52)
    nt.links.new(mix_rgb(nt, cav, (0.020, 0.010, 0.007), (0.006, 0.006, 0.007)), b.inputs['Base Color'])
    # (the base layer stays sharp too: a base roughness near 0.2 under the coat blurred the key and the strips into
    # a grey sheen over the whole face, and obsidian read as grey plastic)
    nt.links.new(mix_val(nt, cav, 0.30, 0.06), b.inputs['Roughness'])
    b.inputs['Metallic'].default_value = 0.0
    b.inputs['IOR'].default_value = 1.5
    b.inputs['Coat Weight'].default_value = 0.9
    b.inputs['Coat Roughness'].default_value = 0.03
    grain(nt, b, 900.0 / H, 0.06)
    return m


def mat_bronze():
    m, nt, b = principled('bronze')
    cav = cavity(nt, 0.46, 0.53)
    # (darker than new bronze: a pale bronze read as "a yellow stick")
    nt.links.new(mix_rgb(nt, cav, (0.08, 0.17, 0.13), (0.36, 0.22, 0.10)), b.inputs['Base Color'])
    nt.links.new(mix_val(nt, cav, 0.65, 0.28), b.inputs['Roughness'])
    nt.links.new(mix_val(nt, cav, 0.2, 1.0), b.inputs['Metallic'])
    grain(nt, b, 600.0 / H, 0.12)
    return m


def mat_simple(name, color, rough, metal=0.0, coat=0.0, sss=0.0):
    m, nt, b = principled(name)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = 0.03
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (0.01 * H, 0.008 * H, 0.006 * H)
    return m


def mat_ember():
    """A hot core seen through an opening: near-white centre, accent fringe (luminance carries the drawing)."""
    m = bpy.data.materials.new('ember')
    m.use_nodes = True
    nt = m.node_tree
    em = nt.nodes.new('ShaderNodeEmission')
    c = vec(opts['accent'])
    em.inputs['Color'].default_value = (min(1, c[0] * 1.0), min(1, c[1] * 0.8 + 0.2), min(1, c[2] * 0.6 + 0.1), 1)
    em.inputs['Strength'].default_value = 1.6
    nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
    return m


def _box_image(nt, path, scale, colour):
    """An image projected from three axes (box mapping in object space): no UVs needed, little visible seam."""
    import os
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    im.image.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    im.projection = 'BOX'
    im.projection_blend = 0.25
    nt.links.new(mp.outputs['Vector'], im.inputs['Vector'])
    return im


def _maps(folder):
    import glob
    import os
    out = {}
    for key in ('Color', 'Roughness', 'Metalness', 'NormalGL', 'Opacity'):
        hit = glob.glob(os.path.join(folder, f'*_{key}.*'))
        if hit:
            out[key] = hit[0]
    return out


def mat_pbr(name, folder, scale=None, tint=None, rough_mul=1.0):
    """A scanned PBR set (ambientCG or Poly Haven layout: *_Color, *_Roughness, *_Metalness, *_NormalGL), box-mapped.
    `scale`: repeats per metre (default: the subject's height covers about two tiles)."""
    sc_ = scale or 2.0 / H
    mp = _maps(folder)
    m, nt, b = principled(name)
    if 'Color' in mp:
        col = _box_image(nt, mp['Color'], sc_, True).outputs['Color']
        if tint:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            socket(mx.inputs, 'Factor', 'VALUE').default_value = 1.0
            nt.links.new(col, socket(mx.inputs, 'A', 'RGBA'))
            socket(mx.inputs, 'B', 'RGBA').default_value = (*tint, 1)
            col = socket(mx.outputs, 'Result', 'RGBA')
        nt.links.new(col, b.inputs['Base Color'])
    if 'Roughness' in mp:
        r = _box_image(nt, mp['Roughness'], sc_, False)
        mm = nt.nodes.new('ShaderNodeMath')
        mm.operation = 'MULTIPLY'
        mm.inputs[1].default_value = rough_mul
        nt.links.new(r.outputs['Color'], mm.inputs[0])
        nt.links.new(mm.outputs['Value'], b.inputs['Roughness'])
    if 'Metalness' in mp:
        nt.links.new(_box_image(nt, mp['Metalness'], sc_, False).outputs['Color'], b.inputs['Metallic'])
    if 'NormalGL' in mp:
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = 0.6
        nt.links.new(_box_image(nt, mp['NormalGL'], sc_, False).outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    return m


def imperfections(m, folders, amount=float(opts.get("imperfection_amount", 0.22)), scale=None):
    """Breaks up a glossy coat with scanned smudges, fingerprints and dust (their roughness or opacity maps): on a
    near-black glossy surface the reflections then vary across the surface, which is much of what separates a
    crafted, handled object from a perfect CG one."""
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    sc_ = scale or 3.0 / H
    acc = None
    for folder in folders:
        mp = _maps(folder)
        key = 'Roughness' if 'Roughness' in mp else ('Opacity' if 'Opacity' in mp else None)
        if not key:
            continue
        v = _box_image(nt, mp[key], sc_, False).outputs['Color']
        if acc is None:
            acc = v
        else:
            mx = nt.nodes.new('ShaderNodeMath')
            mx.operation = 'MAXIMUM'
            nt.links.new(acc, mx.inputs[0])
            nt.links.new(v, mx.inputs[1])
            acc = mx.outputs['Value']
    if acc is None:
        return m
    for socket_name, base in (('Coat Roughness', b.inputs['Coat Roughness'].default_value), ('Roughness', None)):
        mr = nt.nodes.new('ShaderNodeMapRange')
        nt.links.new(acc, mr.inputs['Value'])
        if base is not None:
            mr.inputs['To Min'].default_value = base
            mr.inputs['To Max'].default_value = base + amount
            nt.links.new(mr.outputs['Result'], b.inputs[socket_name])
        else:
            link = next((l for l in nt.links if l.to_socket == b.inputs['Roughness']), None)
            if link is None:
                continue
            add = nt.nodes.new('ShaderNodeMath')
            add.operation = 'ADD'
            mr.inputs['To Min'].default_value = 0.0
            mr.inputs['To Max'].default_value = amount * 0.6
            nt.links.new(link.from_socket, add.inputs[0])
            nt.links.new(mr.outputs['Result'], add.inputs[1])
            nt.links.new(add.outputs['Value'], b.inputs['Roughness'])
    return m


PRESETS = {
    'obsidian': mat_obsidian, 'bronze': mat_bronze,
    'chrome': lambda: mat_simple('chrome', (0.95, 0.95, 0.96), 0.04, metal=1.0),
    'porcelain': lambda: mat_simple('porcelain', (0.92, 0.90, 0.87), 0.18, coat=0.8, sss=0.15),
    'lacquer-red': lambda: mat_simple('lacquer-red', (0.35, 0.02, 0.015), 0.2, coat=0.9),
    'clay': lambda: mat_simple('clay', (0.5, 0.5, 0.5), 0.6),
    'obsidian-satin': lambda: mat_simple('obsidian-satin', (0.004, 0.004, 0.005), 0.20, coat=0.4),   # (rougher than 0.2 it turned grey under the strips)
    'ember': lambda: mat_ember(),
}
def remap_generated(obj, metal_folder=None, accent_emission=True):
    """Rebuilds the material of a generated model (TRELLIS and the like) from its own base-colour texture: the
    generated albedo is the map of WHERE each material is, not a good material. Saturated warm pixels become metal
    (bronze or gold, from a scanned set if given), the rest a coated near-black obsidian, and bright orange pixels an
    emissive core. Generated albedos come out washed (an obsidian read as silver plastic)."""
    old = obj.active_material
    img = None
    if old and old.use_nodes:
        img = next((n.image for n in old.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image
                    and any(l.to_socket.name == 'Base Color' for l in n.outputs['Color'].links)), None)
    if img is None:
        return False
    m = bpy.data.materials.new('generated-remap')
    m.use_nodes = True
    nt = m.node_tree
    out = nt.nodes['Material Output']
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    uv = nt.nodes.new('ShaderNodeTexImage')
    uv.image = img
    hsv = nt.nodes.new('ShaderNodeSeparateColor')
    hsv.mode = 'HSV'
    nt.links.new(uv.outputs['Color'], hsv.inputs['Color'])

    def ramp(src, a, b):
        r = nt.nodes.new('ShaderNodeMapRange')
        r.inputs['From Min'].default_value = a
        r.inputs['From Max'].default_value = b
        r.interpolation_type = 'SMOOTHSTEP'
        nt.links.new(src, r.inputs['Value'])
        return r.outputs['Result']

    def mul(x, y):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = 'MULTIPLY'
        nt.links.new(x, n.inputs[0])
        nt.links.new(y, n.inputs[1])
        return n.outputs['Value']
    hue = hsv.outputs['Red']
    warm = mul(ramp(hue, 0.02, 0.06), ramp(hue, 0.20, 0.14))        # (hue between orange and yellow)
    metal_mask = mul(mul(warm, ramp(hsv.outputs['Green'], 0.18, 0.35)), ramp(hsv.outputs['Blue'], 0.18, 0.30))
    obs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    obs.inputs['Base Color'].default_value = (0.006, 0.006, 0.007, 1)
    obs.inputs['Roughness'].default_value = 0.12
    obs.inputs['Coat Weight'].default_value = 0.9
    obs.inputs['Coat Roughness'].default_value = 0.03
    if metal_folder:
        met_m = mat_pbr('remap-metal', metal_folder)
        met = met_m.node_tree.nodes['Principled BSDF']
        # (copy the scanned set's nodes into this tree is fiddly; use its colours as constants instead)
    met = nt.nodes.new('ShaderNodeBsdfPrincipled')
    gold = nt.nodes.new('ShaderNodeMix')
    gold.data_type = 'RGBA'
    socket(gold.inputs, 'Factor', 'VALUE').default_value = 0.55
    nt.links.new(uv.outputs['Color'], socket(gold.inputs, 'A', 'RGBA'))
    socket(gold.inputs, 'B', 'RGBA').default_value = (0.42, 0.26, 0.10, 1)
    nt.links.new(socket(gold.outputs, 'Result', 'RGBA'), met.inputs['Base Color'])
    met.inputs['Metallic'].default_value = 1.0
    met.inputs['Roughness'].default_value = 0.30
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(metal_mask, mix.inputs['Fac'])
    nt.links.new(obs.outputs['BSDF'], mix.inputs[1])
    nt.links.new(met.outputs['BSDF'], mix.inputs[2])
    final = mix.outputs['Shader']
    if accent_emission:
        core = mul(mul(ramp(hsv.outputs['Blue'], 0.70, 0.90), ramp(hsv.outputs['Green'], 0.45, 0.65)), warm)
        em = nt.nodes.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = (1.0, 0.45, 0.10, 1)
        em.inputs['Strength'].default_value = 6.0
        add = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(core, add.inputs['Fac'])
        nt.links.new(final, add.inputs[1])
        nt.links.new(em.outputs['Emission'], add.inputs[2])
        final = add.outputs['Shader']
    nt.links.new(final, out.inputs['Surface'])
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return True


if opts.get('remap'):                                  # (--remap 1: rebuild generated materials, see above)
    for o in meshes:
        remap_generated(o)
if opts.get('plan'):                                   # (--plan zones_dir: a generated model's zones, see generation.md)
    import os as _os
    sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'generation'))
    import zone_material
    import json as _json
    import zone_fur
    _zones = _json.load(open(_os.path.join(opts['plan'], 'zones.json')))['zones']
    for o in meshes:
        _albedo = next((n.image for m in o.data.materials if m and m.use_nodes for n in m.node_tree.nodes
                        if n.type == 'TEX_IMAGE' and n.image
                        and any(l.to_socket.name == 'Base Color' for l in n.outputs['Color'].links)), None)
        _proj = _os.path.join(_os.path.abspath(opts['plan']), 'albedo-proj.png')
        if _os.path.exists(_proj):
            _albedo = bpy.data.images.load(_proj, check_existing=True)
        zone_material.apply(o, opts['plan'], H)
        # strands on the zones that ask for them (`"fur": {...}` in the plan; see zone_fur.py)
        if not opts.get('nofur'):
            for _z in _zones:
                if _z.get('fur'):
                    zone_fur.grow(o, opts['plan'], _z, H, _albedo)
    # real eyes (eyes.json from blender_eyes.py): a dome per eye, a drawn iris under a wet cornea, a catchlight
    import zone_eyes
    zone_eyes.build(opts['plan'], H)


made = {}
IMPERF = [f for f in opts.get('imperfections', '').split(',') if f]
for rule in filter(None, opts['materials'].split(',')):
    pat, preset = rule.split('=', 1)
    if preset not in made:
        if preset.startswith('pbr:'):                  # (a scanned set: pbr:/path/to/folder)
            made[preset] = mat_pbr('pbr-' + preset.rsplit('/', 1)[-1], preset[4:])
        else:
            made[preset] = PRESETS[preset]()
        if IMPERF and preset in ('obsidian', 'obsidian-satin', 'lacquer-red', 'porcelain'):
            imperfections(made[preset], IMPERF)
    for o in meshes:
        if fnmatch.fnmatch(o.name, pat):
            o.data.materials.clear()
            o.data.materials.append(made[preset])

# ——— world: a near-black gradient
w = bpy.data.worlds.new('hero-world')
sc.world = w
w.use_nodes = True
nt = w.node_tree
bg = nt.nodes['Background']
grad = nt.nodes.new('ShaderNodeTexGradient')
coord = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ')
ramp = nt.nodes.new('ShaderNodeMapRange')
ramp.inputs['From Min'].default_value = -0.3
ramp.inputs['From Max'].default_value = 0.8
ramp.inputs['To Min'].default_value = 0.002
ramp.inputs['To Max'].default_value = 0.012
nt.links.new(coord.outputs['Generated'], sep.inputs['Vector'])
nt.links.new(sep.outputs['Z'], ramp.inputs['Value'])
nt.links.new(ramp.outputs['Result'], bg.inputs['Strength'])
bg.inputs['Color'].default_value = (0.55, 0.6, 0.7, 1)
# `--reflect-env V`: what glossy rays see is a light studio (V at the top, a fifth of it at the bottom) instead of the
# near-black world; the camera and diffuse light still see the dark world. For chrome and silver: in a black world
# they reflect black (a chrome hair zone came out dark next to a bright silver concept; a soft card in front did not
# change it: the hair faces up and back). Off by default: the obsidian mask's look is a black world with narrow bands.
if float(opts.get('reflect_env', 0)):
    lp = nt.nodes.new('ShaderNodeLightPath')
    studio = nt.nodes.new('ShaderNodeBackground')
    sr = nt.nodes.new('ShaderNodeMapRange')
    sr.inputs['From Min'].default_value = -0.2
    sr.inputs['From Max'].default_value = 0.8
    sr.inputs['To Min'].default_value = 0.2 * float(opts['reflect_env'])
    sr.inputs['To Max'].default_value = float(opts['reflect_env'])
    nt.links.new(sep.outputs['Z'], sr.inputs['Value'])
    nt.links.new(sr.outputs['Result'], studio.inputs['Strength'])
    studio.inputs['Color'].default_value = (0.95, 0.96, 1.0, 1)
    mixw = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(lp.outputs['Is Glossy Ray'], mixw.inputs['Fac'])
    nt.links.new(bg.outputs['Background'], mixw.inputs[1])
    nt.links.new(studio.outputs['Background'], mixw.inputs[2])
    nt.links.new(mixw.outputs['Shader'], nt.nodes['World Output'].inputs['Surface'])


# ——— the rig, in a frame where -Y is the subject's front
right = (-FRONT).cross(Vector((0, 0, 1))).normalized()     # (the viewer's right, as in blender_clay_views.py)
back = -FRONT


def place(name, kind, offset, size=(1.0, 1.0), energy=10.0, color=(1, 1, 1), glossy=True):
    L = bpy.data.lights.new(name, kind)
    L.energy = energy * (H / 0.4) ** 2 * 2 ** float(opts['exposure'])
    L.color = color
    if kind == 'AREA':
        L.shape = 'RECTANGLE'
        L.size, L.size_y = size[0] * H, size[1] * H
    o = bpy.data.objects.new(name, L)
    sc.collection.objects.link(o)
    o.location = C + right * offset[0] * H + back * offset[1] * H + Vector((0, 0, 1)) * offset[2] * H
    o.rotation_euler = (C - o.location).to_track_quat('-Z', 'Y').to_euler()
    o.visible_glossy = glossy
    return o


# (the key is high, so its reflection sits on the upward planes only; on a near-black glossy surface a frontal soft
# box reflected over the whole face and turned obsidian into grey plastic. The fill lights the hollows, never seen in
# reflection.)
# (a narrow key: shown alone, a key 0.45 H deep painted the whole face of a black glossy mask grey; the strips, the
# bands and the rim, each alone, kept it black with crisp lines. A long thin key reflects as a line on upward planes)
place('key', 'AREA', (0.3, -0.9, 2.2), (2.2, 0.10), float(opts.get('key', 12.0)), (1.0, 0.97, 0.93))
place('strip-left', 'AREA', (-1.5, 0.15, 0.2), (0.12, 2.6), 45.0, (0.85, 0.9, 1.0))
place('strip-right', 'AREA', (1.5, 0.45, 0.4), (0.08, 1.6), 18.0, (0.85, 0.9, 1.0))
# (a narrow rim: a 1.2 H square rim painted a convex flank as one matte beige area at three-quarters)
place('rim', 'AREA', (0.9, 1.3, 1.0), (0.15, 1.6), 110.0, tuple(vec(opts['accent'])))
place('fill', 'AREA', (-0.8, -1.4, -0.6), (1.5, 1.5), float(opts.get('fill', 1.5)), (0.8, 0.85, 1.0), glossy=False)


def band(name, offset, size, strength):
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    p = bpy.context.object
    p.name = name
    p.scale = (size[0] * H, size[1] * H, 1)
    p.location = C + right * offset[0] * H + back * offset[1] * H + Vector((0, 0, 1)) * offset[2] * H
    p.rotation_euler = (C - p.location).to_track_quat('Z', 'Y').to_euler()
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    em = m.node_tree.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = strength * 2 ** float(opts['exposure'])
    m.node_tree.links.new(em.outputs['Emission'], m.node_tree.nodes['Material Output'].inputs['Surface'])
    p.data.materials.append(m)
    p.visible_camera = False
    p.visible_diffuse = False
    p.visible_shadow = False


band('band-top', (0.0, -1.3, 1.1), (2.4, 0.05), 6.0)
# `--softbox S`: a large soft card, seen only in reflections, above and in front: what a chrome or silver surface needs
# to read bright (a chrome hair zone reflected only the narrow bands and the dark world, and came out dark where the
# concept showed bright silver). Off by default: on the obsidian mask the narrow bands are the look.
if float(opts.get('softbox', 0)):
    band('band-softbox', (-0.4, -1.4, 1.4), (1.6, 1.1), float(opts['softbox']))
band('band-left', (-1.2, -1.0, 0.3), (0.05, 2.4), 4.0)
band('band-right', (1.3, -0.8, 0.0), (0.04, 2.0), 3.0)
if opts['inner']:
    r, g, b_, e = vec(opts['inner'])
    L = bpy.data.lights.new('inner', 'POINT')
    L.energy = e * (H / 0.4) ** 2
    L.color = (r, g, b_)
    L.shadow_soft_size = 0.05 * H
    o = bpy.data.objects.new('inner', L)
    sc.collection.objects.link(o)
    o.location = C + back * 0.15 * W

# ——— each ember gets a small warm light just in front of it: it lights the walls of its opening (a gradient from the
# hot core to a dark rim; a flat emissive almond alone read as a sticker)
for o in meshes:
    if o.data.materials and o.data.materials[0] is made.get('ember'):
        cc = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
        L = bpy.data.lights.new(f'ember-light-{o.name}', 'POINT')
        L.energy = 0.6 * (H / 0.4) ** 2
        L.color = tuple(vec(opts['accent']))
        L.shadow_soft_size = 0.004 * H
        lo_ = bpy.data.objects.new(L.name, L)
        sc.collection.objects.link(lo_)
        lo_.location = cc + FRONT * 0.012 * H

# ——— `--only key,band-top`: keep only these lights and bands (to see one contributor alone when a look is wrong)
if opts.get('only'):
    keep = set(opts['only'].split(','))
    for o in list(sc.objects):
        if (o.type == 'LIGHT' or o.name.startswith('band-')) and o.name not in keep:
            bpy.data.objects.remove(o, do_unlink=True)

# ——— camera
cam = bpy.data.objects.new('hero-cam', bpy.data.cameras.new('hero-cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = float(opts['lens'])
cam.data.sensor_fit = 'VERTICAL'
cam.data.sensor_height = 24.0
az = {'front': 0.0, 'three_quarter': 35.0}[opts['view']]
el = {'front': 2.0, 'three_quarter': 8.0}[opts['view']]
d = (FRONT * math.cos(math.radians(az)) + right * math.sin(math.radians(az))) * math.cos(math.radians(el)) \
    + Vector((0, 0, math.sin(math.radians(el))))
dist = H / float(opts['frame']) / 2 / math.tan(math.atan(12.0 / cam.data.lens))
cam.location = C + d.normalized() * dist
cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.clip_start = dist * 0.01
cam.data.clip_end = dist * 10
if opts.get('plan'):
    import zone_eyes as _ze
    for _cl in _ze.catchlight(opts['plan'], H, cam.location):
        for _m in _cl.data.materials:
            for _n in _m.node_tree.nodes:
                if _n.type == 'EMISSION':
                    _n.inputs['Strength'].default_value *= 2 ** float(opts['exposure'])

# ——— render
wd, ht = (int(v) for v in opts['size'].split('x'))
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
    sc.cycles.device = 'GPU'
except Exception:
    sc.cycles.device = 'CPU'
sc.cycles.samples = int(opts['samples'])
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = wd, ht, 100
sc.render.film_transparent = bool(opts.get('alpha'))    # (--alpha 1: the subject's own alpha, for measurements)
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA' if opts.get('alpha') else 'RGB'
sc.render.image_settings.color_depth = '8'
# ——— `--match concept-rgba.png`: exposure matched to the chosen concept. The rig was calibrated on a near-black glossy
# mask: a bronze bell came out burnt at its default level and a fitted rule on the zones failed on it. Small previews
# measure the subject's mean linear luminance inside its alpha against the concept's (inside its alpha too), and the
# lights and reflection bands are scaled until they agree within 0.2 stop (emissive surfaces are not scaled, as in
# the engine). The final exposure is printed: pass it with --exposure to other views so that they match.
if opts.get('match'):
    import numpy as _np
    import os as _os
    import tempfile as _tf

    def _lum(path):
        im = bpy.data.images.load(_os.path.abspath(path))
        px = _np.array(im.pixels[:], _np.float32).reshape(-1, 4)
        bpy.data.images.remove(im)
        lin = _np.where(px[:, :3] <= 0.04045, px[:, :3] / 12.92, ((px[:, :3] + 0.055) / 1.055) ** 2.4)
        lum = lin @ _np.array([0.2126, 0.7152, 0.0722], _np.float32)
        m = px[:, 3] > 0.5
        return float(lum[m].mean()) if m.any() else 0.0

    def _scale(f):
        for o in sc.objects:
            if o.type == 'LIGHT':
                o.data.energy *= f
            elif o.name.startswith('band-'):
                for m in o.data.materials:
                    for n in m.node_tree.nodes:
                        if n.type == 'EMISSION':
                            n.inputs['Strength'].default_value *= f
    target = _lum(opts['match'])
    keep = (sc.render.resolution_x, sc.render.resolution_y, sc.cycles.samples, sc.render.film_transparent,
            sc.render.image_settings.color_mode)
    sc.render.resolution_x = sc.render.resolution_y = 320
    sc.cycles.samples = 16
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = 'RGBA'
    tmp = _os.path.join(_tf.gettempdir(), f'lookdev-match-{_os.getpid()}.png')
    stops = float(opts['exposure'])
    for _k in range(4):
        sc.render.filepath = tmp
        bpy.ops.render.render(write_still=True)
        got = _lum(tmp)
        step = max(-3.0, min(3.0, math.log2(max(target, 1e-4) / max(got, 1e-4))))
        print(f'MATCH concept {target:.3f}, preview {got:.3f}, step {step:+.2f}', flush=True)
        if abs(step) < 0.2:
            break
        _scale(2 ** step)
        stops += step
    sc.render.resolution_x, sc.render.resolution_y, sc.cycles.samples, sc.render.film_transparent, \
        sc.render.image_settings.color_mode = keep
    opts['exposure'] = f'{stops:.2f}'
print('EXPOSURE', opts['exposure'], flush=True)
sc.render.filepath = opts['out']
bpy.ops.render.render(write_still=True)
print('HERO', opts['out'], flush=True)
