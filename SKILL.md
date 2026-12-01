---
name: 3d-model-skill
description: Build a 3D model to a precise brief with Blender (driven through an MCP server or headless Python scripts), or generate it locally from concept images (text to image to 3D on Apple silicon), and deliver it in three.js (glTF/GLB export, WebGPU and TSL, real-time rendering). Covers the whole path - brief sheet, references and side-by-sides, blockout and clay gate, sculpted forms, material and light, high-poly to low-poly baking, glTF checks, three.js integration, per-item frame cost, animation, critique rounds - with the failure modes of a real project and their fixes. Use this skill whenever the user asks to create, model, sculpt, texture, bake, export or improve a 3D object, character, creature, mask, prop or hero asset, wants a Blender model on the web as glTF, says a model or a 3D scene looks cheap, flat, plastic, too mechanical, lacks detail or lacks life, or needs a custom model in three.js to hold a frame budget, even when they name neither Blender nor three.js.
license: MIT
compatibility: Blender 4.5 LTS or later (headless or through a Blender MCP server), Python 3.8+ and ffmpeg for the clip and GLB scripts, three.js r187 for the integration notes.
---

# 3D models to a precise brief: Blender to glTF to three.js

This skill is a working method, not a library of tricks. It comes from three weeks on a real-time
music-visual project in the browser, where most first versions were judged "cheap" by the person
who had asked for them, and where a few things finally worked. It tells you what to produce at each
step, what evidence lets you move on, and which shortcuts cost days.

Verified on **Blender 4.5 LTS** and **three.js r187** (`three/webgpu` and TSL). On other versions,
check API names in the installed copy before relying on them. Paths such as `references/...` and
`scripts/...` are relative to this skill's folder, not to the user's project.

What it cannot promise: a level of art. The best asset of the project (an obsidian mask rendered in
real time) was judged good, with more to push, by its owner; a scripted dragon and a scripted
dancing body were dropped. Expect the method to save you from predictable failures and to make
quality visible early. It does not replace an eye, and it never lets you write "matches the
reference" without the side-by-side that shows it.

## The loop

Observe references, state choices and risks, prove capabilities, build, look at the renders, name
the visible gaps, fix, look again, present. Each step ends at a **gate**: a piece of evidence you
produce and judge before going on.

| # | Step | Evidence at the gate | Pass when | Read |
|---|------|----------------------|-----------|------|
| 0 | Brief | Filled brief sheet | The user confirmed subject, hero view, delivery mode, budget, download policy | `references/brief-sheet.md` |
| 1 | References | Study notes and 100 % crops | You can say what makes them good in terms of form, material, light, motion | `references/references-and-critique.md` |
| 2 | Design and blockout | Three or four rough clay variants, then the chosen one in grey from three views | The user chose a direction; it reads as the subject in flat grey at 200 px | `references/blender-modeling.md` |
| 3 | Forms | Clay views per zone, scene inventory | Three levels of form exist; before/after is visible without explanation | `references/blender-modeling.md` |
| 4 | Material and light | One still at the hero framing, 100 % crops | It holds next to the reference at the same crop | `references/material-and-light.md` |
| 5 | Bake and export | Maps, GLB, inspection report | Numbers fit the budget, no unexplained warning | `references/baking-and-export.md` |
| 6 | Engine | Engine still next to the Blender still | Same framing holds, live, at the screen's pixel ratio | `references/threejs-integration.md` |
| 7 | Cost | Table of milliseconds per item | Fits the budget with margin, measured live on the target | `references/performance.md` |
| 8 | Life | Short clip, motion and flash checks, 30 consecutive frames | It moves as intended, nothing trembles | `references/animation-and-life.md` |
| 9 | Critique | Three rounds of gaps and fixes | The written richness bar is met | `references/references-and-critique.md` |

Scale the loop to the request. A **prop** (a static object seen from a distance) needs steps 0, 2,
4, 5, 6 and a light pass on 1 and 7. A **hero** (fills the frame, seen close) needs all of them. An
**animated hero** adds a heavy step 8. Decide the tier in the brief, with the user.

## Rules the project paid for

1. **A feature that exists is not a feature that works.** "There is a rim light", "the jaw opens",
   "the test passes" say nothing about the picture. Judge renders, with your eyes, at full size.
2. **Side by side with a reference, at the same crop, before anyone else sees it.** Iterating
   against your own previous version only proves you moved. The comparison judges the level of
   quality, never the resemblance: references are inspiration, not templates.
3. **Change one thing at a time when you are diagnosing, and show a pass only if the before/after
   is visible without explanation.** If you need a paragraph to point at the difference, there is
   none for the viewer.
4. **Measure the cost of each item before optimising anything.** Ours was not the item we
   suspected (see `references/performance.md`).
5. **Ask before you download, and before you change what was asked.** Models, add-ons, motion
   capture and textures need consent and a licence check, item by item. The requested view, palette
   and delivery mode are the user's decisions, not parameters you may tune.
6. **Every gate goes through the side-by-side, even when you are on a roll.** Four gates chained
   without it once piled up on a base that was wrong from the first.
7. **After two tweaks with no visible effect, stop.** Show what works, say what does not, and
   isolate the layer you are tuning before touching its parameters again. This stops the tuning,
   not the method: find the cause first (scale, level, a silent default). A run that dropped the
   sculpt brushes after two failures had brushes smaller than one edge of its mesh.
8. **Exports lie about live playback, and stills lie about motion.** Check the real thing: a
   visible browser at the real pixel ratio, the whole duration, consecutive frames.

## Step 0 - Frame the request

Fill the brief sheet before opening Blender; `references/brief-sheet.md` has the questions and a
template. Three questions avoid most rework:

- **Which view is the hero view?** If the user said "from the front", every gate image is from the
  front. A profile that flatters the model is a different deliverable.
- **Real time or pre-rendered?** A pre-rendered clip is fixed: one duration, one timing. If the
  result must react to live input or play on any content, it has to be real time, and the quality
  constraints follow. Say this before the work, not after.
- **What may be downloaded?** Default to nothing. Show candidates (link, preview, author, licence
  of the model and of its textures, triangle count, rig) and wait for a choice.
- **What makes it original?** Write three design decisions that neither a base mesh nor a known
  design would have: a proportion, a structure, a signature feature. A base gives anatomy, not a
  design; a bust left close to its base read as a generic doll.

Write the richness bar into the brief (see step 9) so that "done" is defined before work starts.

## Step 1 - References

Study references densely: frames at 6 per second or more for motion, a full loop frame by frame,
and 100 % crops of the best frames to see what the quality is made of. Extract principles (a single
dominant form, a light that sculpts, one accent colour, layered material) and write them down.
Never copy a design, a pose or a choreography. Details in `references/references-and-critique.md`.

## Step 2 - The design gate, then the blockout

**Design is the user's call, and it is the step that decides the level.** Before any detail, build
three or four rough variants in grey clay, each a different design decision (a silhouette, a
structure, a signature feature), at the same framing, front and three-quarters, and let the user
choose, mix or reject them. Rough means the large masses and the read: about ten minutes each with
`scripts/blender_hard_mass_kit.py` (a base drawn as profiles, carved ridges, chiselled facets, cuts),
not finished work.

The evidence, from the project: a second ritual mask designed by script alone, five rounds and about
80 minutes of tuning, stayed "an egg with pieces stuck on it" and was never shown. Four rough
variants built in the next half hour were shown instead; the owner picked one, and that one, pushed
through forms, material and light with the same tools, was the first test asset he judged good. The
project's best asset had come the same way: days of rounds, with the owner choosing at each gate.
Tools remove known failures; they do not choose a design.

**When the user allows generation, make the variants as concept images and the base by image-to-3D.**
That is the path that reached the level: four rich directions written as prompts, two seeds each,
generated locally in about 15 seconds an image; the user picks one, or asks for one change in a
sentence (an edit, 15 seconds); the image is cut to RGBA and checked; an image-to-3D model turns it into
a textured 3D model (2 to 11 minutes, longest for fine detail such as grilles and bolts; up to 25 for a furry creature); the skill rebuilds
its material and light. Scripted
masks, however clean, were judged "too simple" again and again; the generated mask chosen this way
was judged "at the level". The model reproduces the richness of the image it is given, so the level is
decided at the concept. Memory guards are not optional (a run filled a 48 GB Mac and forced a
restart). Install, licences, settings and guards: `references/generation.md`.

Then build the chosen variant's primary masses at true proportions, as one coherent form, capture it
in flat grey from fixed angles and look at the thumbnails:

```bash
blender -b model.blend --python scripts/blender_clay_views.py -- --out clay/ --views front,three_quarter,side
```

A model that does not read as its subject in grey at 200 px will not be saved by materials. Judge
it from three views from the first clay: a mask built as a height field read well from the front and
had no skull from the side or three-quarters. In the
project, a dragon assembled from spheres, cones and tubes passed our own review under a dark glossy
material and looked like a spider in grey; more than a day of material and render passes had gone
into it by then. No final-quality render before this gate passes.

## Step 3 - Forms: primary, secondary, tertiary

Work from large to small, one zone at a time. Detail must have a hierarchy: areas of rest, a
density that varies, fewer and thicker ornaments designed for the panel they sit on. Uniform
micro-detail everywhere reads as noise ("messy"), and greeble everywhere reads as "too mechanical".
Large continuous glossy surfaces with rare, integrated detail are what read as finished. Decide
which parts will move and cut them apart before welding or baking anything. See
`references/blender-modeling.md` for the techniques that held (voxel-merged single mass carved with
exact booleans, per-panel ornaments, scripted brushes) and those that did not (welded primitives,
hand-written keyframes).

**Organic subjects** (a face, a creature, a body): start from an artist's base, with consent and a
licence check, make it yours with proportion changes (Elastic Grab, Snake Hook, Pose) and added
structures, then finish with **Blender's real sculpt brushes driven by script** along lines read from
the surface (`surface_lines.py`, then a plan like `example_lower_face_plan.py`, then
`blender_sculpt_strokes.py`). It is the only scripted finishing that beat an artist's base in a blind test; forms
drawn from nothing and numpy strokes lost. Expect a small gain: against the same base subdivided to the same density, fresh test
runs won by a few points at best. Scripted finishing does not make a base professional or original;
design and light do the heavy lifting. Method, brush per gesture and traps:
`references/sculpt-brushes.md`; runner: `scripts/blender_sculpt_strokes.py`.

## Step 4 - Material and light before fine geometry

Light, material and a strong 2D read win over geometry. Settle one hero still first: a key light
that sculpts, a rim that separates the subject from the background, something for a glossy surface
to reflect, one accent colour, and a clear leader for the eye. Make the material layered, never
uniform. Deliver review images without chroma subsampling: thin saturated lines smear in ordinary
H.264 and JPEG and the model takes the blame. See `references/material-and-light.md`.

`scripts/blender_hero_lookdev.py` sets that up in one call (material presets by object name, a key,
strips, a narrow rim, reflection bands, embers for a focal point, a dark background, Standard view,
PNG; `--remap 1` rebuilds a generated model's material from its own albedo), so that you tune a known recipe instead of rewriting a hero script; every test run without it
wrote its own and dropped half of the recipe. When the look is wrong, render each light alone with
`--only` before changing anything:

```bash
blender -b model.blend --python scripts/blender_hero_lookdev.py -- --out hero.png \
    --materials "Mask=obsidian,Inlay*=bronze,Ember*=ember" --view front --size 1920x1080 --samples 128
```

## Step 5 - Bake high to low, export glTF, verify the file

```bash
blender -b model.blend --python scripts/blender_inventory.py -- --max-tris 500000
blender -b model.blend --python scripts/blender_bake_maps.py -- --high High --low Low --out maps/ --size 4096
python3 scripts/glb_inspect.py model.glb --max-tris 500000 --max-texture 4096
```

Bake only what the budget requires: measure first whether the dense mesh is really the cost. Bake
in the pose and space you export. Inspect the exported file, not the Blender scene: modifiers,
hidden objects and export options change the numbers. `references/baking-and-export.md` has
settings, map packing and the export call.

## Step 6 - three.js integration

Load the GLB, rebuild hero materials as node materials by name, set data textures to no colour
space, and reproduce the Blender hero still at the same framing before adding anything. Then check
it live in a visible browser at the screen's real pixel ratio. Version-specific traps (render
targets and pixel ratio, MRT outputs, shader compile stalls) are in
`references/threejs-integration.md`.

Enter this step only after step 4 held its side-by-side. Motion does not save weak forms: a heart
brought into the engine "to see it move" was judged very bad live.

## Step 7 - Measure the cost per item

Set the budget from the target (16.7 ms at 60 frames per second), then measure each item by
switching it off. In the project a 420 000-triangle mask was blamed for a 27 to 46 ms frame; the
mask and everything else took 9 ms, and a full-screen ray-marched background took the rest. Capping
that background's absolute resolution, with fewer steps and a smoothed read, brought the frame to
16-20 ms.
`references/performance.md` explains how to measure and what usually costs.

## Step 8 - Life

A beautiful still object is dead on screen. Life comes from continuous motion, large gestures with
ease in and out, secondary elements, parts that move, and a camera that changes angle. Trembling is
not life: it reads as a bug. Check clips with the scripts, then look at 30 consecutive frames:

```bash
python3 scripts/motion_check.py clip.mov
python3 scripts/flash_check.py clip.mov
python3 scripts/review_sheets.py consecutive clip.mov frames.png --start 12.0
```

See `references/animation-and-life.md`; for music-driven work also read
`references/music-reactive.md`.

## Step 9 - Critique rounds and the richness bar

A list of features sets a ceiling; a bar sets a level. Before showing a result, run at least three
rounds: side-by-side at the same crop, list what the eye hits first, fix the top items, capture
again. The bar, written in the brief: silhouette that reads small; three levels of form with rest
areas; layered material that holds at 100 %; light that sculpts with one accent; a focal point;
detail sized for the closest shot; life, if it moves; integration with its background. A version
you know is under the bar is not a result. Show it only to ask a precise direction question.

End with a **blind duel** when two versions of the same asset compete: the same framing, sides
shuffled, given to a reviewer (a fresh subagent works) who is not told what changed. That is what a
blind reviewer does well: it picked the better of two finishing passes and named the scripted tells.
Do not use it to rank different designs. Checked against an owner's past verdicts, it kept the
professional reference first and the rejected assets last, but it put a detailed glossy dragon above
a mask the owner preferred, under a generic brief and under the owner's own written bar alike, and
the bar made its ranking unstable. Taste between designs is the user's call.

## Presenting, and knowing when to stop

- Show the real deliverable (the engine, live) next to the reference, and say plainly what is still
  weak. Separate what the user decided, what you observed, what you measured, what you assume.
- Do not announce a ceiling before trying. Prove it or disprove it at a gate, on a small witness
  zone pushed in short loops next to the reference. A hand reached in one hour, over 17 short
  rounds, a level the first draft gave no hint of.
- When the same method fails the same gate twice, change the method (an anatomical base mesh, a
  licensed sculpt, another representation) and put the choice to the user. This differs from rule
  7, which is about parameter tweaks on a detail.
- Keep iterations cheap: stills and 3 to 4 second clips at 540p before any full export, one active
  subject at a time, at most two tries per detail.
- Do not hand over without a side-by-side against a reference at the same framing, a blind duel of
  the last major change, and the list of what is still weak.

## Failure modes we hit, and what worked

The full list, with what happened and the fix, is in `references/lessons.md`. The ones that recur:

| Symptom | What it was | Fix |
|---------|-------------|-----|
| "Cheap" although the material is rich | Welded primitives under a glossy shader | Clay gate before any render |
| "Too mechanical" | Bolts, plates and panel lines everywhere | Large continuous surfaces, rare integrated detail |
| "A set of metal plates" | Parts placed next to each other, each outlined | One merged mass, carved; ornaments per panel |
| "Messy" | Micro-detail at one density everywhere | Hierarchy, rest areas, size gradient |
| "Too metallic, not sharp" | True metal plus wide glow plus 4:2:0 review files | Dielectric with coat, tight glow, 4:4:4 |
| "No life" | Small oscillations, one fixed frontal view | Rotation, big gestures, moving parts, a shot per phrase |
| "It trembles, it looks buggy" | Unsmoothed inputs, restarted springs, fast oscillation | Envelopes, superposed springs, nothing above 5 Hz |
| "Barely any difference" | A real change invisible at viewing size | Before/after at the same crop, or do not show |
| "The object is too slow" | A full-screen effect behind it | Per-item cost, resolution cap |
| "Fine in the export, broken live" | Pixel ratio, compile stalls, dynamic resolution | Check live at the real pixel ratio |
| "Not what I asked" | View, context or delivery mode drifted | Brief sheet, ask before changing |
| "A traced line", "a segmented contour" on a good base | Narrow scripted ridges and pinches, a crease on an edge | Real sculpt brushes along fitted lines; pinch an edge and flatten beside it |
| "A generic doll" | A base mesh delivered nearly as is | The design gate with the user before finishing (worked on a mask; untested on a bust); written decisions alone did not fix it |
| "It looks procedural" on an organic subject | Drawn from nothing by script, or sharpened with narrow strokes | An artist's base mesh; keep only strokes that win a blind before/after |

What worked, in one line each: light and material before geometry; a single sculpted mass; a
layered material driven by baked curvature and thickness; high-to-low baking with the dense look
kept; rebuilding materials in the engine by name; per-item cost measurement; one shot per musical
phrase; exposure flares instead of white flashes; side-by-sides at every gate.

## Scripts

All are standalone; prefix their path with this skill's folder when you run them from a project.
Blender scripts were run headless on Blender 4.5, except `blender_sculpt_strokes.py`, which needs a
window (a Blender launched by script, or a live MCP session; both were exercised); the others need
Python 3.8+ and ffmpeg, and were tested against synthetic clips with known answers.

| Script | Use |
|--------|-----|
| `scripts/blender_inventory.py` | Scene QA as it would be exported: triangles, n-gons, non-manifold edges, loose parts, scale, UVs, image colour spaces |
| `scripts/blender_clay_views.py` | Grey captures from fixed angles, with thumbnails, for the clay gate |
| `scripts/blender_bake_maps.py` | Normal and AO maps from high to low poly, with a ray-miss check |
| `scripts/glb_inspect.py` | What is inside a GLB: triangles, primitives, materials, textures, extensions, size |
| `scripts/motion_check.py` | Jitter (back-and-forth ratio), share of calm frames, frozen spans |
| `scripts/flash_check.py` | Flashes per second on the whole picture and per tile, isolated black frames |
| `scripts/surface_lines.py` | The lines of a form (crease, ridge, convex edge, fold) read on a depth map, fitted smooth and laid on the surface, as stroke paths |
| `scripts/example_lower_face_plan.py` | Worked example: lines of a lower face to a stroke plan, in a sculptor's order; the pattern to adapt for another zone |
| `scripts/generation/mlx_guard.py` | Runs an MLX tool (image or 3D generation) and ends it when MLX memory passes a cap |
| `scripts/generation/first_render.py` | The generation chain, one command per stage, stopping at the two gates (concept, clay); state, lock, retries |
| `scripts/generation/material_zones.py` | Finds a material plan's zones in a generated texture; `blender_zone_board.py`, `blender_paint_zone.py` show and complete them |
| `scripts/three/zone-material.js`, `scripts/three/flex.js` | The zones as a TSL material in three.js r187; regions that bend (petals, pendants, a jaw) without cutting |
| `scripts/generation/blender_head_turn.py` | Neck and head bones on a generated bust, weights, a turn in clay frames |
| `scripts/generation/concept_alpha.py` | Cuts a concept on black into RGBA for image-to-3D (no background-removal model) and refuses a busy background or a cropped subject |
| `scripts/generation/system_guard.sh` | Kills a command when the memory available to the whole system falls under a threshold |
| `scripts/generation/blender_import_glb.py` | Imports a generated GLB into a .blend for clay views and the hero still |
| `scripts/blender_hero_lookdev.py` | The hero still with the light and material recipe: presets by object name (obsidian, bronze, chrome, porcelain...), key, strips, narrow rim, reflection bands, embers, `--only` to see one light alone |
| `scripts/blender_hard_mass_kit.py` | Tools for carved hard forms (masks, idols) and for quick design variants: a base drawn as profiles, carved ridges that die into the skin, chiselled facets, voxel fuse, guarded exact booleans, engraved grooves and metal inlays |
| `scripts/blender_sculpt_strokes.py` | Blender's real sculpt brushes driven from a JSON plan of strokes, in a launched window or a live MCP session; checks the active brush and the multires level |
| `scripts/review_sheets.py` | Side-by-sides, contact sheets, consecutive frames, ProRes 4444, all in 4:4:4 |

## Reference files

Read the one for the step you are on; do not load them all. Read each with the Read tool, one file
at a time: a `cat` of several came back as a 2 KB preview, and two test runs worked from half a
brief without noticing.

- `references/brief-sheet.md`: questions, tiers, brief template, consent and licences.
- `references/references-and-critique.md`: studying references, side-by-sides, richness bar, critique rounds, presenting.
- `references/blender-modeling.md`: driving Blender (MCP or headless), blockout, forms, ornaments, scripted sculpting.
- `references/generation.md`: local generation, text to concept images to 3D: chain, install, licences, memory guards, prompts, material rebuild.
- `references/sculpt-brushes.md`: finishing with real sculpt brushes by script: gesture to brush, landmarks, order, blind check, traps.
- `references/material-and-light.md`: lookdev order, layered materials, palette, sharpness, integration.
- `references/baking-and-export.md`: low-poly, UVs, maps, bake settings, glTF export and checks.
- `references/threejs-integration.md`: loading, node materials, post-processing, r187 pitfalls.
- `references/performance.md`: budgets, measuring per item, pixel ratio, resolution, what costs.
- `references/animation-and-life.md`: what makes a subject alive, camera, jitter, measuring motion.
- `references/music-reactive.md`: only for audio-driven visuals; time scales, flashes, shots per phrase.
- `references/lessons.md`: every failure and success of the project, with its fix.
- `references/checklists.md`: one checklist per gate.

## With other skills

This skill stands alone. If more specialised skills are installed (Blender sculpting, retopology,
UV, rigging or lighting skills; three.js materials, loaders, post-processing or performance skills;
a glTF optimisation skill), use them for the depth of their step and keep this one for the order of
the steps, the gates and the evidence.
