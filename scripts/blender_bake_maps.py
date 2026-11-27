"""Bake a high-poly model onto a low-poly one (Cycles, selected to active): normal and AO maps.

    blender -b scene.blend --python scripts/blender_bake_maps.py -- \
        --high HighBody,HighOrnaments --low LowBody --out maps/ \
        [--size 2048] [--maps normal,ao] [--normal-space TANGENT|OBJECT] \
        [--extrusion 0.02] [--max-ray auto] [--margin 8] [--samples 32] [--device CPU|GPU] \
        [--ao-distance 0] [--uv keep|smart] [--prefix name]

- The low-poly needs UVs without overlaps. `--uv smart` unwraps it with Smart UV Project when it
  has no UV layer (good enough for a bake atlas, not for hand-painted textures).
- `--extrusion` and `--max-ray` are in scene units and depend on the size of YOUR model: start
  with the extrusion at about 1 % of the model's largest dimension. Too small and rays miss the
  high-poly (holes); too large and they hit the wrong surface (ghost details). `--max-ray auto`
  is 2.5 x the extrusion; 0 means unlimited, and then a ray that misses the high-poly travels on
  and bakes whatever object lies behind it.
- The script reports how much of the atlas was written next to how much the UV islands cover: a
  written share well under the island share means rays missed. Unwritten texels are filled with
  a neutral value (flat normal, white AO) so that mipmaps do not bleed black into the islands.
- TANGENT normals are what a standard glTF material expects. OBJECT normals avoid tangent-basis
  seams on a rigid object, but the engine must rotate them with the object, and Blender's axes are
  not glTF's: a Blender vector (x, y, z) is (x, z, -y) in glTF and three.js.
- Every other mesh is hidden from the bake (in memory), otherwise it would occlude and be hit.
  `--ao-distance` (scene units) limits how far occluders count; 0 keeps the scene's setting. A
  short distance gives the crevice occlusion of fine relief instead of large soft shadows.
- Normal maps are saved as 16-bit PNG, AO as 8-bit PNG, both as non-colour data.

- `--device GPU` only switches the scene to GPU. The compute device (Metal, OptiX, CUDA...) must
  already be enabled in Blender's Cycles preferences, which is not the case with
  `--factory-startup`; otherwise Cycles falls back to the CPU. The GPU route was not tested.

The script does not save the .blend. It restores the low-poly's materials after baking.
Verified on Blender 4.5 LTS (headless, CPU). Not verified on other versions.
"""
import math
import os
import sys

import bpy
import numpy as np


def arguments():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = {'high': '', 'low': '', 'out': 'maps', 'size': '2048', 'maps': 'normal,ao', 'normal-space': 'TANGENT',
            'extrusion': '0.02', 'max-ray': 'auto', 'margin': '8', 'samples': '32', 'device': 'CPU', 'uv': 'keep', 'prefix': '',
            'ao-distance': '0'}
    i = 0
    while i < len(argv):
        key = argv[i][2:]
        if key in opts and i + 1 < len(argv):
            opts[key] = argv[i + 1]
            i += 1
        else:
            raise SystemExit('unknown argument: ' + argv[i])
        i += 1
    if not opts['high'] or not opts['low']:
        raise SystemExit('--high and --low are required')
    return opts


def log(*parts):
    print('BAKE', *parts, flush=True)


def get(name):
    ob = bpy.data.objects.get(name)
    if ob is None or ob.type != 'MESH':
        raise SystemExit(f'object "{name}" not found or not a mesh')
    return ob


def ensure_uv(low, mode):
    if low.data.uv_layers:
        return
    if mode != 'smart':
        raise SystemExit(f'"{low.name}" has no UV layer: unwrap it, or pass --uv smart')
    for o in bpy.context.scene.objects:
        o.select_set(False)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    log('unwrapped', low.name, 'with Smart UV Project')


def bake_target(low, image):
    """A temporary material whose active node is the image the bake writes to."""
    mat = bpy.data.materials.new('bake-target')
    mat.use_nodes = True
    node = mat.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    mat.node_tree.nodes.active = node
    low.data.materials.clear()
    low.data.materials.append(mat)
    return mat


def save(image, path, depth):
    scene = bpy.context.scene
    settings = scene.render.image_settings
    settings.file_format = 'PNG'
    settings.color_mode = 'RGB'
    settings.color_depth = depth
    scene.view_settings.view_transform = 'Standard'
    image.save_render(path, scene=scene)


def uv_area(mesh):
    """Share of the 0-1 UV square covered by the islands (assumes no overlap)."""
    uv = mesh.uv_layers.active.data
    total = 0.0
    for poly in mesh.polygons:
        pts = [uv[i].uv for i in poly.loop_indices]
        total += abs(sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y
                         for i in range(len(pts)))) / 2
    return total


def finish(image, neutral):
    """Statistics over the texels the bake wrote, then a neutral fill of the others."""
    px = np.empty(image.size[0] * image.size[1] * 4, dtype=np.float32)
    image.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    hit = px[:, 3] > 0.5
    share = float(hit.mean())
    mean = px[hit][:, :3].mean(axis=0) if hit.any() else np.zeros(3)
    spread = px[hit][:, :3].std(axis=0) if hit.any() else np.zeros(3)
    px[~hit] = neutral
    image.pixels.foreach_set(px.ravel())
    return share, mean, spread


def main():
    opts = arguments()
    scene = bpy.context.scene
    highs = [get(n) for n in opts['high'].split(',') if n]
    low = get(opts['low'])
    out = os.path.abspath(opts['out'])
    os.makedirs(out, exist_ok=True)
    size = int(opts['size'])
    prefix = opts['prefix'] or low.name
    ensure_uv(low, opts['uv'])

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU' if opts['device'].upper() == 'GPU' else 'CPU'
    scene.cycles.samples = int(opts['samples'])
    bake = scene.render.bake
    bake.use_selected_to_active = True
    bake.cage_extrusion = float(opts['extrusion'])
    bake.max_ray_distance = 2.5 * bake.cage_extrusion if opts['max-ray'] == 'auto' else float(opts['max-ray'])
    bake.margin = int(opts['margin'])
    bake.use_clear = False

    for o in scene.objects:
        o.select_set(False)
        if o.type in ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT'):
            o.hide_render = True
    if float(opts['ao-distance']) > 0:
        if scene.world is None:
            scene.world = bpy.data.worlds.new('bake-world')
        scene.world.light_settings.distance = float(opts['ao-distance'])
    for h in highs:
        h.hide_render = False
        h.hide_set(False)
        h.select_set(True)
    low.hide_render = False
    low.hide_set(False)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low

    islands = uv_area(low.data)
    log(f'{low.name}: UV islands cover {100 * islands:.1f} % of the atlas; extrusion {bake.cage_extrusion:g}, '
        f'max ray {bake.max_ray_distance:g} (0 = unlimited), margin {bake.margin} px')
    if islands > 1.02:
        log('WARNING the UV islands cover more than the whole atlas: they overlap or leave the 0-1 square')
    original = [slot.material for slot in low.material_slots]
    written = []
    for kind in [m for m in opts['maps'].split(',') if m]:
        if kind not in ('normal', 'ao'):
            raise SystemExit('unknown map: ' + kind)
        image = bpy.data.images.new(f'{prefix}-{kind}', size, size, alpha=True, float_buffer=True)
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(np.zeros(size * size * 4, dtype=np.float32))
        temp = bake_target(low, image)
        if kind == 'normal':
            space = opts['normal-space'].upper()
            bpy.ops.object.bake(type='NORMAL', normal_space=space)
            path = os.path.join(out, f'{prefix}-normal-{space.lower()}.png')
            share, mean, spread = finish(image, (0.5, 0.5, 1.0, 1.0))
            save(image, path, '16')
        else:
            bpy.ops.object.bake(type='AO')
            path = os.path.join(out, f'{prefix}-ao.png')
            share, mean, spread = finish(image, (1.0, 1.0, 1.0, 1.0))
            save(image, path, '8')
        numbers = ', '.join(f'{v:.3f}' for v in mean) + ' +/- ' + ', '.join(f'{v:.3f}' for v in spread)
        log(f'{kind}: wrote {path} ({size} px); {100 * share:.1f} % of the atlas written; values {numbers}')
        if share < 0.9 * islands:
            log(f'WARNING {kind}: only {100 * share:.1f} % written for {100 * islands:.1f} % of islands: rays missed the '
                'high-poly (raise --extrusion or --max-ray, check the object names and that the two models overlap)')
        written.append(path)
        bpy.data.materials.remove(temp)

    low.data.materials.clear()
    for mat in original:
        low.data.materials.append(mat)
    log('done:', ', '.join(written))


if __name__ == '__main__':
    main()
