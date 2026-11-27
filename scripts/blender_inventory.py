"""Inventory and QA report of a Blender scene, as it would be exported.

Run headless on a saved file (nothing is modified or saved):

    blender -b model.blend --python scripts/blender_inventory.py -- \
        [--json report.json] [--max-tris 500000] [--max-texture 4096] [--fast]

In a live session (a Blender MCP "execute code" tool, or Blender's Python console), load this file
as a module and call `inspect({'json': None, 'max_tris': 0, 'max_texture': 4096, 'fast': False})`:
it returns the report as a dict. That route was not tested through an MCP server.

For every mesh-like object (modifiers applied) it counts triangles, n-gons, non-manifold and
boundary edges, loose vertices, zero-area faces and loose parts; it checks scale, UVs and
materials; it lists the images with their size and colour space. Warnings point at the problems
that most often break a bake, an export or a real-time budget. A clean report is a precondition,
never a verdict on how the model looks.

Verified on Blender 4.5 LTS, headless.
"""
import json
import sys

import bmesh
import bpy

MESH_LIKE = {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT'}
DATA_INPUTS = {'Normal', 'Roughness', 'Metallic', 'Alpha', 'Coat Roughness', 'Coat Normal', 'Specular IOR Level'}


def arguments():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = {'json': None, 'max_tris': 0, 'max_texture': 4096, 'fast': False}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--fast':
            opts['fast'] = True
        elif a in ('--json', '--max-tris', '--max-texture') and i + 1 < len(argv):
            key = a[2:].replace('-', '_')
            opts[key] = argv[i + 1] if a == '--json' else int(argv[i + 1])
            i += 1
        else:
            raise SystemExit('unknown argument: ' + a)
        i += 1
    return opts


def loose_parts(bm):
    """Number of connected pieces (a mesh assembled from separate shells has many)."""
    seen = set()
    parts = 0
    for v in bm.verts:
        if v.index in seen:
            continue
        parts += 1
        stack = [v]
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
    return parts


def mesh_stats(ob, depsgraph, fast):
    ev = ob.evaluated_get(depsgraph)
    try:
        me = ev.to_mesh()
    except RuntimeError:
        return None
    if me is None:
        return None
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    s = {
        'vertices': len(bm.verts),
        'triangles': sum(len(f.verts) - 2 for f in bm.faces),
        'ngons': sum(1 for f in bm.faces if len(f.verts) > 4),
        'boundary_edges': sum(1 for e in bm.edges if e.is_boundary),
        'non_manifold_edges': sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary),
        'loose_vertices': sum(1 for v in bm.verts if not v.link_edges),
        'uv_layers': len(me.uv_layers),
    }
    if not fast:
        s['zero_area_faces'] = sum(1 for f in bm.faces if f.calc_area() < 1e-12)
        s['loose_parts'] = loose_parts(bm)
    bm.free()
    ev.to_mesh_clear()
    return s


def image_roles(material):
    """Which images of a material feed colour inputs and which feed data inputs."""
    roles = []
    if not material or not material.use_nodes:
        return roles
    for link in material.node_tree.links:
        src, dst = link.from_node, link.to_node
        if src.type != 'TEX_IMAGE' or src.image is None:
            continue
        is_data = dst.type == 'NORMAL_MAP' or (dst.type == 'BSDF_PRINCIPLED' and link.to_socket.name in DATA_INPUTS)
        roles.append((src.image.name, 'data' if is_data else 'colour'))
    return roles


def inspect(opts):
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    warnings = []
    objects = []
    total = 0
    for ob in scene.objects:
        if ob.type not in MESH_LIKE:
            continue
        stats = mesh_stats(ob, depsgraph, opts['fast'])
        if stats is None:
            continue
        sx, sy, sz = ob.scale
        mats = [slot.material.name if slot.material else None for slot in ob.material_slots]
        entry = {
            'name': ob.name, 'type': ob.type, 'hidden_in_render': bool(ob.hide_render),
            'dimensions_m': [round(d * scene.unit_settings.scale_length, 4) for d in ob.dimensions],
            'scale': [round(sx, 4), round(sy, 4), round(sz, 4)],
            'modifiers': [m.type for m in ob.modifiers], 'materials': mats,
        }
        entry.update(stats)
        objects.append(entry)
        if ob.hide_render:
            continue
        total += stats['triangles']
        name = ob.name
        if max(abs(sx - 1), abs(sy - 1), abs(sz - 1)) > 1e-4:
            warnings.append(f'{name}: scale {entry["scale"]} is not applied (bakes, bevels and exports go wrong)')
        if ob.matrix_world.determinant() < 0:
            warnings.append(f'{name}: negative scale (mirrored object): normals will be flipped on export')
        if stats['non_manifold_edges']:
            warnings.append(f'{name}: {stats["non_manifold_edges"]} non-manifold edge(s) (booleans, remesh and bakes misbehave)')
        if stats['loose_vertices']:
            warnings.append(f'{name}: {stats["loose_vertices"]} loose vertex/vertices')
        if stats.get('zero_area_faces'):
            warnings.append(f'{name}: {stats["zero_area_faces"]} zero-area face(s) (automatic weights and bakes fail on them)')
        if stats.get('loose_parts', 1) > 8:
            warnings.append(f'{name}: {stats["loose_parts"]} loose parts in one mesh: check that this is intended, '
                            'a mass assembled from pieces reads as pieces and skinning weights fail on it')
        if stats['ngons']:
            warnings.append(f'{name}: {stats["ngons"]} n-gon(s): triangulation at export is not under your control')
        if stats['triangles'] and not stats['uv_layers']:
            textured = any(image_roles(slot.material) for slot in ob.material_slots)
            if textured:
                warnings.append(f'{name}: uses image textures but has no UV layer')
        if stats['triangles'] and not mats:
            warnings.append(f'{name}: no material slot')

    instanced = 0
    for inst in depsgraph.object_instances:
        if inst.is_instance and inst.object.type == 'MESH':
            instanced += sum(len(p.vertices) - 2 for p in inst.object.data.polygons)

    roles = {}
    for mat in bpy.data.materials:
        for image_name, role in image_roles(mat):
            roles.setdefault(image_name, set()).add(role)
    images = []
    for im in bpy.data.images:
        if im.type in ('RENDER_RESULT', 'COMPOSITING'):
            continue
        w, h = im.size
        entry = {'name': im.name, 'size': [w, h], 'colorspace': im.colorspace_settings.name, 'float': bool(im.is_float),
                 'packed': im.packed_file is not None, 'filepath': im.filepath, 'used_as': sorted(roles.get(im.name, []))}
        images.append(entry)
        if max(w, h) > opts['max_texture']:
            warnings.append(f'image {im.name}: {w}x{h} is larger than {opts["max_texture"]} px')
        if w == 0 or h == 0:
            warnings.append(f'image {im.name}: no pixel data (missing file?)')
        if 'data' in entry['used_as'] and im.colorspace_settings.name not in ('Non-Color', 'Raw'):
            warnings.append(f'image {im.name}: feeds a data input (normal, roughness...) but its colour space is '
                            f'{im.colorspace_settings.name}; set it to Non-Color')

    if opts['max_tris'] and total > opts['max_tris']:
        warnings.append(f'scene: {total} triangles in render-visible objects, over the budget of {opts["max_tris"]}')
    unit = scene.unit_settings
    if unit.system != 'NONE' and abs(unit.scale_length - 1.0) > 1e-6:
        warnings.append(f'scene: unit scale is {unit.scale_length}; glTF is in metres, export at unit scale 1')

    return {
        'blender': bpy.app.version_string, 'file': bpy.data.filepath, 'scene': scene.name,
        'triangles_render_visible': total, 'triangles_in_unrealized_instances': instanced,
        'objects': objects, 'images': images, 'warnings': warnings,
    }


def show(report):
    print(f'INVENTORY Blender {report["blender"]} file "{report["file"] or "(unsaved)"}" scene "{report["scene"]}"')
    head = f'{"object":28} {"tris":>9} {"verts":>9} {"ngons":>6} {"non-man":>8} {"parts":>6} {"uv":>3}  materials'
    print('INVENTORY ' + head)
    for o in sorted(report['objects'], key=lambda x: -x['triangles']):
        flag = ' (hidden in render)' if o['hidden_in_render'] else ''
        mats = ', '.join(m or '(empty)' for m in o['materials']) or '-'
        print(f'INVENTORY {o["name"][:28]:28} {o["triangles"]:>9} {o["vertices"]:>9} {o["ngons"]:>6} '
              f'{o["non_manifold_edges"]:>8} {o.get("loose_parts", "-")!s:>6} {o["uv_layers"]:>3}  {mats}{flag}')
    print(f'INVENTORY total: {report["triangles_render_visible"]} triangles in render-visible objects, '
          f'{report["triangles_in_unrealized_instances"]} more in unrealized instances')
    for im in report['images']:
        print(f'INVENTORY image {im["name"]}: {im["size"][0]}x{im["size"][1]}, {im["colorspace"]}, '
              f'{"float" if im["float"] else "8-bit"}, used as {"/".join(im["used_as"]) or "?"}')
    for w in report['warnings']:
        print('INVENTORY WARNING ' + w)
    print(f'INVENTORY {len(report["warnings"])} warning(s)')


if __name__ == '__main__':
    options = arguments()
    result = inspect(options)
    show(result)
    if options['json']:
        with open(options['json'], 'w') as fh:
            json.dump(result, fh, indent=1)
        print('INVENTORY wrote ' + options['json'])
