"""Build a generated model's material in Blender from its zone masks and the looks table (`looks.json`).

Used by `blender_hero_lookdev.py --plan <zones_dir>`; it can also be imported on its own:

    import zone_material; zone_material.apply(obj, zones_dir, height)

Each zone of `zones_dir/zones.json` becomes one shader (a Principled BSDF set from its look, with the zone's own
overrides), weighted by its mask `zone-<name>.png` in the model's UV space. Painted zones (a glowing core) go on top.
The generated albedo and metal-roughness maps are used where a look asks for them (`"base": "albedo"`, `"rough":
"map"`). Cavity terms use Cycles' Pointiness, which needs a dense mesh (a generated mesh is).
"""
import json
import os

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))


def _socket(sockets, name, kind):
    return next(x for x in sockets if x.name == name and x.type == kind)


def projected_mask(nt, proj, image):
    """A painted zone's mask, projected from its view onto the surface (world position), times the facing and
    near-half tests. Returns the value socket (0 to 1)."""
    L = nt.links
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    L.new(geo.outputs['Position'], sep.inputs['Vector'])
    S, C = proj['S'], proj['C']

    def lin(src, scale, offset):
        m1 = nt.nodes.new('ShaderNodeMath')
        m1.operation = 'MULTIPLY_ADD'
        m1.inputs[1].default_value = scale
        m1.inputs[2].default_value = offset
        L.new(src, m1.inputs[0])
        return m1.outputs['Value']
    hc = C[0] if proj['h'] == 'X' else C[1]
    uu = lin(sep.outputs[proj['h']], proj['sign'] / S, 0.5 - proj['sign'] * hc / S)
    vv = lin(sep.outputs['Z'], 1 / S, 0.5 - C[2] / S)
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    L.new(uu, comb.inputs['X'])
    L.new(vv, comb.inputs['Y'])
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = image
    image.colorspace_settings.name = 'Non-Color'
    tex.extension = 'CLIP'
    L.new(comb.outputs['Vector'], tex.inputs['Vector'])
    dot = nt.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = tuple(-x for x in proj['look'])
    L.new(geo.outputs['Normal'], dot.inputs[0])
    gt = nt.nodes.new('ShaderNodeMath')
    gt.operation = 'GREATER_THAN'
    gt.inputs[1].default_value = proj['facing']
    L.new(dot.outputs['Value'], gt.inputs[0])
    val = nt.nodes.new('ShaderNodeMath')
    val.operation = 'MULTIPLY'
    L.new(tex.outputs['Color'], val.inputs[0])
    L.new(gt.outputs['Value'], val.inputs[1])
    out = val.outputs['Value']
    if proj.get('front_half', True):
        dpos = nt.nodes.new('ShaderNodeVectorMath')
        dpos.operation = 'DOT_PRODUCT'
        dpos.inputs[1].default_value = tuple(proj['look'])
        L.new(geo.outputs['Position'], dpos.inputs[0])
        lt = nt.nodes.new('ShaderNodeMath')
        lt.operation = 'LESS_THAN'
        lt.inputs[1].default_value = sum(a * b for a, b in zip(C, proj['look']))
        L.new(dpos.outputs['Value'], lt.inputs[0])
        m2 = nt.nodes.new('ShaderNodeMath')
        m2.operation = 'MULTIPLY'
        L.new(out, m2.inputs[0])
        L.new(lt.outputs['Value'], m2.inputs[1])
        out = m2.outputs['Value']
    return out


def apply(obj, zdir, height, looks_path=None):
    looks = json.load(open(looks_path or os.path.join(HERE, 'looks.json')))
    rep = json.load(open(os.path.join(zdir, 'zones.json')))
    old = obj.active_material
    albedo = mr = None
    if old and old.use_nodes:
        for n in old.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                to = {l.to_socket.name for l in n.outputs['Color'].links}
                if 'Base Color' in to:
                    albedo = n.image
                elif n.image.colorspace_settings.name == 'Non-Color' or to & {'Roughness', 'Metallic', 'Color'}:
                    mr = mr or n.image
    proj = os.path.join(os.path.abspath(zdir), 'albedo-proj.png')
    if os.path.exists(proj):                      # (the concept projected onto the model, see blender_concept_camera.py)
        albedo = bpy.data.images.load(proj, check_existing=True)
    m = bpy.data.materials.new('zones')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    L = nt.links

    def tex(img, colour):
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = img
        if not colour:
            img.colorspace_settings.name = 'Non-Color'
        return t
    alb = tex(albedo, True) if albedo else None
    mrt = tex(mr, False) if mr else None
    mr_sep = None
    if mrt:
        mr_sep = nt.nodes.new('ShaderNodeSeparateColor')
        L.new(mrt.outputs['Color'], mr_sep.inputs['Color'])
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    cav_r = nt.nodes.new('ShaderNodeMapRange')         # 0 in hollows, 1 on ridges
    cav_r.inputs['From Min'].default_value = 0.45
    cav_r.inputs['From Max'].default_value = 0.53
    L.new(geo.outputs['Pointiness'], cav_r.inputs['Value'])
    cav = cav_r.outputs['Result']

    def const_rgb(c):
        n = nt.nodes.new('ShaderNodeRGB')
        n.outputs[0].default_value = (*c[:3], 1)
        return n.outputs[0]

    def mix_rgb(fac, a, b, blend='MIX', fac_value=None):
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = blend
        if fac is None:
            _socket(mx.inputs, 'Factor', 'VALUE').default_value = fac_value
        else:
            L.new(fac, _socket(mx.inputs, 'Factor', 'VALUE'))
        L.new(a, _socket(mx.inputs, 'A', 'RGBA'))
        L.new(b, _socket(mx.inputs, 'B', 'RGBA'))
        return _socket(mx.outputs, 'Result', 'RGBA')

    def shader(look, mask=None):
        b = nt.nodes.new('ShaderNodeBsdfPrincipled')
        base = look.get('base', 'albedo')
        if base == 'albedo' and alb:
            hsv = nt.nodes.new('ShaderNodeHueSaturation')
            hsv.inputs['Saturation'].default_value = look.get('saturation', 1.0)
            hsv.inputs['Value'].default_value = look.get('value', 1.0)
            L.new(alb.outputs['Color'], hsv.inputs['Color'])
            col = hsv.outputs['Color']
        else:
            c = base if isinstance(base, list) else [0.5, 0.5, 0.5]
            col = const_rgb(c)
            if alb and look.get('albedo_mix'):
                # keep the generated texture's variation (multiply by its value, normalised around 1)
                bw = nt.nodes.new('ShaderNodeRGBToBW')
                L.new(alb.outputs['Color'], bw.inputs['Color'])
                k = nt.nodes.new('ShaderNodeMapRange')
                k.inputs['From Min'].default_value = 0.0
                k.inputs['From Max'].default_value = 0.6
                k.inputs['To Min'].default_value = 1 - look['albedo_mix']
                k.inputs['To Max'].default_value = 1 + look['albedo_mix']
                L.new(bw.outputs['Val'], k.inputs['Value'])
                comb = nt.nodes.new('ShaderNodeCombineColor')
                for ch in ('Red', 'Green', 'Blue'):
                    L.new(k.outputs['Result'], comb.inputs[ch])
                col = mix_rgb(None, col, comb.outputs['Color'], 'MULTIPLY', 1.0)
        if look.get('tint'):
            col = mix_rgb(None, col, const_rgb(look['tint']), 'MULTIPLY', 1.0)
        if look.get('cavity_tint'):
            inv = nt.nodes.new('ShaderNodeMath')
            inv.operation = 'SUBTRACT'
            inv.inputs[0].default_value = 1.0
            L.new(cav, inv.inputs[1])
            col = mix_rgb(inv.outputs['Value'], col, mix_rgb(None, col, const_rgb(look['cavity_tint']), 'MULTIPLY', 1.0))
        wear = None
        if look.get('edge_wear'):
            # worn edges: on the ridges (cavity near 1), the colour, metal and roughness move to the bare metal
            ew = look['edge_wear']
            wr = nt.nodes.new('ShaderNodeMapRange')
            wr.inputs['From Min'].default_value = ew.get('from', 0.6)
            wr.inputs['From Max'].default_value = 1.0
            wr.inputs['To Max'].default_value = ew.get('amount', 0.8)
            wr.interpolation_type = 'SMOOTHSTEP'
            L.new(cav, wr.inputs['Value'])
            wear = wr.outputs['Result']
            col = mix_rgb(wear, col, const_rgb(ew.get('color', [0.45, 0.32, 0.16])))
        L.new(col, b.inputs['Base Color'])
        r = look.get('rough', 0.5)
        if r == 'map' and mr_sep:
            L.new(mr_sep.outputs['Green'], b.inputs['Roughness'])
        elif isinstance(r, list):
            rr = nt.nodes.new('ShaderNodeMapRange')
            rr.inputs['To Min'].default_value = r[1]      # hollow
            rr.inputs['To Max'].default_value = r[0]      # ridge
            L.new(cav, rr.inputs['Value'])
            L.new(rr.outputs['Result'], b.inputs['Roughness'])
        else:
            b.inputs['Roughness'].default_value = float(r) if r != 'map' else 0.5
        mt = look.get('metal', 0)
        if mt == 'map' and mr_sep:
            L.new(mr_sep.outputs['Blue'], b.inputs['Metallic'])
        else:
            b.inputs['Metallic'].default_value = float(mt) if mt != 'map' else 0.0
        if wear is not None:
            for sock, val in (('Metallic', 1.0), ('Roughness', 0.25)):
                link = next((l for l in nt.links if l.to_socket == b.inputs[sock]), None)
                mv = nt.nodes.new('ShaderNodeMix')
                mv.data_type = 'FLOAT'
                L.new(wear, _socket(mv.inputs, 'Factor', 'VALUE'))
                if link:
                    L.new(link.from_socket, _socket(mv.inputs, 'A', 'VALUE'))
                else:
                    _socket(mv.inputs, 'A', 'VALUE').default_value = b.inputs[sock].default_value
                _socket(mv.inputs, 'B', 'VALUE').default_value = val
                L.new(_socket(mv.outputs, 'Result', 'VALUE'), b.inputs[sock])
        b.inputs['Coat Weight'].default_value = look.get('coat', 0.0)
        b.inputs['Coat Roughness'].default_value = look.get('coat_rough', 0.03)
        if look.get('sss'):
            b.inputs['Subsurface Weight'].default_value = look['sss']
            b.inputs['Subsurface Radius'].default_value = (0.01 * height, 0.006 * height, 0.004 * height)
        if look.get('sheen'):
            b.inputs['Sheen Weight'].default_value = look['sheen']
        if look.get('specular') is not None:
            # (a matte fleece barely reflects: at the default 0.5 a black hood mirrored the softboxes as grey satin,
            # the exposure match then darkened the whole subject)
            b.inputs['Specular IOR Level'].default_value = look['specular']
        if look.get('transmission'):
            b.inputs['Transmission Weight'].default_value = look['transmission']
        if look.get('thin_film') and 'Thin Film Thickness' in b.inputs:
            b.inputs['Thin Film Thickness'].default_value = look['thin_film']
            b.inputs['Thin Film IOR'].default_value = 1.4
        if look.get('grain'):
            n = nt.nodes.new('ShaderNodeTexNoise')
            n.inputs['Scale'].default_value = 900.0 / height
            n.inputs['Detail'].default_value = 8.0
            bump = nt.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value = look['grain']
            bump.inputs['Distance'].default_value = 0.0005 * height
            L.new(n.outputs['Fac'], bump.inputs['Height'])
            L.new(bump.outputs['Normal'], b.inputs['Normal'])
        out = b.outputs['BSDF']
        if look.get('emission'):
            e = look['emission']
            b.inputs['Emission Strength'].default_value = e[3]
            hot = look.get('emission_hot')
            if hot and mask is not None:
                # deep colour at the zone's edge, hot colour at its centre (a soft painted mask is 0 to 1 inwards)
                pw = nt.nodes.new('ShaderNodeMath')
                pw.operation = 'POWER'
                pw.inputs[1].default_value = 2.0
                L.new(mask, pw.inputs[0])
                L.new(mix_rgb(pw.outputs['Value'], const_rgb(e[:3]), const_rgb(hot)), b.inputs['Emission Color'])
            else:
                b.inputs['Emission Color'].default_value = (*e[:3], 1)
        return out

    final = None
    for z in rep['zones']:
        look = dict(looks.get(z.get('look', 'albedo'), looks['albedo']))
        look.update({k: v for k, v in z.items() if k in ('base', 'albedo_mix', 'saturation', 'value', 'rough', 'metal',
                                                          'coat', 'coat_rough', 'sss', 'sheen', 'grain', 'emission',
                                                          'cavity_tint', 'tint', 'transmission', 'emission_hot', 'thin_film', 'edge_wear',
                                                          'specular')})
        fac = None
        if final is not None:
            if z.get('proj'):         # a painted zone: projected from its view, sharp at any resolution
                img = bpy.data.images.load(os.path.join(os.path.abspath(zdir), z['proj']['image']), check_existing=True)
                fac = projected_mask(nt, z['proj'], img)
            else:
                mk = nt.nodes.new('ShaderNodeTexImage')
                mk.image = bpy.data.images.load(os.path.join(os.path.abspath(zdir), f'zone-{z["name"]}.png'),
                                                check_existing=True)
                mk.image.colorspace_settings.name = 'Non-Color'
                fac = mk.outputs['Color']
        s = shader(look, fac)
        if final is None:
            final = s
            continue
        mix = nt.nodes.new('ShaderNodeMixShader')
        L.new(fac, mix.inputs['Fac'])
        L.new(final, mix.inputs[1])
        L.new(s, mix.inputs[2])
        final = mix.outputs['Shader']
    L.new(final, nt.nodes['Material Output'].inputs['Surface'])
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return m
