"""Clay-gate captures: the model in plain grey, from fixed angles, plus small thumbnails.

A model that does not read as its subject in flat grey will not be saved by materials. Run this
before any material or final render, and put the result next to the reference:

    blender -b model.blend --python scripts/blender_clay_views.py -- --out clay/ \
        [--views front,three_quarter,side] [--size 1280x720] [--thumb 200] \
        [--engine workbench|cycles] [--front -Y] [--objects Name1,Name2] [--lens 50] [--camera]

- `--views`   any of front, three_quarter, side, back, top (default: front,three_quarter,side).
- `--front`   the world axis the model faces: -Y (Blender's own Front view, default), +Y, +X, -X.
- `--objects` show and frame only these objects (default: every render-visible mesh-like object).
- `--camera`  use the scene camera as it is instead of the computed views (one image, "camera").
- `--thumb`   also writes each view scaled to this height: the read-at-a-glance test.
- `--engine`  workbench is fast and needs a GPU context; use cycles on a machine without one.

The script changes render settings and adds a camera in memory only: it never saves the .blend.
Verified on Blender 4.5 LTS (headless, macOS).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

MESH_LIKE = {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT'}
# direction from the subject to the camera, when the model faces -Y: (azimuth from the front, elevation), degrees
VIEWS = {'front': (0, 0), 'three_quarter': (35, 15), 'side': (90, 0), 'back': (180, 0), 'top': (0, 89)}
FRONT = {'-Y': 0.0, '+X': 90.0, '+Y': 180.0, '-X': 270.0}


def arguments():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = {'out': 'clay', 'views': 'front,three_quarter,side', 'size': '1280x720', 'thumb': '200', 'engine': 'workbench',
            'front': '-Y', 'objects': '', 'lens': '50', 'camera': False}
    i = 0
    while i < len(argv):
        key = argv[i][2:]
        if key == 'camera':
            opts['camera'] = True
        elif key in opts and i + 1 < len(argv):
            opts[key] = argv[i + 1]
            i += 1
        else:
            raise SystemExit('unknown argument: ' + argv[i])
        i += 1
    return opts


def subjects(scene, names):
    wanted = [n for n in names.split(',') if n]
    obs = [o for o in scene.objects if o.type in MESH_LIKE and (o.name in wanted if wanted else not o.hide_render)]
    if not obs:
        raise SystemExit('no object to frame')
    return obs


def corners(obs, depsgraph):
    """World-space bounding-box corners of the framed objects, and their centre."""
    pts = []
    for o in obs:
        ev = o.evaluated_get(depsgraph)
        pts += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    return pts, (lo + hi) / 2


def fit_distance(pts, centre, direction, tan_h, tan_v, margin=1.12):
    """Smallest camera distance along `direction` that keeps every point in frame."""
    up = Vector((0, 0, 1)) if abs(direction.z) < 0.99 else Vector((0, 1, 0))
    right = up.cross(direction).normalized()
    up = direction.cross(right).normalized()
    need = 0.0
    for p in pts:
        q = p - centre
        depth = q.dot(direction)
        need = max(need, abs(q.dot(right)) / tan_h + depth, abs(q.dot(up)) / tan_v + depth)
    return need * margin


def clay_setup(scene, engine):
    if engine == 'workbench':
        scene.render.engine = 'BLENDER_WORKBENCH'
        sh = scene.display.shading
        sh.light = 'STUDIO'
        sh.color_type = 'SINGLE'
        sh.single_color = (0.62, 0.62, 0.62)
        sh.show_cavity = True
        sh.cavity_type = 'BOTH'
        sh.show_shadows = True
        sh.show_object_outline = False
        scene.display.render_aa = '16'
    else:
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = 48
        clay = bpy.data.materials.new('clay-override')
        clay.use_nodes = True
        bsdf = clay.node_tree.nodes['Principled BSDF']
        bsdf.inputs['Base Color'].default_value = (0.62, 0.62, 0.62, 1)
        bsdf.inputs['Roughness'].default_value = 0.6
        bpy.context.view_layer.material_override = clay
        world = scene.world or bpy.data.worlds.new('clay-world')
        scene.world = world
        world.use_nodes = True
        world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.5, 0.5, 0.5, 1)
        world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35
        sun = bpy.data.objects.new('clay-key', bpy.data.lights.new('clay-key', 'SUN'))
        sun.data.energy = 3.0
        sun.data.angle = math.radians(8)
        sun.rotation_euler = (math.radians(50), 0, math.radians(35))
        scene.collection.objects.link(sun)
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'Standard'
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'


def main():
    opts = arguments()
    scene = bpy.context.scene
    out = os.path.abspath(opts['out'])
    os.makedirs(out, exist_ok=True)
    width, height = (int(v) for v in opts['size'].lower().split('x'))
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    clay_setup(scene, opts['engine'])
    depsgraph = bpy.context.evaluated_depsgraph_get()
    jobs = []
    if opts['camera']:
        if scene.camera is None:
            raise SystemExit('--camera: the scene has no camera')
        jobs.append(('camera', None))
    else:
        obs = subjects(scene, opts['objects'])
        if opts['objects']:
            for o in scene.objects:
                if o.type in MESH_LIKE and o not in obs:
                    o.hide_render = True
        pts, centre = corners(obs, depsgraph)
        cam_data = bpy.data.cameras.new('clay-camera')
        cam_data.lens = float(opts['lens'])
        cam = bpy.data.objects.new('clay-camera', cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam
        tan_h = cam_data.sensor_width / 2 / cam_data.lens
        tan_v = tan_h * height / width
        for name in [v for v in opts['views'].split(',') if v]:
            if name not in VIEWS:
                raise SystemExit('unknown view: ' + name)
            az, el = VIEWS[name]
            a = math.radians(az + FRONT[opts['front']])
            e = math.radians(el)
            direction = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            distance = fit_distance(pts, centre, direction, tan_h, tan_v)
            jobs.append((name, (centre + direction * distance, centre, distance)))
    thumb = int(opts['thumb'])
    for name, pose in jobs:
        if pose:
            position, target, distance = pose
            scene.camera.data.clip_start, scene.camera.data.clip_end = distance / 100, distance * 10
            scene.camera.location = position
            scene.camera.rotation_euler = (target - position).to_track_quat('-Z', 'Y').to_euler()
        path = os.path.join(out, f'clay-{name}.png')
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print('CLAY wrote', path)
        if thumb > 0:
            im = bpy.data.images.load(path)
            im.scale(max(1, round(thumb * width / height)), thumb)
            small = os.path.join(out, f'clay-{name}-thumb.png')
            im.save_render(small)
            bpy.data.images.remove(im)
            print('CLAY wrote', small)


if __name__ == '__main__':
    main()
