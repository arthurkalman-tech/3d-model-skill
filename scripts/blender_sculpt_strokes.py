"""Scripted strokes with Blender's real sculpt brushes (Clay Strips, Pinch, Flatten, Crease...), driven from a plan.

`bpy.ops.sculpt.brush_stroke` needs a window and a 3D view, so this does not run with `-b`. Two ways to run it:

1. In a Blender with a window, launched by script; it works, saves and quits (several can run side by side):

    blender model.blend --window-geometry 0 0 1280 800 --python blender_sculpt_strokes.py -- \
        --object Head --plan plan.json --out sculpted.blend [--levels 4] [--apply]

2. In a live Blender driven through an MCP server: import this file and call `run_plan(...)` yourself.

The plan is JSON:

    {"view": {"target": [x, y, z], "direction": [0, 1, 0], "height": 0.075, "lens": 100},
     "strokes": [{"name": "upper lip edge", "brush": "Pinch/Magnify", "radius_mm": 1.0,
                  "strength": 0.25, "invert": false, "points": [[x, y, z], ...]}, ...]}

`points` are in world space (metres), on or near the surface; the stroke is resampled every quarter radius so it
behaves like one continuous gesture. `direction` is the way the view looks (towards the surface). Brush names are the
Essentials asset names of Blender 4.5 (Clay Strips, Clay, Pinch/Magnify, Flatten/Contrast, Crease Sharp, Draw Sharp,
Inflate/Deflate, Smooth, Plateau, Scrape/Fill, Elastic Grab, Snake Hook, ...).

Checked on Blender 4.5 LTS on macOS (Apple Silicon), in a live MCP session and in a script-launched window. Notes:
- the stroke element has no `pen_flip` key in 4.5 (an error lists the valid ones if that changes again);
- set the view through `region_3d` directly: `view_selected` and `view_axis` animate (smooth view) and leave the view
  where it was for the rest of the script;
- `size` in a stroke element is the brush radius in pixels: convert from millimetres with the view's scale;
- sculpt on a Multiresolution modifier (4 levels on a ~3,000-vertex base gave about 0.4 mm edges on a face);
- in a fresh session the Essentials brush library loads asynchronously ("Asset loading is unfinished"). Until it has
  loaded, `brush.asset_activate` silently leaves the previous brush active, and every stroke is drawn with Draw. That
  inflated a whole face in our tests. `stroke()` checks the active brush and raises `BrushNotReady`; the launcher
  retries until every brush of the plan activates.
"""
import json
import math
import os
import sys
import traceback

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

ESSENTIALS = 'brushes/essentials_brushes-mesh_sculpt.blend/Brush/{}'


class BrushNotReady(RuntimeError):
    """The requested brush is not the active one (the asset library has not finished loading)."""


def activate(brush):
    """Activate an Essentials brush and check that it really is the active one."""
    win, area, region = view_area()
    with bpy.context.temp_override(window=win, area=area, region=region):
        try:
            bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS',
                                         relative_asset_identifier=ESSENTIALS.format(brush))
        except RuntimeError as e:
            raise BrushNotReady(f'{brush}: {e}')
    active = bpy.context.tool_settings.sculpt.brush
    if active is None or not active.name.startswith(brush):
        raise BrushNotReady(f'asked for {brush!r}, active brush is {active.name if active else None!r}')
    return active


def view_area():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return win, area, region


def set_view(target, direction=(0, 1, 0), height=0.075, lens=100):
    """Point the 3D view at `target`, looking along `direction`, framing about `height` metres vertically."""
    win, area, region = view_area()
    space = area.spaces.active
    space.lens = lens
    r3d = space.region_3d
    r3d.view_perspective = 'PERSP'
    r3d.view_location = Vector(target)
    d = Vector(direction).normalized()
    r3d.view_rotation = d.to_track_quat('-Z', 'Y')         # (the view looks down its -Z, its Y is up)
    r3d.view_distance = height / 2 / math.tan(math.atan(18 / lens))
    r3d.update()
    return r3d


def px_per_mm(point):
    win, area, region = view_area()
    r3d = area.spaces.active.region_3d
    p = Vector(point)
    a = location_3d_to_region_2d(region, r3d, p)
    right = r3d.view_rotation @ Vector((1, 0, 0))
    b = location_3d_to_region_2d(region, r3d, p + right * 0.001)
    return (b - a).length if a and b else 10.0


def prepare(obj, levels=4):
    """Make `obj` active, add a Multiresolution modifier subdivided `levels` times, enter Sculpt mode."""
    win, area, region = view_area()
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.view_layer.objects:
        o.select_set(o is obj)
    mr = next((m for m in obj.modifiers if m.type == 'MULTIRES'), None) or obj.modifiers.new('multires', 'MULTIRES')
    with bpy.context.temp_override(window=win, area=area, region=region, object=obj, active_object=obj):
        if obj.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')       # (subdivide in Object mode)
        while mr.total_levels < levels:
            bpy.ops.object.multires_subdivide(modifier=mr.name, mode='CATMULL_CLARK')
        # (sculpt on the finest level: a stroke on a coarse level smears whole areas)
        mr.levels = mr.sculpt_levels = mr.render_levels = mr.total_levels
        bpy.ops.object.mode_set(mode='SCULPT')
    return mr


_EDGE = {}


def edge_length(obj):
    """Median edge length of the surface being sculpted, in scene units: the base mesh's median edge, halved for each
    multiresolution sculpt level (in Sculpt mode the evaluated mesh does not expose the multires grids)."""
    me = obj.data
    mr = next((m for m in obj.modifiers if m.type == 'MULTIRES'), None)
    levels = mr.sculpt_levels if mr else 0
    key = (obj.name, len(me.vertices), levels)
    if key not in _EDGE:
        import random
        rnd = random.Random(1)
        n = len(me.edges)
        idx = [rnd.randrange(n) for _ in range(min(n, 4000))]
        ls = sorted((me.vertices[me.edges[i].vertices[0]].co - me.vertices[me.edges[i].vertices[1]].co).length for i in idx)
        _EDGE[key] = ls[len(ls) // 2] * max(obj.matrix_world.to_scale()) / 2 ** levels
    return _EDGE[key]


def stroke(points, brush, radius_mm=1.0, strength=0.3, invert=False, min_edges=3.0):
    """One continuous stroke along `points` with an Essentials brush. Returns the number of samples sent.
    Refuses a radius below `min_edges` edge lengths of the sculpted mesh: such a brush tears the surface instead of
    shaping it (a muzzle was destroyed by 5-9 mm brushes on 11 mm edges). Subdivide more or scale the radius up."""
    win, area, region = view_area()
    r3d = area.spaces.active.region_3d
    obj = bpy.context.object
    if obj is not None and obj.type == 'MESH':
        e = edge_length(obj)
        if radius_mm / 1000 < min_edges * e:
            raise ValueError(f'{brush}: radius {radius_mm} mm is under {min_edges:g} edge lengths '
                             f'({e * 1000:.2f} mm each); subdivide (prepare(levels=...)) or scale the radius')
    activate(brush).strength = strength
    # Resample at an exact arc-length step. Each element sent is one dab: a dense input curve (a point every
    # 0.25 mm) sent as is doubled the dabs and inflated a lip two and a half times more than intended.
    pts = [Vector(p) for p in points]
    step = radius_mm * 0.25 / 1000
    lengths = [0.0]
    for a, b in zip(pts, pts[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    samples, seg, d = [], 0, 0.0
    while d <= lengths[-1] + 1e-12 and len(pts) > 1:
        while seg < len(pts) - 2 and lengths[seg + 1] < d:
            seg += 1
        span = lengths[seg + 1] - lengths[seg]
        t = 0.0 if span <= 0 else (d - lengths[seg]) / span
        samples.append(pts[seg].lerp(pts[seg + 1], min(max(t, 0.0), 1.0)))
        d += step
    if len(pts) == 1:
        samples = pts
    size = radius_mm * px_per_mm(samples[len(samples) // 2])
    elements = []
    for i, p in enumerate(samples):
        m = location_3d_to_region_2d(region, r3d, p)
        if m is None:
            continue
        elements.append({'name': '', 'is_start': not elements, 'location': tuple(p), 'mouse': (m.x, m.y),
                         'mouse_event': (m.x, m.y), 'pressure': 1.0, 'size': float(size), 'time': i * 0.01,
                         'x_tilt': 0.0, 'y_tilt': 0.0})
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.sculpt.brush_stroke(stroke=elements, mode='INVERT' if invert else 'NORMAL')
    return len(elements)


def run_plan(obj, plan, levels=4, apply=False):
    prepare(obj, levels)
    v = plan.get('view', {})
    set_view(v.get('target', tuple(obj.location)), v.get('direction', (0, 1, 0)), v.get('height', 0.075), v.get('lens', 100))
    done = []
    for s in plan['strokes']:
        done.append((s.get('name', s['brush']), stroke(s['points'], s['brush'], s.get('radius_mm', 1.0),
                                                       s.get('strength', 0.3), s.get('invert', False))))
    if apply:
        win, area, region = view_area()
        with bpy.context.temp_override(window=win, area=area, region=region, object=obj, active_object=obj):
            bpy.ops.object.mode_set(mode='OBJECT')
            bpy.ops.object.modifier_apply(modifier=next(m.name for m in obj.modifiers if m.type == 'MULTIRES'))
    return done


def _main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = {'levels': '4'}
    flags = set()
    i = 0
    while i < len(argv):
        if argv[i] == '--apply':
            flags.add('apply')
            i += 1
        else:
            opts[argv[i][2:]] = argv[i + 1]
            i += 2

    plan = json.load(open(opts['plan']))
    tries = {'n': 0}

    def ready():
        """Every brush of the plan activates (the asset library has loaded); retried by the timer."""
        obj = bpy.data.objects[opts['object']]
        if tries['n'] == 0:
            prepare(obj, int(opts['levels']))
        for name in dict.fromkeys(s['brush'] for s in plan['strokes']):
            activate(name)

    def work():
        try:
            ready()
        except BrushNotReady as e:
            tries['n'] += 1
            if tries['n'] < 40:
                print('STROKES waiting for brushes:', e, flush=True)
                return 0.5
            print('STROKES failed: brushes never loaded', flush=True)
            bpy.ops.wm.quit_blender()
            return None
        try:
            obj = bpy.data.objects[opts['object']]
            done = run_plan(obj, plan, int(opts['levels']), 'apply' in flags)
            if bpy.context.object and bpy.context.object.mode != 'OBJECT':
                win, area, region = view_area()
                with bpy.context.temp_override(window=win, area=area, region=region):
                    bpy.ops.object.mode_set(mode='OBJECT')
            os.makedirs(os.path.dirname(os.path.abspath(opts['out'])), exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opts['out']))
            print('STROKES done', len(done), [d[1] for d in done], flush=True)
        except Exception:
            traceback.print_exc()
            print('STROKES failed', flush=True)
        bpy.ops.wm.quit_blender()
        return None

    if bpy.app.background:
        print('STROKES need a window: run Blender without -b (see the docstring)', flush=True)
        return
    bpy.app.timers.register(work, first_interval=1.0)


if __name__ == '__main__':
    _main()
