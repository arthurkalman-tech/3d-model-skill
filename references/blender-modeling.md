# Modelling in Blender: blockout, forms, detail

Verified on Blender 4.5 LTS. The code blocks marked *tested* were run headless on that version.

## Contents

- Driving Blender: MCP session or headless script
- Working files and reproducibility
- Blockout and the clay gate
- From welded parts to one mass
- Primary, secondary, tertiary
- Smooth or mechanical
- Ornaments
- Size detail in pixels
- Organic forms by script
- Parts that move
- API notes that cost us time

## Driving Blender: MCP session or headless script

Both work, and they do different jobs.

**Headless script** (`blender -b file.blend --python stage.py -- args`): reproducible, versionable,
safe to rerun. Use it for every build stage, every bake and every gate render. Add
`--factory-startup` when the script builds from nothing, so that user preferences and add-ons do
not change the result.

**MCP session** (a Blender add-on that listens locally, plus an MCP server): you can look at the
viewport and query the open scene. Use it to look, to diagnose, to try a small edit. Tool names
differ from one server to another: list the tools you actually have. Typical capabilities are
"execute Python", "screenshot the viewport or the window" and "summarise objects".

Things to know before relying on an MCP session:

- The add-on usually does not start in background mode: MCP needs the Blender window open, and
  headless renders are unaffected by it.
- A newly added MCP server is only visible after the client reconnects or restarts.
- Some servers bundle integrations that download assets or call model generators. Those are
  downloads: keep them off unless the user asked (see `brief-sheet.md`). Turn telemetry off.
- A viewport screenshot taken in rendered Cycles mode came out black for us; capture in solid or
  material preview, or render to a file.
- Return structured data from executed code (dicts, lists), and set the mode, the active object
  and the selection explicitly before each operator.
- When several agents share one Blender or one GPU, one renders at a time. A measurement taken
  while another render runs is wrong.

## Working files and reproducibility

- One script per stage (blockout, mass, ornaments, material, bake). Each stage loads the previous
  stage's `.blend` and saves its own. A stage is rebuilt by rerunning its script, never by
  hand-editing its output.
- Never overwrite a source file. Diagnostic experiments run on a copy.
- Parameters come from the command line or environment variables, with defaults equal to the last
  version shown. Print measured facts (`triangles`, `seconds`, sizes) with a fixed prefix so they
  are easy to grep.
- Capture at every pass, same camera, same size. Without the capture, the pass did not happen.
- Never modify a file that a running render or a dev server is reading.

## Blockout and the clay gate

Start with the largest masses at true proportions. Measure proportions on the references (head
heights, the ratio of a hand to the head on screen) instead of guessing. When the design is open,
make three rough silhouettes and let the user choose: it takes an hour and saves a day.

Then capture in flat grey and judge:

```bash
blender -b blockout.blend --python scripts/blender_clay_views.py -- --out clay/ --thumb 200
python3 scripts/review_sheets.py pair clay/clay-front.png reference.png gate2.png --height 800
```

- Does the 200 px thumbnail read as the subject? In one second? As the right subject (a first
  dragon head read as a crocodile; a mask as an owl)?
- From the hero view asked in the brief, not from the view that flatters.
- Are limbs and appendages forms, or tubes and boxes?

Grey first, because a dark glossy material with good lighting hides weak forms from you, and only
from you. Our scripted dragon passed our own review with its material on. Its owner judged the
quality far below what was expected. A grey capture from the front showed spheres, cones and tubes.

## From welded parts to one mass

A model built by placing closed shapes next to each other reads as an assembly: octagonal frames,
discs, tubes, black gaps between parts, each piece outlined by its own highlight. The verdict: a
set of metal plates, where the references looked all of one piece, well connected.

What fixed it: build the volumes, **fuse** them into one closed surface, soften the junctions,
then **carve** crisp features back in.

```python
# tested on Blender 4.5: one closed manifold part, crisp carved edges
import math
import bpy


def bake_modifiers(ob):
    """Replace the object's mesh by its evaluated result (modifiers applied)."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph))
    ob.modifiers.clear()
    ob.data = mesh
    return ob


def fuse(parts, voxel, smooth_iterations=8, name='mass'):
    """Join overlapping volumes and fuse them into one closed surface with rounded junctions."""
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    mass = bpy.context.active_object
    mass.name = name
    remesh = mass.modifiers.new('fuse', 'REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = voxel
    remesh.use_smooth_shade = True
    fillet = mass.modifiers.new('fillet', 'LAPLACIANSMOOTH')
    fillet.iterations = smooth_iterations
    return bake_modifiers(mass)


def carve(mass, cutter, operation='DIFFERENCE'):
    """Exact boolean after the fuse: the cut keeps a crisp edge."""
    cut = mass.modifiers.new('carve', 'BOOLEAN')
    cut.operation = operation
    cut.object = cutter
    cut.solver = 'EXACT'
    bake_modifiers(mass)
    cutter.hide_render = True
    for poly in mass.data.polygons:
        poly.use_smooth = True
    mass.data.set_sharp_from_angle(angle=math.radians(35))
    return mass
```

Notes from use:

- The voxel size decides what survives. For a head about two metres tall in scene units we used
  4 mm for the mass and about 1 mm for ornament panels. Facets of low-resolution inputs survive too:
  subdivide primitives before fusing.
- More smoothing gives the "cast" look; almost none (three iterations) keeps carved planes. The
  first fused version was all rounded rolls and tubes, and the face read as an owl; the fix was to add
  faceted volumes (convex hulls along the form) before the fuse, smooth barely, and cut with exact
  booleans afterwards.
- Edges sharper than about 35 degrees keep hard normals; the rest shades smooth.
- Keep separate what must stay separate: eyes, teeth, anything that moves (see below).

## Primary, secondary, tertiary

Work in three levels and finish each before the next.

1. **Primary**: silhouette and the big masses. This is the clay gate.
2. **Secondary**: the forms that sit on the masses. Brows, cheekbones, folds, plates, the large
   ornament shapes. Most "lacks detail" verdicts are a missing secondary level, not missing
   micro-detail.
3. **Tertiary**: fine relief, pores, scratches, engraving. Much of it belongs in maps, not in
   geometry.

What went wrong when the order was skipped: thousands of scales, hair strands and sparks were
added over a head that had no folds, wrinkles or secondary masses. Density had doubled; the verdict
moved from "lacks detail" to "messy". At 100 % the scales were all one size, like
gravel, and some twenty spikes had equal visual weight.

So:

- Vary the density and leave rest areas. We aimed at about 60 % ornament to 40 % rest on a face,
  measured on screen; 46 % read as too sparse. Treat the figure as a starting point.
- Grade the size of repeated elements (large scales on the brow, small around the eye).
- Give a few elements priority. If twenty things point outward with the same weight, none leads.
- Vary repeated parts: teeth of unequal length with a gum line instead of a comb of identical
  cones; blades of unequal length instead of a regular fan.
- Work one zone at a time and gate each with a before/after at the same crop, in grey and in
  colour. A change that shows in grey and vanishes in colour needs material help (a fine light
  line along the edge) to exist.

## Smooth or mechanical

Scripts make plates, bolts and panel lines effortlessly, so scripted models drift toward greeble.
A head covered in bolted panels and filigree was judged not bad, but too mechanical. What the
references had instead was smoothness: large continuous, glossy surfaces where detail is rare and
integrated.

The version that was approved: one fused, continuous shell; a few thin seams; soft filigree in two
places only; smooth blades with one sharp edge; a lacquered dark surface under long reflection
bands. Start from large continuous surfaces and add detail sparingly. Mechanical richness is a
style to choose on purpose, not a default.

## Ornaments

What we learned from making-of articles by sculptors, then confirmed in our own gates:

- Ornaments are **designed for their zone** (a brow band, a cheek plate), symmetric, framed by a
  smooth border. A uniform repeated tile over the whole surface reads as wallpaper.
- They are laid **with the form** and merged into it, sitting flush, not floating on top.
- Fewer and thicker reads better from a distance than many and thin.
- About 90 % symmetry: mirror one side and vary it slightly.
- Dense inside a panel, smooth outside. Sparse motifs (one per panel) read as labels; a panel filled
  to 80-90 % with growth at three scales (main curves that follow the border, volutes that branch
  from them, tendrils that fill the gaps) read as carved ornament.
- Two levels of relief: raised ribbons and an engraved ground between them.

A generator that worked: draw each motif as 2D paths in the panel's own frame, project every point
onto the mass along the panel's mean normal, sweep a flat bevelled ribbon along the path, remesh
each panel's ribbons at a fine voxel size and join them to the mass with an exact boolean. Keep
the ribbons as separate objects in the file too: the bake needs them.

One trap in the engine: what glows? We lit the recessed ground under dark ribbons, and the result
read as lace, then as red patches. On the reference, the **raised ribbons** caught the light on a
dark ground continuous with the skin. Inverting it, with the emission fading toward the panel
border, fixed the read.

## Size detail in pixels

Detail that is thinner than a pixel at the hero framing does not exist. Engraved grooves 2 mm wide
on a two-metre head were under one pixel at 1080p: invisible, and with mipmaps they averaged away
completely. Doubling their width made them readable.

Measure instead of guessing: project the model through the hero camera and print widths in pixels
at the delivery resolution. As a starting point, aim for ribbons two to three pixels wide at the
hero framing, then verify on the render and again from the closest shot in the brief.

## Organic forms by script

This is the hard case. Organic sculpture is thousands of strokes judged by eye, and a
code-render-look loop is slower than a hand. What we know:

- **Welded primitives fail.** A stocky body made of welded masses was judged awful after four
  chained gates. It is the same failure as the dragon. A heart of metaballs and swept vessels then
  failed live in the engine, although it passed the clay gate.
- **Start from an artist's base.** In a blind test on a lower face, Blender Studio's Human Base
  Meshes head (CC0), alone, ranked just below two professional references. Six rounds of drawing
  the same zone from nothing ranked last and were taken for an automatic process. Check the
  licence of each asset in its metadata as well as in the bundle's readme.
- **Strokes on a good base can make it worse.** Narrow numpy ridges and pinches (0.2 to 0.5 mm) read
  as traced lines, not as changes of plane. **Blender's real sculpt brushes, driven by script along
  the same lines, won where they lost**: see `sculpt-brushes.md` and `scripts/blender_sculpt_strokes.py`.
  Keep a pass only if it wins a blind before/after at 100 %.
- **If you draw by profiles, end every profile tangent.** A relief built from sections (lip
  profiles, a Cupid's bow, a chin) is far better than assembled volumes, but any profile that
  ends with a slope makes a panel edge. Use smoothstep falloffs, and fade the relief before the
  edge of its box.
- **Landmarks from the base.** Ray-cast a depth map from the front (0.25 mm steps), find the
  creases and the most convex edges, then fit the curves with a smooth polynomial before brushing
  along them. Raw detections zigzag. Start each ray in front of the surface, within its length:
  a miss falls back to the nearest vertex, and every stroke lands on the nose tip.
- **An anatomical base saves the day.** A parametric human base mesh (real anatomy, a rig and
  weights included) turned the same body into something judged simple, but a start. If downloads are
  refused, say plainly that anatomy by script is the risk.
- **Scripted brushes work on a subdivided mesh.** Implement brushes as array operations on vertex
  coordinates (move along the normal with a falloff around a guide curve). Lay guide curves on the
  surface and **smooth them before carving**: brushes that snapped the curve vertex by vertex
  produced zigzag cracks.
- **Push a witness zone in short rounds.** A hand went through 17 rounds of under a minute each,
  every round captured at 100 % next to the reference crop, and reached in an hour a level the
  first draft gave no hint of. A lower face drawn from nothing did not repeat it: it became
  readable, not professional.
- **Make the loop fast.** Workbench renders headless in about 0.5 s per view:

  ```python
  scene.render.engine = 'BLENDER_WORKBENCH'
  shading = scene.display.shading
  shading.light = 'MATCAP'
  shading.studio_light = 'clay_studio.exr'    # grey clay; then 'ceramic_dark.exr' for a glossy read
  ```

  Three views in two matcaps, a contact sheet and a rebuilt mesh took about 10 s per round.
- `bpy.ops.sculpt.brush_stroke` needs a window: it works in a Blender launched without `-b` (the
  script quits when done) and in a live MCP session, not in background mode. Reported by others and
  not re-tested here: automatic skinning weights fail on meshes made of several loose parts or with degenerate
  faces (transfer weights from a clean mesh instead). `scripts/blender_inventory.py` reports both
  conditions.
- Blender 4.5 has signed-distance grid nodes in Geometry Nodes (`Mesh to SDF Grid`,
  `SDF Grid Boolean`, `Grid to Mesh`). We used the voxel remesh modifier, not these.

## Parts that move

Decide what moves before fusing and before baking. A jaw fused into the head had to be cut out
again for animation, and a morph target aimed at the old shell had to be redone.

- Each moving part is its own object with its own pivot, exported as its own node.
- Hide the junction: an overlap inside the mass, or a carved seam.
- Bake each moving part against its own high-poly, in the rest pose.
- Rigid mechanisms (jaws on hinges, blades that fan out, rings that turn by notches, irises) are
  the kind of motion a script animates well. Acting with a body is not (see
  `animation-and-life.md`).

## API notes that cost us time

- Many operators depend on mode, active object and selection. Set all three every time.
- To freeze modifiers into a mesh, use `bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph))`
  after `bpy.context.view_layer.update()`.
- When you bake world transforms into a mesh with `mesh.transform(matrix)`, flip the normals if the
  matrix determinant is negative (mirrored objects).
- Custom per-vertex data survives glTF export when the attribute name starts with an underscore
  and `export_attributes=True` (three.js then exposes it under the lowercased name).
- An extension installed from the Blender extensions platform is enabled in a factory-startup
  script with `bpy.ops.preferences.addon_enable(module='bl_ext.user_default.<id>')`;
  `addon_utils.enable` failed for us.
- EEVEE and Cycles do not treat light settings identically. Compare one still in both before
  assuming a look carries over.
- Offline cost, for planning (one Apple-silicon laptop): 16-18 s per 1080p Cycles frame at 96
  samples and 88 s at 1024 samples on a simple scene; 59 s per frame on a complex one, which is
  about 13 hours for a 13-second clip at 60 frames per second. Announce long computations.
