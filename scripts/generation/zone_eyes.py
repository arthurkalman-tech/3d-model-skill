"""Builds the eyes of `eyes.json` (from blender_eyes.py) in a Blender scene: one dome per eye, with a drawn iris and
pupil under a wet cornea, and a small catchlight card seen only in reflections.

    import zone_eyes; zone_eyes.build(zones_dir, height)

The shading, from the dome's own coordinates (0 at the centre, 1 at the rim of the iris): radial fibres in the iris
colour, a lighter ring around the pupil, a dark limbal ring at the rim, the pupil (round, or a vertical slit), and
a clear coat of roughness 0.02: the coat is what catches the light as a wet eye does.
"""
import json
import math
import os

import bpy
from mathutils import Matrix, Vector


def _socket(sockets, name, kind):
    return next(x for x in sockets if x.name == name and x.type == kind)


def _material(e, zdir=None):
    if e.get('texture') and zdir:
        return _material_texture(e, zdir)
    m = bpy.data.materials.new('eye')
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links
    b = nt.nodes['Principled BSDF']
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'eye_uv'
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    L.new(at.outputs['Vector'], sep.inputs['Vector'])

    def math_(op, a, bb=None, v=None):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = op
        for i, x in enumerate((a, bb)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs['Value']
    X, Y = sep.outputs['X'], sep.outputs['Y']
    r = math_('SQRT', math_('ADD', math_('MULTIPLY', X, X), math_('MULTIPLY', Y, Y)))
    ang = math_('ARCTAN2', Y, X)
    p = e['pupil_size']
    if e['pupil'] == 'slit':
        pr = math_('SQRT', math_('ADD', math_('MULTIPLY', math_('DIVIDE', X, 0.28 * p), math_('DIVIDE', X, 0.28 * p)),
                                 math_('MULTIPLY', math_('DIVIDE', Y, 1.9 * p), math_('DIVIDE', Y, 1.9 * p))))
    else:
        pr = math_('DIVIDE', r, p)
    pupil = nt.nodes.new('ShaderNodeMapRange')
    pupil.inputs['From Min'].default_value = 1.08
    pupil.inputs['From Max'].default_value = 0.92
    pupil.interpolation_type = 'SMOOTHSTEP'
    L.new(pr, pupil.inputs['Value'])
    # radial fibres: noise on (angle, radius)
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    L.new(math_('MULTIPLY', ang, 6.0), comb.inputs['X'])
    L.new(math_('MULTIPLY', r, 1.2), comb.inputs['Y'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 3.0
    nz.inputs['Detail'].default_value = 6.0
    L.new(comb.outputs['Vector'], nz.inputs['Vector'])
    fib = math_('ADD', math_('MULTIPLY', nz.outputs['Fac'], 0.9), 0.55)
    limb = nt.nodes.new('ShaderNodeMapRange')            # 1 inside, 0.25 at the rim
    limb.inputs['From Min'].default_value = 0.72
    limb.inputs['From Max'].default_value = 1.0
    limb.inputs['To Min'].default_value = 1.0
    limb.inputs['To Max'].default_value = 0.22
    L.new(r, limb.inputs['Value'])
    collar = nt.nodes.new('ShaderNodeMapRange')          # lighter just outside the pupil
    collar.inputs['From Min'].default_value = p
    collar.inputs['From Max'].default_value = p + 0.25
    collar.inputs['To Min'].default_value = 1.45
    collar.inputs['To Max'].default_value = 1.0
    L.new(r, collar.inputs['Value'])
    k = math_('MULTIPLY', math_('MULTIPLY', fib, limb.outputs['Result']), collar.outputs['Result'])
    iris = nt.nodes.new('ShaderNodeRGB')
    iris.outputs[0].default_value = (*e['iris'], 1)
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.blend_type = 'MULTIPLY'
    _socket(mx.inputs, 'Factor', 'VALUE').default_value = 1.0
    L.new(iris.outputs[0], _socket(mx.inputs, 'A', 'RGBA'))
    cmb = nt.nodes.new('ShaderNodeCombineColor')
    for ch in ('Red', 'Green', 'Blue'):
        L.new(k, cmb.inputs[ch])
    L.new(cmb.outputs['Color'], _socket(mx.inputs, 'B', 'RGBA'))
    lid = nt.nodes.new('ShaderNodeMapRange')            # the dark eyelid line around the iris (r 0.98 to 1.15)
    lid.inputs['From Min'].default_value = 0.96
    lid.inputs['From Max'].default_value = 1.02
    lid.interpolation_type = 'SMOOTHSTEP'
    L.new(r, lid.inputs['Value'])
    pupil_or_lid = math_('MAXIMUM', pupil.outputs['Result'], lid.outputs['Result'])
    final = nt.nodes.new('ShaderNodeMix')
    final.data_type = 'RGBA'
    L.new(pupil_or_lid, _socket(final.inputs, 'Factor', 'VALUE'))
    L.new(_socket(mx.outputs, 'Result', 'RGBA'), _socket(final.inputs, 'A', 'RGBA'))
    _socket(final.inputs, 'B', 'RGBA').default_value = (0.004, 0.003, 0.003, 1)
    L.new(_socket(final.outputs, 'Result', 'RGBA'), b.inputs['Base Color'])
    # a little light of its own in the iris (not in the pupil): painted eyes in the concepts glow; at the hero
    # exposure a purely lit iris read as a dull brown disc
    iris_only = math_('MULTIPLY', math_('SUBTRACT', 1.0, pupil_or_lid), k)
    em = nt.nodes.new('ShaderNodeMix')
    em.data_type = 'RGBA'
    L.new(iris_only, _socket(em.inputs, 'Factor', 'VALUE'))
    _socket(em.inputs, 'A', 'RGBA').default_value = (0, 0, 0, 1)
    L.new(iris.outputs[0], _socket(em.inputs, 'B', 'RGBA'))
    L.new(_socket(em.outputs, 'Result', 'RGBA'), b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = float(e.get('glow', 0.6))
    b.inputs['Roughness'].default_value = 0.45
    b.inputs['Coat Weight'].default_value = 1.0
    b.inputs['Coat Roughness'].default_value = 0.02
    b.inputs['Coat IOR'].default_value = 1.376
    b.inputs['Subsurface Weight'].default_value = 0.0
    return m


def _material_texture(e, zdir):
    """The concept's own eye as the dome's colour, a wet cornea (clear coat 0.02) over it, a little of its light."""
    m = bpy.data.materials.new('eye')
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links
    b = nt.nodes['Principled BSDF']
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'eye_uv'
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (0.5 / 1.15, 0.5 / 1.15, 1)
    mp.inputs['Location'].default_value = (0.5, 0.5, 0)
    L.new(at.outputs['Vector'], mp.inputs['Vector'])
    tx = nt.nodes.new('ShaderNodeTexImage')
    tx.image = bpy.data.images.load(os.path.join(os.path.abspath(zdir), e['texture']), check_existing=True)
    tx.extension = 'EXTEND'
    L.new(mp.outputs['Vector'], tx.inputs['Vector'])
    L.new(tx.outputs['Color'], b.inputs['Base Color'])
    L.new(tx.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = float(e.get('glow', 0.25))
    b.inputs['Roughness'].default_value = 0.5
    b.inputs['Coat Weight'].default_value = 1.0
    b.inputs['Coat Roughness'].default_value = 0.02
    b.inputs['Coat IOR'].default_value = 1.376
    return m


def lid_geometry(e, rings=8, segs=64):
    """The eyelid: a thin rounded rim hugging the eye, from radius 0.93 to 1.13 of the eye (0.86 on top: the upper
    lid hoods it a little), standing `lid` x its radius above the dome at its crest (more on top). A broad ring out
    to 1.42, textured with the concept's surroundings, read as dark crescents and a pasted patch on a furred wolf.
    Returns vertices (x, y, z in the eye's frame), eye_uv and faces."""
    verts, uvs, faces = [], [], []
    b, lidk = e['bulge'], e.get('lid', 0.3)
    r0 = max(e['rx'], e['ry'])
    dome = lambda r: b * (1 - min(r, 1.15) ** 2 / 1.3225)
    for i in range(rings + 1):
        t = i / rings
        for j in range(segs):
            a = 2 * math.pi * j / segs
            top = max(0.0, math.sin(a))
            rin = 0.93 - 0.07 * top
            rr = rin + (1.13 - rin) * t
            x, y = rr * math.cos(a), rr * math.sin(a)
            z = dome(rr) + 0.01 * r0 + lidk * r0 * (0.35 + 0.65 * top) * math.sin(math.pi * t) ** 0.7
            verts.append((x * e['rx'], y * e['ry'], z))
            uvs.append((rr * math.cos(a), rr * math.sin(a), 0))
            if i:
                a0, a1 = (i - 1) * segs + j, (i - 1) * segs + (j + 1) % segs
                b0, b1 = i * segs + j, i * segs + (j + 1) % segs
                faces.append((a0, a1, b1, b0))
    return verts, uvs, faces


def _lid(e, k, zdir):
    verts, uvs, faces = lid_geometry(e)
    me = bpy.data.meshes.new(f'lid-{k}')
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(f'lid-{k}', me)
    bpy.context.scene.collection.objects.link(ob)
    u, v, n = Vector(e['u']), Vector(e['v']), Vector(e['look'])
    M = Matrix((u, v, n)).transposed().to_4x4()
    M.translation = Vector(e['centre'])
    ob.matrix_world = M
    m = bpy.data.materials.new('lid')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*e.get('lid_colour', [0.012, 0.010, 0.009]), 1)
    b.inputs['Roughness'].default_value = 0.45
    b.inputs['Coat Weight'].default_value = 0.5          # (a moist lid edge)
    b.inputs['Coat Roughness'].default_value = 0.1
    me.materials.append(m)
    return ob


def build(zdir, height, catchlight=True):
    path = os.path.join(zdir, 'eyes.json')
    if not os.path.exists(path):
        return []
    eyes = json.load(open(path))['eyes']
    objs = []
    for k, e in enumerate(eyes):
        R_, S = 23, 64
        verts, uvs, faces = [], [], []
        for i in range(R_ + 1):
            rr = 1.15 * i / R_
            for j in range(S):
                a = 2 * math.pi * j / S
                x, y = rr * math.cos(a), rr * math.sin(a)
                verts.append((x * e['rx'], y * e['ry'], e['bulge'] * (1 - min(rr, 1.15) ** 2 / 1.3225)))
                uvs.append((x, y, 0))
                if i and j < S:
                    a0, a1 = (i - 1) * S + j, (i - 1) * S + (j + 1) % S
                    b0, b1 = i * S + j, i * S + (j + 1) % S
                    faces.append((a0, b0, b1, a1))
        me = bpy.data.meshes.new(f'eye-{k}')
        me.from_pydata(verts, [], faces)
        at = me.attributes.new('eye_uv', 'FLOAT_VECTOR', 'POINT')
        at.data.foreach_set('vector', [c for uv in uvs for c in uv])
        for p in me.polygons:
            p.use_smooth = True
        if e.get('texture') and e.get('lid', 0) > 0:
            # (off by default: a broad textured ring read as dark crescents and a pasted patch on a furred wolf, a
            # thin rim did not show; the concept's own eyelid line, in the texture, read best)
            lid = _lid(e, k, zdir)
            if lid is not None:
                objs.append(lid)
        ob = bpy.data.objects.new(f'eye-{k}', me)
        bpy.context.scene.collection.objects.link(ob)
        u, v, n = Vector(e['u']), Vector(e['v']), Vector(e['look'])
        M = Matrix((u, v, n)).transposed().to_4x4()
        M.translation = Vector(e['centre'])
        ob.matrix_world = M
        me.materials.append(_material(e, zdir))
        objs.append(ob)
    if False and catchlight and eyes:
        # a small square card above the camera, seen only in reflections: the eyes' catchlight
        cen = sum((Vector(e['centre']) for e in eyes), Vector()) / len(eyes)
        look = sum((Vector(e['look']) for e in eyes), Vector()).normalized()
        bpy.ops.mesh.primitive_plane_add(size=0.18 * height)
        p = bpy.context.object
        p.name = 'band-eye-catchlight'
        p.location = cen + (look + Vector((0, 0, 0.6))).normalized() * 1.2 * height
        p.rotation_euler = (cen - p.location).to_track_quat('Z', 'Y').to_euler()
        m = bpy.data.materials.new('catchlight')
        m.use_nodes = True
        em = m.node_tree.nodes.new('ShaderNodeEmission')
        em.inputs['Strength'].default_value = 25.0
        m.node_tree.links.new(em.outputs['Emission'], m.node_tree.nodes['Material Output'].inputs['Surface'])
        p.data.materials.append(m)
        p.visible_camera = False
        p.visible_diffuse = False
        p.visible_shadow = False
    print(f'EYES built: {len(objs)}', flush=True)
    return objs


def catchlight(zdir, height, cam_location):
    """One small card per eye, seen only in reflections, placed so that its reflection lands on the upper part of the
    eye's dome as seen from the camera: the catchlight. (One card above the subject was reflected in no eye: an
    eye on the side of a head turns its dome away from it.)"""
    path = os.path.join(zdir, 'eyes.json')
    if not os.path.exists(path):
        return []
    cards = []
    for k, e in enumerate(json.load(open(path))['eyes']):
        c, look, u, v = Vector(e['centre']), Vector(e['look']), Vector(e['u']), Vector(e['v'])
        to_cam = (Vector(cam_location) - c).normalized()
        if to_cam.dot(look) < 0.05:
            continue                                # an eye turned away from the camera
        n_p = (look + v * 0.32 - u * 0.15).normalized()     # upper part of the dome, a little towards its back
        refl = (2 * n_p.dot(to_cam) * n_p - to_cam).normalized()
        bpy.ops.mesh.primitive_plane_add(size=0.06 * height)
        p = bpy.context.object
        p.name = f'band-eye-catchlight-{k}'
        p.location = c + refl * 0.6 * height
        p.rotation_euler = (c - p.location).to_track_quat('Z', 'Y').to_euler()
        m = bpy.data.materials.new('catchlight')
        m.use_nodes = True
        em = m.node_tree.nodes.new('ShaderNodeEmission')
        em.inputs['Strength'].default_value = 400.0
        m.node_tree.links.new(em.outputs['Emission'], m.node_tree.nodes['Material Output'].inputs['Surface'])
        p.data.materials.append(m)
        p.visible_camera = False
        p.visible_diffuse = False
        p.visible_shadow = False
        cards.append(p)
    return cards
