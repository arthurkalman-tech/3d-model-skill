"""Bake two surface maps of a generated model into its UV space: cavity (for the engine) and position (for zones).

    blender -b --factory-startup --python blender_bake_surface.py -- model.glb zones_dir/ [--size 1024]

- `cavity.png`: 0 in hollows, 1 on ridges. In Blender the zone materials read it from Cycles' Pointiness, live; the
  engine has no such thing, so `scripts/three/zone-material.js` reads this (Pointiness mapped from 0.45-0.53 to 0-1,
  as in `zone_material.py`). Pointiness is per vertex: it needs a dense mesh, which a generated one is.
- `position.png` and `bbox.json`: each texel's position in the model's bounding box. `material_zones.py` uses them
  for zones that say where they are (`"where"`): colour alone confused a creature's white muzzle with its antlers.
"""
import os
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
glb, zdir = argv[:2]
size = int(argv[argv.index('--size') + 1]) if '--size' in argv else 1024
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = 1
sc.cycles.device = 'CPU'
target = bpy.data.images.new('cavity', size, size)
# (Non-Color: the bake then stores the value itself. With the default sRGB byte image the PNG held gamma-encoded
# values, which the engine read as linear: a mean cavity of 0.22 became 0.51, and worn edges covered a whole helmet)
target.colorspace_settings.name = 'Non-Color'
mat = bpy.data.materials.new('cavity')
mat.use_nodes = True
nt = mat.node_tree
for n in list(nt.nodes):
    if n.type != 'OUTPUT_MATERIAL':
        nt.nodes.remove(n)
geo = nt.nodes.new('ShaderNodeNewGeometry')
r = nt.nodes.new('ShaderNodeMapRange')
r.inputs['From Min'].default_value = 0.45
r.inputs['From Max'].default_value = 0.53
nt.links.new(geo.outputs['Pointiness'], r.inputs['Value'])
em = nt.nodes.new('ShaderNodeEmission')
nt.links.new(r.outputs['Result'], em.inputs['Color'])
nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
t = nt.nodes.new('ShaderNodeTexImage')
t.image = target
nt.nodes.active = t
for o in meshes:
    o.data.materials.clear()
    o.data.materials.append(mat)
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
sc.render.bake.margin = 6
bpy.ops.object.bake(type='EMIT')
px = np.asarray(target.pixels[:], np.float32).reshape(size, size, 4)
# position, normalised to the bounding box (same box as the zone board and the painted zones)
from mathutils import Vector  # noqa: E402
lo = Vector((1e9,) * 3)
hi = -lo
for o in meshes:
    for c in o.bound_box:
        p = o.matrix_world @ Vector(c)
        lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
ext = hi - lo
pos_t = bpy.data.images.new('position', size, size, float_buffer=True)
for n in list(nt.nodes):
    if n.type not in ('OUTPUT_MATERIAL',):
        nt.nodes.remove(n)
geo = nt.nodes.new('ShaderNodeNewGeometry')
vm = nt.nodes.new('ShaderNodeVectorMath')
vm.operation = 'MULTIPLY_ADD'
vm.inputs[1].default_value = (1 / ext.x, 1 / ext.y, 1 / ext.z)
vm.inputs[2].default_value = (-lo.x / ext.x, -lo.y / ext.y, -lo.z / ext.z)
nt.links.new(geo.outputs['Position'], vm.inputs[0])
em = nt.nodes.new('ShaderNodeEmission')
nt.links.new(vm.outputs['Vector'], em.inputs['Color'])
nt.links.new(em.outputs['Emission'], nt.nodes['Material Output'].inputs['Surface'])
t = nt.nodes.new('ShaderNodeTexImage')
t.image = pos_t
nt.nodes.active = t
bpy.ops.object.bake(type='EMIT')
pp = np.asarray(pos_t.pixels[:], np.float32).reshape(size, size, 4).copy()
pp[..., 3] = 1
pos_b = bpy.data.images.new('position-save', size, size)      # (a byte image: pixels are written as they are)
pos_b.pixels[:] = np.clip(pp, 0, 1).ravel()
pos_b.filepath_raw = os.path.join(os.path.abspath(zdir), 'position.png')
pos_b.file_format = 'PNG'
pos_b.save()
import json  # noqa: E402
json.dump({'lo': list(lo), 'hi': list(hi), 'note': 'Blender coordinates (Z up); position.png = (P - lo) / (hi - lo)'},
          open(os.path.join(os.path.abspath(zdir), 'bbox.json'), 'w'), indent=1)
out = bpy.data.images.new('save', size, size)
out.colorspace_settings.name = 'Non-Color'
sv = np.ones((size, size, 4), np.float32)
sv[..., :3] = px[..., :1]
out.pixels[:] = sv.ravel()
out.filepath_raw = os.path.join(os.path.abspath(zdir), 'cavity.png')
out.file_format = 'PNG'
out.save()
print(f'CAVITY {out.filepath_raw}: mean {px[..., 0].mean():.2f}; POSITION and bbox written', flush=True)
