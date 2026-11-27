"""Import a GLB (for example a generated model) into a fresh scene and save it as .blend, for the clay views and the
hero still.   blender -b --factory-startup --python blender_import_glb.py -- model.glb model.blend
"""
import sys

import bpy

glb, out = sys.argv[sys.argv.index('--') + 1:][:2]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.gltf(filepath=glb)
print('IMPORT', [(o.name, len(o.data.polygons)) for o in bpy.data.objects if o.type == 'MESH'], flush=True)
bpy.ops.wm.save_as_mainfile(filepath=out)
