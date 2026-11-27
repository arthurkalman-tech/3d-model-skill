#!/usr/bin/env python3
"""What is really inside a glTF/GLB file: triangles, draw primitives, materials, textures, size.

    python3 scripts/glb_inspect.py model.glb [--max-tris 300000] [--max-texture 4096] [--json report.json]

Standard library only (Python 3.8+). It reads the file the engine will load, so run it on the
exported file, not on the Blender scene: modifiers, hidden objects and export options change the
numbers. Warnings cover the usual surprises: missing normals or UVs, oversized or non-square
textures, compression extensions that need a loader set up, a scale that is not in metres.
"""
import json
import math
import os
import struct
import sys

COMPONENTS = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
LOADER_EXTENSIONS = {
    'KHR_draco_mesh_compression': 'DRACOLoader',
    'EXT_meshopt_compression': 'MeshoptDecoder',
    'KHR_texture_basisu': 'KTX2Loader',
    'KHR_mesh_quantization': None,
}


def load(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    if data[:4] != b'glTF':
        return json.loads(data.decode('utf-8')), None
    version, length = struct.unpack_from('<II', data, 4)
    if version != 2:
        raise SystemExit(f'unsupported GLB version {version}')
    doc, binary, offset = None, None, 12
    while offset < min(length, len(data)):
        size, kind = struct.unpack_from('<I4s', data, offset)
        chunk = data[offset + 8:offset + 8 + size]
        if kind == b'JSON':
            doc = json.loads(chunk.decode('utf-8'))
        elif kind == b'BIN\x00' and binary is None:
            binary = chunk
        offset += 8 + size + (-size % 4)
    if doc is None:
        raise SystemExit('no JSON chunk in the GLB')
    return doc, binary


def image_size(blob):
    """(width, height) of a PNG, JPEG, WebP or KTX2 image, or None."""
    if blob[:8] == b'\x89PNG\r\n\x1a\n':
        return struct.unpack_from('>II', blob, 16)
    if blob[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(blob):
            if blob[i] != 0xFF:
                i += 1
                continue
            marker = blob[i + 1]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack_from('>HH', blob, i + 5)
                return w, h
            i += 2 + struct.unpack_from('>H', blob, i + 2)[0]
        return None
    if blob[:4] == b'RIFF' and blob[8:12] == b'WEBP':
        kind = blob[12:16]
        if kind == b'VP8X':
            return 1 + int.from_bytes(blob[24:27], 'little'), 1 + int.from_bytes(blob[27:30], 'little')
        if kind == b'VP8 ':
            w, h = struct.unpack_from('<HH', blob, 26)
            return w & 0x3FFF, h & 0x3FFF
        if kind == b'VP8L':
            bits = int.from_bytes(blob[21:25], 'little')
            return 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
        return None
    if blob[:12] == b'\xabKTX 20\xbb\r\n\x1a\n':
        return struct.unpack_from('<II', blob, 20)
    return None


def matrix_of(node):
    if 'matrix' in node:
        m = node['matrix']
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    tx, ty, tz = node.get('translation', (0, 0, 0))
    x, y, z, w = node.get('rotation', (0, 0, 0, 1))
    sx, sy, sz = node.get('scale', (1, 1, 1))
    rot = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
           [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
           [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[rot[0][0] * sx, rot[0][1] * sy, rot[0][2] * sz, tx],
            [rot[1][0] * sx, rot[1][1] * sy, rot[1][2] * sz, ty],
            [rot[2][0] * sx, rot[2][1] * sy, rot[2][2] * sz, tz],
            [0, 0, 0, 1]]


def multiply(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def triangles_of(primitive, accessors):
    mode = primitive.get('mode', 4)
    if 'indices' in primitive:
        count = accessors[primitive['indices']]['count']
    else:
        count = accessors[primitive['attributes']['POSITION']]['count']
    if mode == 4:
        return count // 3
    if mode in (5, 6):
        return max(0, count - 2)
    return 0


def inspect(path, max_tris, max_texture):
    doc, binary = load(path)
    accessors = doc.get('accessors', [])
    views = doc.get('bufferViews', [])
    warnings = []
    used = doc.get('extensionsUsed', [])

    meshes = []
    for mesh in doc.get('meshes', []):
        tris, verts, attrs, targets = 0, 0, set(), 0
        for prim in mesh.get('primitives', []):
            tris += triangles_of(prim, accessors)
            a = prim.get('attributes', {})
            if 'POSITION' in a:
                verts += accessors[a['POSITION']]['count']
            attrs.update(a)
            targets = max(targets, len(prim.get('targets', [])))
        meshes.append({'name': mesh.get('name', ''), 'primitives': len(mesh.get('primitives', [])), 'triangles': tris,
                       'vertices': verts, 'attributes': sorted(attrs), 'morph_targets': targets})

    # walk the default scene: instances, totals and the world-space bounding box
    nodes = doc.get('nodes', [])
    scenes = doc.get('scenes', [])
    roots = scenes[doc.get('scene', 0)].get('nodes', []) if scenes else list(range(len(nodes)))
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    total_tris = total_prims = mesh_nodes = 0
    stack = [(i, [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]) for i in roots]
    while stack:
        index, parent = stack.pop()
        node = nodes[index]
        world = multiply(parent, matrix_of(node))
        if 'mesh' in node:
            mesh_nodes += 1
            m = meshes[node['mesh']]
            total_tris += m['triangles']
            total_prims += m['primitives']
            for prim in doc['meshes'][node['mesh']].get('primitives', []):
                acc = accessors[prim['attributes']['POSITION']] if 'POSITION' in prim.get('attributes', {}) else None
                if not acc or 'min' not in acc or 'max' not in acc:
                    continue
                for cx in (acc['min'][0], acc['max'][0]):
                    for cy in (acc['min'][1], acc['max'][1]):
                        for cz in (acc['min'][2], acc['max'][2]):
                            p = [world[r][0] * cx + world[r][1] * cy + world[r][2] * cz + world[r][3] for r in range(3)]
                            lo = [min(lo[k], p[k]) for k in range(3)]
                            hi = [max(hi[k], p[k]) for k in range(3)]
        stack += [(c, world) for c in node.get('children', [])]
    size = [round(hi[k] - lo[k], 4) for k in range(3)] if total_tris and lo[0] != math.inf else None

    images = []
    for im in doc.get('images', []):
        blob, source = None, 'embedded'
        if 'bufferView' in im and binary is not None:
            v = views[im['bufferView']]
            blob = binary[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
        elif 'uri' in im and not im['uri'].startswith('data:'):
            source = im['uri']
            ext = os.path.join(os.path.dirname(os.path.abspath(path)), im['uri'])
            if os.path.exists(ext):
                with open(ext, 'rb') as fh:
                    blob = fh.read()
            else:
                warnings.append(f'image {im["uri"]}: file not found next to the glTF')
        dims = image_size(blob) if blob else None
        entry = {'name': im.get('name', ''), 'mime': im.get('mimeType', ''), 'source': source,
                 'bytes': len(blob) if blob else 0, 'size': list(dims) if dims else None}
        if dims:
            # uncompressed RGBA8 with mipmaps; KTX2 stays compressed on the GPU and costs several times less
            entry['gpu_megabytes_rgba8'] = round(dims[0] * dims[1] * 4 * 4 / 3 / 1e6, 1)
            if max(dims) > max_texture:
                warnings.append(f'image {entry["name"] or len(images)}: {dims[0]}x{dims[1]} is larger than {max_texture} px')
        images.append(entry)

    materials = []
    for mat in doc.get('materials', []):
        pbr = mat.get('pbrMetallicRoughness', {})
        maps = [k for k, present in (('baseColor', 'baseColorTexture' in pbr), ('metallicRoughness', 'metallicRoughnessTexture' in pbr),
                                     ('normal', 'normalTexture' in mat), ('occlusion', 'occlusionTexture' in mat),
                                     ('emissive', 'emissiveTexture' in mat)) if present]
        materials.append({'name': mat.get('name', ''), 'maps': maps, 'alphaMode': mat.get('alphaMode', 'OPAQUE'),
                          'doubleSided': bool(mat.get('doubleSided', False)), 'extensions': sorted(mat.get('extensions', {}))})

    animations = []
    for anim in doc.get('animations', []):
        ends = [accessors[s['input']].get('max', [0])[0] for s in anim.get('samplers', [])]
        animations.append({'name': anim.get('name', ''), 'channels': len(anim.get('channels', [])), 'seconds': round(max(ends or [0]), 3)})

    for m in meshes:
        if m['triangles'] and 'NORMAL' not in m['attributes']:
            warnings.append(f'mesh {m["name"]}: no NORMAL attribute (the engine will compute flat normals)')
    textured = any(m['maps'] for m in materials)
    if textured and any(m['triangles'] and 'TEXCOORD_0' not in m['attributes'] for m in meshes):
        warnings.append('some meshes have no TEXCOORD_0 although materials use textures')
    for ext in used:
        if LOADER_EXTENSIONS.get(ext):
            warnings.append(f'{ext}: the loader needs {LOADER_EXTENSIONS[ext]} set up, or the file will not load')
    for ext in doc.get('extensionsRequired', []):
        if ext not in LOADER_EXTENSIONS and not ext.startswith('KHR_materials_') and ext != 'KHR_texture_transform':
            warnings.append(f'required extension {ext}: check that your loader supports it')
    if max_tris and total_tris > max_tris:
        warnings.append(f'{total_tris} triangles, over the budget of {max_tris}')
    if size and (max(size) > 1000 or max(size) < 0.001):
        warnings.append(f'bounding box {size} m: glTF units are metres, check the export scale')
    if any(m['doubleSided'] for m in materials):
        warnings.append('double-sided material(s): back-face culling is off (Blender exports this unless '
                        '"Backface Culling" is ticked on the material)')
    if any(m['alphaMode'] == 'BLEND' for m in materials):
        warnings.append('alpha-blended material(s): sorting artefacts and overdraw, prefer OPAQUE or MASK when possible')

    return {
        'file': path, 'bytes': os.path.getsize(path), 'generator': doc.get('asset', {}).get('generator', ''),
        'extensions_used': used, 'extensions_required': doc.get('extensionsRequired', []),
        'mesh_nodes': mesh_nodes, 'draw_primitives': total_prims, 'triangles': total_tris,
        'bounding_box_m': size, 'meshes': meshes, 'materials': materials, 'images': images,
        'animations': animations, 'skins': [len(s.get('joints', [])) for s in doc.get('skins', [])],
        'cameras': len(doc.get('cameras', [])), 'warnings': warnings,
    }


def show(r):
    print(f'{r["file"]}: {r["bytes"] / 1e6:.2f} MB, generator "{r["generator"]}"')
    print(f'  {r["triangles"]} triangles in {r["draw_primitives"]} draw primitive(s) over {r["mesh_nodes"]} mesh node(s)')
    if r['bounding_box_m']:
        print(f'  bounding box (x, y up, z): {r["bounding_box_m"]} m')
    if r['extensions_used']:
        print('  extensions: ' + ', '.join(r['extensions_used']))
    for m in sorted(r['meshes'], key=lambda x: -x['triangles'])[:12]:
        extra = f', {m["morph_targets"]} morph target(s)' if m['morph_targets'] else ''
        print(f'  mesh {m["name"] or "?"}: {m["triangles"]} tris, {m["vertices"]} verts, {m["primitives"]} primitive(s), '
              f'{" ".join(m["attributes"])}{extra}')
    for m in r['materials']:
        ext = (' [' + ', '.join(m['extensions']) + ']') if m['extensions'] else ''
        print(f'  material {m["name"] or "?"}: maps {", ".join(m["maps"]) or "none"}, {m["alphaMode"]}'
              f'{", double-sided" if m["doubleSided"] else ""}{ext}')
    for im in r['images']:
        dims = f'{im["size"][0]}x{im["size"][1]}' if im['size'] else 'unknown size'
        mem = f', about {im["gpu_megabytes_rgba8"]} MB on the GPU as RGBA8 with mipmaps' if im.get('gpu_megabytes_rgba8') else ''
        print(f'  image {im["name"] or "?"}: {dims}, {im["mime"] or im["source"]}, {im["bytes"] / 1e6:.2f} MB on disk{mem}')
    for a in r['animations']:
        print(f'  animation {a["name"] or "?"}: {a["channels"]} channel(s), {a["seconds"]} s')
    if r['skins']:
        print(f'  skins: {len(r["skins"])} ({", ".join(str(n) + " joints" for n in r["skins"])})')
    for w in r['warnings']:
        print('  WARNING ' + w)
    print(f'  {len(r["warnings"])} warning(s)')


if __name__ == '__main__':
    args = sys.argv[1:]
    options = {'--max-tris': 0, '--max-texture': 4096, '--json': None}
    files = []
    i = 0
    while i < len(args):
        if args[i] in options and i + 1 < len(args):
            options[args[i]] = args[i + 1] if args[i] == '--json' else int(args[i + 1])
            i += 1
        else:
            files.append(args[i])
        i += 1
    if not files:
        sys.exit(__doc__)
    reports = [inspect(f, options['--max-tris'], options['--max-texture']) for f in files]
    for rep in reports:
        show(rep)
    if options['--json']:
        with open(options['--json'], 'w') as out:
            json.dump(reports if len(reports) > 1 else reports[0], out, indent=1)
