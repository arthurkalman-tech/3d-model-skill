"""The material-zone board: the generated model seen with its zones painted on, next to its texture and the concept.

    blender -b --factory-startup --python blender_zone_board.py -- model.glb zones_dir/ board.png \
        [--concept concept.png] [--views front,three_quarter,side] [--size 640]

Renders the model flat (Workbench, texture colour, no lighting) three times per view: with its generated texture,
with `zone-id.png` (one colour per zone), and the two blended. A zone that took the wrong texels (a glowing core
missing, gold eaten by grey) shows here before any lookdev. About 1 second per image.
"""
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
glb, zdir, out = argv[:3]
opts = {'concept': '', 'views': 'front,three_quarter,side', 'size': '640'}
i = 3
while i < len(argv):
    opts[argv[i][2:]] = argv[i + 1]
    i += 2
S = int(opts['size'])

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
lo = Vector((1e9,) * 3)
hi = -lo
for o in meshes:
    for c in o.bound_box:
        p = o.matrix_world @ Vector(c)
        lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
C, R = (lo + hi) / 2, (hi - lo).length / 2

tex_nodes = []
for o in meshes:
    for m in o.data.materials:
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and n.image and any(l.to_socket.name == 'Base Color' for l in n.outputs['Color'].links):
                    tex_nodes.append((m, n))
albedo = tex_nodes[0][1].image
if os.path.exists(os.path.join(zdir, 'albedo-proj.png')):
    albedo = bpy.data.images.load(os.path.abspath(os.path.join(zdir, 'albedo-proj.png')))
zid = bpy.data.images.load(os.path.join(zdir, 'zone-id.png'))
mixed = bpy.data.images.new('mixed', albedo.size[0], albedo.size[1])
import numpy as np  # noqa: E402
a = np.array(albedo.pixels[:]).reshape(-1, 4)
z = np.array(zid.pixels[:]).reshape(-1, 4)
if len(a) != len(z):
    zid.scale(albedo.size[0], albedo.size[1])
    z = np.array(zid.pixels[:]).reshape(-1, 4)
if len(a) == len(z):
    mixed.pixels[:] = (0.45 * a + 0.55 * z).ravel()
else:
    mixed = zid

sc = bpy.context.scene
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light = 'FLAT'
sh.color_type = 'TEXTURE'
sc.render.resolution_x = sc.render.resolution_y = S
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.world = bpy.data.worlds.new('w')
sc.world.color = (0.12, 0.12, 0.12)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 2.1 * R
# glTF import: the model's front is -Y in Blender (the image-to-3D model faces its input camera)
dirs = {'front': Vector((0, -1, 0.05)), 'three_quarter': Vector((0.6, -0.8, 0.15)), 'side': Vector((1, 0, 0.05)),
        'back': Vector((0, 1, 0.05))}
tiles = []
tmp = os.path.join(os.path.dirname(os.path.abspath(out)), '_zone_tiles')
os.makedirs(tmp, exist_ok=True)
for v in opts['views'].split(','):
    d = dirs[v].normalized()
    cam.location = C + d * 4 * R
    cam.rotation_euler = (C - cam.location).to_track_quat('-Z', 'Y').to_euler()
    row = []
    for name, img in (('texture', albedo), ('zones', zid), ('blend', mixed)):
        for _, n in tex_nodes:
            n.image = img
        sc.render.filepath = os.path.join(tmp, f'{v}-{name}.png')
        bpy.ops.render.render(write_still=True)
        row.append(sc.render.filepath)
    tiles.append(row)
for _, n in tex_nodes:
    n.image = albedo

# assemble with Blender's own image API (no Pillow inside Blender)
cols = len(tiles[0]) + (1 if opts['concept'] else 0)
board = np.zeros((S * len(tiles), S * cols, 4), np.float32)
board[..., 3] = 1


def load(path):
    im = bpy.data.images.load(path)
    if im.size[0] != S:
        im.scale(S, S)
    px = np.array(im.pixels[:], np.float32).reshape(S, S, 4)
    bpy.data.images.remove(im)
    return px


for r, row in enumerate(tiles):
    y = (len(tiles) - 1 - r) * S
    c0 = 0
    if opts['concept']:
        if r == 0:
            board[y:y + S, 0:S] = load(os.path.abspath(opts['concept']))
        c0 = 1
    for c, p in enumerate(row):
        board[y:y + S, (c0 + c) * S:(c0 + c + 1) * S] = load(p)
out_img = bpy.data.images.new('board', S * cols, S * len(tiles))
out_img.pixels[:] = board.ravel()
out_img.filepath_raw = os.path.abspath(out)
out_img.file_format = 'PNG'
out_img.save()
print('ZONE_BOARD', out, flush=True)
