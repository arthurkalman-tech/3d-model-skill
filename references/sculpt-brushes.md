# Finishing a form with Blender's real sculpt brushes, by script

The only scripted finishing pass that beat an artist's base in a blind test. Read this at step 3 (forms) for any
organic subject, and for any surface where an edge, a plane or a fold has to read as sculpted.

## Contents

- What was tested, and what won
- How a sculptor's gestures map to brushes
- Running strokes: in a launched window or a live MCP session
- Where the strokes go: landmarks read from the surface
- The pass, in order
- Checking a pass
- Traps

## What was tested, and what won

A lower face (nose base to chin, both mouth corners) was finished five ways and judged blind in grey clay, by a
reviewer who did not know the hypothesis, against the untouched artist base (Blender Studio's Human Base Meshes, CC0),
subdivided to the same density (see "Checking a pass"):

| Method | Blind verdict against the bare base |
|--------|-------------------------------------|
| Drawn from nothing (fused SDF volumes, then a relief drawn from profiles), 6 rounds | Ranked last of six panels; "automatic, about 85 % sure" |
| Base + numpy strokes along detected lines (ridges and pinches of 0.2 to 0.5 mm) | Lost: "a segmented contour, a hard highlight along the mouth line, a traced edge" |
| Base + contact pass (lips pressed, volume pushed forward) | No visible difference |
| **Base + real brushes, third plan (below)** | **Won, from the front and from three-quarters, "visible at first glance"; the owner, shown the same pairs, picked it in both (the sides were shuffled, but that answer was offered first: not a strict blind test)** |

What the winning pass changed: a readable plane on the upper lip, a clean edge at the vermilion border, a defined
mouth line to the corners. What it still lacked: the upper lip read as a ribbon of constant thickness, mirror
symmetric; hard highlight points at the corners; the rest areas (folds, chin) stayed generic. Plan the next pass on
those.

**What to expect.** Fresh agents given this skill, the base and a reference, without the earlier rounds, got smaller
gains against a same-density control: on the lower face, a narrow win from the front and a narrow loss from
three-quarters, after rejecting the worked example as replayed; on the eyes, 60 % from both views, the only visible
change an upper-lid crease that read as "a cord laid on". This is a finishing gain of a few points, earned over several
duel-checked plans. It does not turn a base into professional sculpture, and it does not make a design original.

## How a sculptor's gestures map to brushes

| Gesture | Brush (Blender 4.5 Essentials) | Typical radius at 0.07 mm/px | Strength | Note |
|---------|--------------------------------|------------------------------|----------|------|
| Cut a plane | Flatten/Contrast | 2 to 5 mm | 0.2 to 0.35 | Two short strokes on either side of a centre line make the two planes of an upper lip |
| Sharpen a convex edge | Pinch/Magnify on the edge, plus Flatten just beside it | 1.0 mm / 1.6 mm | 0.25 / 0.22 | **Not Crease**: a crease digs a trench around a ridge |
| Groove a concave line | Crease Sharp | 0.6 mm | 0.15 or less | Only where the base has no line yet; on an existing line it notches it |
| Build a soft ridge (philtrum column, tendon) | Clay Strips | 2.0 mm | 0.12 | Under 1.5 mm it reads as a thin drawn line |
| Hollow a fold (sulcus, under-lip) | Clay, inverted, then Smooth | 4 mm / 3 mm | 0.12 / 0.25 | Clay Strips at 2.2 mm made an engraved line, spotted blind |
| Deepen a corner | Clay, inverted, short | 1.4 mm | 0.2 | |
| Fill out a volume | Inflate/Deflate | 2.5 mm | 0.12 | Very little goes a long way |
| Keep an edge soft | Smooth along it | 1.5 mm | 0.3 | |
| Change a proportion | Elastic Grab, Snake Hook, Pose | large | — | This is where an original design starts from a generic base |

Strengths above about 0.35 on the small brushes produced cuts and bumps in our tests; build up with several light
passes instead.

## Running strokes: in a launched window or a live MCP session

`bpy.ops.sculpt.brush_stroke` needs a window and a 3D view; it does nothing useful with `-b`.
`scripts/blender_sculpt_strokes.py` handles both cases:

```bash
# A Blender with a window, launched by script: it sculpts, saves and quits (several can run side by side).
blender model.blend --window-geometry 0 0 1280 800 --python scripts/blender_sculpt_strokes.py -- \
    --object Head --plan plan.json --out sculpted.blend --levels 4 --apply
```

In a live Blender driven through an MCP server, import the file and call `run_plan(obj, plan)`; work in a scene of
your own (`bpy.data.scenes.new`) and never delete the user's objects.

The plan is JSON: a view (target, the direction it looks along, framed height) and a list of strokes (brush, radius in
millimetres, strength, inverted or not, points in world space). The script resamples each stroke at a quarter of its
radius, converts the radius to pixels at the view's scale and checks the active brush before every stroke.

## Where the strokes go: landmarks read from the surface

Strokes laid by eye in code miss. Read the lines from the form itself. The whole path, as checked on the base head
(it reproduces the pass the owner picked):

```bash
# 1. the lines of the zone, read on a depth map and fitted (headless)
blender -b head.blend --python scripts/surface_lines.py -- --object Head --spec lines.json --out curves.json
# 2. a plan from the lines: the worked example for a lower face; copy it and adapt it for another zone
python3 scripts/example_lower_face_plan.py curves.json plan.json
# 3. the strokes, with the real brushes (needs a window)
blender head.blend --window-geometry 0 0 1280 800 --python scripts/blender_sculpt_strokes.py -- \
    --object Head --plan plan.json --out head-finished.blend --levels 4 --apply
```

The lines spec used for the lower face is in the docstring of `surface_lines.py`. What it does, step by step:

1. Ray-cast a depth map from the hero direction at 0.25 mm steps over the zone (`BVHTree.ray_cast`).
2. Find each line as an extremum along the cross direction. For a face: the mouth line is the deepest point near the
   middle; the upper vermilion border is the most forward point of the upper lip; the lower border is the most convex
   turn below the lower lip's most forward point; a fold is the most concave point of its band.
3. Find the ends where the feature stops being one (for example where the mouth line stops being concave: the
   corners).
4. **Fit each detected curve with a smooth function** (an even polynomial of degree 4 to 6 across the zone). Raw
   detections zigzag, and strokes laid along them look like a segmented contour.
5. Project the fitted curves back onto the surface; those are the stroke paths.

Start each ray in front of the surface and within its reach. A ray that misses falls back to the nearest vertex, and
in one of our runs every stroke landed on the nose tip.

Watch for gaps. The base mouth was slightly open: rays through the slit found a "crease" ten centimetres deep. It set
the bar for the corners far too high (they were cut at half the mouth's width), and it made the mouth line zigzag in
depth, ten times longer than the mouth, so the strokes along it landed their dabs in the wrong places and notched the
corners. `surface_lines.py` caps the depth contrast and keeps each point within 2 mm of the skin just above and below
it.

## The pass, in order

A sculptor works from large to small. So does the plan:

1. **Planes**: flatten the planes the form needs (two planes of the upper lip either side of the philtrum, the front
   of the chin).
2. **Edges**: pinch the convex edges and flatten beside them (the vermilion border).
3. **Hollows**: grooves only where missing, then corners and folds, wide and soft.
4. **Polish**: inflate a volume a little where it should be full; smooth the edges that must stay soft.
5. **Break the mirror**: vary each stroke a little between left and right (position, strength, length). A perfectly
   symmetric result was the first thing the blind reviewer named as automatic.

## Checking a pass

- **Duel against a control of the same density.** A base of a few thousand vertices renders faceted; subdivision alone
  beats it. Compare the finished pass with the base subdivided to the same level, without strokes. Against the raw
  base, two runs "won clearly"; against the control, one won narrowly and one lost from three-quarters.
- Render the zone with the same camera and matcaps before and after (Workbench, about 0.5 s a view).
- Look at 100 %: a cut, a notch or a drawn line shows there first.
- Then a blind duel: the two versions, left and right shuffled, front and three-quarters, to a reviewer who is not
  told which is new. Keep the pass only if it wins and the difference is visible without being pointed at.
- After two passes that do not win, change the gesture or the brush, not the strength. Before abandoning the brushes,
  check the three silent causes below (brush radius against the edge length, multiresolution level, active brush):
  a run that destroyed a muzzle had brushes of 5 to 9 mm on a mesh with 11 mm edges.

## Traps

- **Radii are for a lower face 50 mm wide.** Scale them with your zone (a head ten times bigger needs radii ten times
  bigger), and keep every radius above three edge lengths of the mesh you sculpt; `stroke()` refuses one below.
- **Subdivision shrinks the form and smooths everything.** Catmull-Clark pulls the surface inside its cage, so the face
  loses volume and the rest of the head changes too. Before subdividing, fit the cage so that the subdivided surface
  passes through the original vertices (a few iterations of `v += original - subdivided(v)`), and check the deviation
  outside the zone you finish (one run measured 0.28 mm on average, 3 mm at the ears).
- **The worked example is a starting point, not a recipe.** Replayed as is on the same base by a fresh agent, it was
  rejected ("a hard cornice on the upper edge, a striped philtrum"); the agent's own second plan, with a softer edge
  (Smooth instead of Flatten) and wider philtrum columns, won its duel.

- **The brush library loads asynchronously.** In a fresh session, `brush.asset_activate` can silently leave the
  previous brush (Draw) active while the console says "Asset loading is unfinished". Every stroke is then drawn with
  Draw, and a face inflates. Check `tool_settings.sculpt.brush.name` after activating, and wait and retry if it is
  wrong. The script does this.
- **Sculpt on the finest multiresolution level.** Subdivide in Object mode, then set the modifier's `levels`,
  `sculpt_levels` and `render_levels` to `total_levels`. Strokes on a coarse level smear whole areas, such as nostrils.
- **One stroke element is one dab.** Sending a dense curve as is (a point every 0.25 mm for a 2.5 mm brush) more than
  doubled the dabs and the effect. Resample at an exact arc-length step.
- **Set the view through `region_3d`.** `view3d.view_selected` and `view_axis` animate (smooth view) and do not move
  the view within the same script.
- **The stroke element keys changed.** In Blender 4.5 there is no `pen_flip`; the error message lists the valid keys.
