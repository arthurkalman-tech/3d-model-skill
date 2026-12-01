# Local generation: from a text brief to concept images to a 3D base

The path that produced the project's first asset judged "at the level" by its owner, after scripted modelling had
been judged "too simple" again and again: concept images generated locally from a written brief, chosen by the
user, turned into a textured 3D model by an image-to-3D model, then given a rebuilt material and light with this
skill. Everything runs locally on an Apple silicon Mac. Read this at step 2 (the design gate) when the user allows
generation, and before any download.

## Contents

- What it is good for, and what it is not
- The chain
- Consent, licences, downloads
- Install (macOS, Apple silicon)
- Other machines, and no generation at all
- Memory: the two guards, and the settings that held
- Changing a concept in one sentence
- Writing the concept prompts
- From image to 3D
- Rebuilding the material: a material plan and zones
- What is still weak
- Lessons

## What it is good for, and what it is not

Scripted modelling places every element by hand: a few dozen decisions per model, where a professional asset holds
thousands. However carefully it is done (layered plates, clean surfaces, uniform bevels, scanned textures), the
result stayed "simple" for the owner. Generation brings that density of decisions.

- **An image-to-3D model reproduces the richness of its input image; it does not invent it.** A sober render of a
  scripted mask came back as the same sober mask in 3D (with eyelids added). A rich concept came back rich. So the
  quality is decided at the concept image.
- From one three-quarter image it builds the whole object, the hidden sides included, with plausible forms. Forms
  come out a little softer than the image, and small features (lens-like eyes, thin chains) may change.
- It does not replace the user's choice. The concept images are the design gate: several directions, the user
  chooses.

## The chain

1. **Brief** (step 0) with the user, plus: may models be downloaded (about 40 GB in all), is the use commercial?
2. **Concepts**: four directions, two seeds each, from written prompts (about 15 s per image). Show them side by
   side. The user picks, mixes, asks for new directions (a new direction is seconds away), or asks for a change to
   the chosen image in one sentence ("the same mask, the slit in cyan"): an edit keeps the rest of the image.
3. **Cut the concept** into an RGBA image (`scripts/generation/concept_alpha.py`). It checks the background is plain
   and the subject is not cut by the frame, and its alpha lets the image-to-3D model skip its background-removal
   model (non-commercial licence, see below).
4. **3D**: the RGBA image through the image-to-3D model. Measured at the safe settings: 2 to 4 minutes for a hard
   object (six runs, 116 to 225 s), 10 min 37 for a helmet with grilles, bolts and straps; 16 to 23 minutes for a furry creature head, of which about 20 in the final UV
   unwrap of the export, and one export failure in three runs. Say the expected duration before the run.
5. **Check in clay** from three views (`blender_clay_views.py`), like any base: it must read without its texture.
6. **Material and light**: rebuild the material from the generated albedo (`blender_hero_lookdev.py --remap 1`),
   then light it with the usual recipe. Judge next to the concept.
7. **Then the usual steps**: clean-up where needed, export, engine, cost, life. A generated mesh is dense (about
   200,000 faces after simplification) and has a baked texture: budget it like any hero.

## Consent, licences, downloads

Show each download before it happens (link, author, licence, size). What the project used, checked in November 2026:

| Part | Licence | Notes |
|------|---------|-------|
| mflux (code, image generation on MLX) | MIT | `pip install "mflux>=0.24"` |
| FLUX.2 klein 4B (weights, text to image) | Apache 2.0, commercial use allowed | not gated; about 22 GB in the Hugging Face cache |
| mlx-spatial (code, TRELLIS.2 on MLX) | MIT | pin the commit the project ran: `d2cc98ef7fb2166dc7e3b826b487e80f6f5027dc` (the release 0.0.3 did not read the 8-bit bundle) |
| TRELLIS.2 weights (Microsoft), in the 8-bit bundle | MIT | |
| DINOv3 ViT-L/16 (Meta), in the bundle, needed | DINOv3 License (read in full, version of 19 August 2025) | free to use, copy, modify and redistribute, commercial use not excluded; conditions: redistribute only with a copy of the agreement, comply with law and trade controls, no military, weapons, nuclear or espionage use, no reverse engineering of its components, acknowledge it in research publications; California law |
| RMBG-2.0 (BRIA), in the bundle, avoidable | **CC BY-NC 4.0, non-commercial** | only used for images without an alpha channel. Give an RGBA image (`concept_alpha.py`) and leave out `--rmbg-root`; to be sure it is never used, download the bundle without it (`--exclude "rmbg/*"`) |

Tested: with the `rmbg/` folder absent from the weights root, `validate` reports `ready=True` and an RGBA concept
went through the whole image-to-3D run (3 min 54, peak 3.3 GB).

The bundle (about 11 GB, not gated) says that its complete use is non-commercial because of RMBG-2.0. Without the
RMBG files and with RGBA inputs, what remains is MIT (TRELLIS.2, mlx-spatial) and the DINOv3 License. That is a
reading of the licence texts, not legal advice: for commercial work, have it checked.

A public skill or repository must not redistribute the weights: each user downloads them.

Excluded, from a research pass in November 2026 (licences of Hunyuan3D and the FLUX.2 models read on their pages; the
others from summaries of their repositories and model pages, where a repository and its model page sometimes
disagreed: check a model's own licence text before relying on this list either way):

- **Not licensed in the EU, the UK or South Korea** (Tencent licence: "does not apply" there): Hunyuan3D 2.0, 2.1,
  Omni and Part, Hunyuan3D-Paint, HY-Motion 1.0 (text to motion), BPT (its repository carries the same licence,
  although its model page says MIT: the stricter text is retained). Make-It-Animatable 2 builds on Hunyuan3D 2.1's
  shape encoder: treat it as excluded too until that is cleared.
- **Non-commercial**: FLUX.2 klein 9B, FLUX.2 dev, FLUX.1 Kontext dev, Qwen-Image 2.1, PartPacker, RGB-X,
  RigAnything, ActionMesh, SUPIR, and motion models trained on SMPL or AMASS data (MoMask, MDM, MotionGPT, EDGE). Generated images and models are new work, but write prompts without names of
existing characters, brands or living artists.

## Install (macOS, Apple silicon)

Two separate environments (uv), each with its own Python:

```bash
# text to image
uv venv flux/.venv --python 3.13
uv pip install --python flux/.venv/bin/python "mflux>=0.24"
HF_HOME=flux/hf flux/.venv/bin/hf download black-forest-labs/FLUX.2-klein-4B

# image to 3D
uv venv trellis/.venv --python 3.13
uv pip install --python trellis/.venv/bin/python \
    "mlx-spatial @ git+https://github.com/appautomaton/mlx-spatial.git@d2cc98ef7fb2166dc7e3b826b487e80f6f5027dc"
trellis/.venv/bin/hf download appautomaton/trellis2-mlx-8bit --local-dir trellis/weights/trellis2-mlx-8bit \
    --exclude "rmbg/*"                                  # RGBA inputs only: no non-commercial background removal
trellis/.venv/bin/mlx-spatial-trellis2 --root trellis/weights/trellis2-mlx-8bit validate     # ready=True
```

The released mlx-spatial 0.0.3 did not read the 8-bit bundle; commit `d2cc98e` of its main branch did. It is a
young project (one maintainer, a few dozen stars in November 2026): pin the commit, and keep the fallback below in
mind. Downloads can stop silently when a session ends: rerun the same `hf download`, it resumes, and check there is
no `*.incomplete` file left.

Fallback if mlx-spatial breaks: trellis-mac (github.com/shivampkumar/trellis-mac, MIT, PyTorch on the Mac GPU),
reported at 5 min 13 s on an M4 Pro with 24 GB. Not run in the project; texturing a given mesh with it was not
found.

## Other machines, and no generation at all

The skill does not depend on generation: without it, step 2 uses rough clay variants and the scripted tools, which
remove the known failures but stayed "simple" for the project's owner. What changes by machine (only the Apple
silicon path was run in the project):

- **Linux or Windows with an NVIDIA GPU**: the official TRELLIS.2 (github.com/microsoft/TRELLIS.2, MIT) needs an
  NVIDIA GPU with at least 24 GB of memory and installs with its own `setup.sh` (CUDA). FLUX.2 klein 4B runs
  through Hugging Face diffusers or ComfyUI. GPU memory is separate from system memory there: running out raises
  an error instead of freezing the machine, but keep one generation at a time.
- **Apple silicon with 16 to 32 GB**: stay at the 512 pipeline and a 1024 texture, generate concepts one seed per
  process, in 4-bit (`concept_sheet.py --quantize 4`), lower `mlx_guard.py`'s limit to about half the memory (it
  ends a run that passes it), and close other heavy applications. Not run on such a machine.
- **No suitable GPU**: no local generation. Use concept art from the user, or the scripted path. A hosted service
  is a cost and sends the brief outside: only with the user's explicit agreement.
- **Hunyuan3D** was not used: its licence does not apply in the EU, the UK or South Korea. Check each model's
  licence for the user's country and use, model by model.

## Memory: the two guards, and the settings that held

This is not optional. On a 48 GB Mac, an image-to-3D run on a busy image (a subject in front of a detailed mandala)
filled the memory and forced a restart, twice, once in "economy" settings, under a watchdog that watched the
process's memory. MLX allocates unified (Metal) memory, which does not appear in the process's resident memory:
that watchdog saw nothing.

- Run every generation through `scripts/generation/mlx_guard.py`, which caps MLX memory inside the process, and
  `scripts/generation/system_guard.sh`, which watches the memory available to the whole system. MLX's own
  `set_memory_limit` is not a cap (with a 2 GB limit a generation went on to 7.4 GB), so `mlx_guard.py` also ends
  the process (exit code 3) when MLX's active memory passes the limit. Both stops were tested on purpose: a 2 GB
  limit ended an image generation in 3 s, and a threshold above the free memory ended a command at once (exit
  code 137).

```bash
G=<skill>/scripts/generation
trellis/.venv/bin/python $G/concept_alpha.py concept.png concept-rgba.png --sheet alpha-check.png   # exit 2 = stop
$G/system_guard.sh 6 run.log -- trellis/.venv/bin/python $G/mlx_guard.py 16 mlx-spatial-trellis2 \
    generate-textured trellis/weights/trellis2-mlx-8bit concept-rgba.png --output model.glb \
    --dino-root trellis/weights/trellis2-mlx-8bit/dinov3 \
    --pipeline-type 512 --seed 42 --texture-size 1024 --max-num-tokens 32768
```

- One generation at a time. Ask the user before a heavy run, and say what is running.
- Measured with these settings on an M5 Pro, 48 GB: image to 3D at 512 in 1 min 56 to 3 min 45 for hard objects,
  MLX peak 5.8 GB, about half of it in the export; 16 to 23 min for a furry creature head; text to image at
  1024 x 1024 in about 14 s, peak 8.1 to 8.6 GB with one seed per process and 11.8 GB with two seeds in one process
  (`concept_sheet.py` does the latter: pass `--one-seed-per-run` on a smaller machine); an image edit at 1024, peak
  about 10 GB. The `1024_cascade` pipeline with a 2048 texture
  took 6 min on a simple image and overflowed on a busy one: keep it for simple, isolated subjects.
- The input image must show the subject alone on a plain background. Background removal did not isolate a subject
  from a busy background, and the whole picture became "the object". `concept_alpha.py` refuses such an image (the
  one that forced the restarts fails three of its checks).

## Changing a concept in one sentence

When the user likes a concept but wants one change, edit it instead of generating new directions: the edit keeps
the rest of the image (tested: "the same mask, but the central glowing slit is bright cyan" changed the slit and left
the leaves, the inlays and the pendants nearly as they were). It uses the same weights, offline:

```bash
HF_HOME=flux/hf HF_HUB_OFFLINE=1 $G/system_guard.sh 6 e.log -- flux/.venv/bin/python $G/mlx_guard.py 16 \
    mflux-generate-flux2-edit --model flux2-klein-4b -q 8 --image-paths concepts/B-s7.png \
    --prompt "the same <object>, but <one change>; keep everything else identical, same view, plain pure black background" \
    --width 1024 --height 1024 --seed 7 --output concepts/B-s7-edit1.png
```

Image-to-3D takes a single image: other views made by editing ("the same mask seen from the back") can serve to
check a design, not to feed the 3D.

## Writing the concept prompts

- One sentence of design per direction, rich from the start: several sub-assemblies (a crown, side pieces,
  pendants, a mechanism), the materials, one accent, the focal point. "Too simple" was never fixed later by adding
  detail to a sober direction; it is decided here.
- The same framing suffix for every direction, so that the images are comparable and ready for image-to-3D:
  `single isolated object, centered, three-quarter front view, plain pure black background, dramatic studio
  lighting, highly detailed sculpture, sharp focus, product render`.
- Four directions, two seeds each, one contact sheet. Name the directions by what they are, not by number.
- The image model does not count: "three glowing eyes" gave a raven with one. Unusual numbers of parts are drawn
  later (an edit, or by hand), not asked of the concept.
- A piece of the subject drawn detached (a salamander's tail tip floating beside it) is dropped by the cut
  (`concept_alpha.py`: a piece under 5 % of the subject, more than 2 % of the image away from it).

```bash
HF_HOME=flux/hf HF_HUB_OFFLINE=1 $G/system_guard.sh 6 a.log -- flux/.venv/bin/python $G/mlx_guard.py 16 \
    mflux-generate-flux2 --model flux2-klein-4b -q 8 --prompt "<design sentence><suffix>" \
    --width 1024 --height 1024 --seed 7 --output concepts/A-s7.png
```

## From image to 3D

```bash
blender -b --factory-startup --python scripts/generation/blender_import_glb.py -- model.glb model.blend
blender -b model.blend --python scripts/blender_clay_views.py -- --out clay/ --size 900x900 --lens 85
```

Judge the clay from three views against the concept. If a part came out wrong, try another seed (a few minutes)
before editing the mesh.

## Rebuilding the material: a material plan and zones

The generated texture is a good map of where each material is, and a poor material: the project's obsidian came
out as silver plastic, the bronze washed out. So the material is rebuilt, zone by zone, from a short material plan:

1. **Write the plan** when the concept is chosen: 2 to 5 materials, each with a look from `scripts/generation/looks.json`
   (obsidian, obsidian-satin, gold, bronze, bronze-patina, copper, silver, steel, chrome, pearl-metal, nacre,
   porcelain, ceramic-matte, enamel, lacquer, marble, stone, jade, skin, wet-skin, fur, moss, bone, wood, cloth, glass,
   emission, brass, leather, or `albedo` to keep the generated texture), and where its colour is in the concept:
   `"pick": [[x, y], ...]`, one to five pixels of the concept on its typical shade (not a highlight). The colour is
   read there; a pick far from the others is flagged (`WARN pick`). Eyeballed `hint` values (sRGB 0-1) came out too
   dark: a helmet's copper hint matched its leather in the texture, and the leather took the copper. Rendered in the
   project so far: obsidian, gold, porcelain, chrome, silver, bronze-patina, jade, fur, bone, moss, wood, emission,
   copper, brass, steel, skin, cloth, stone, wet-skin; the others are starting values. A zone may override any number
   of its look (`rough`, `coat`, `emission`, `specular`...). Copper, brass and steel take their colour from the
   projected concept (aged metals differ subject to subject; a constant copper came out as pale gold).
2. **Find the zones** in the generated texture: `material_zones.py model.glb plan.json zones/`. It seeds a k-means
   with the hints and weighs hue over lightness (the texture carries baked light: a black glossy surface comes out
   in dark and light greys; with plain colour distances the light greys took the gold zone). The texture's metal map
   is used when it is informative (two clear groups: a chrome-and-porcelain bust, not an all-metal mask).
3. **Look at the zones** on the model before any lookdev: `blender_zone_board.py model.glb zones/ board.png`, flat
   renders with the texture, the zones and the two blended, about a second each.
4. **Paint what the texture lost.** The mask's glowing core came out dark in the generated texture: no segmentation
   can find it. A zone with `"paint": {"view": "front", "polygon": [...], "soft": 0.8}` is drawn on the board's front
   tile (0-1 from its top-left corner) and projected onto the surfaces facing that view (`blender_paint_zone.py`).
   `soft` fades it from the centre to the edge; an emission look with `emission_hot` then ramps from a deep colour at
   the rim to a hot one at the centre. The projection is evaluated in the shader, sharp at any resolution (baked into
   the 1024 texture, a thin slit came out in steps).
5. **Light it**: `blender_hero_lookdev.py --plan zones/ --match concept-rgba.png`, the usual recipe with its exposure
   matched to the concept (the rig was calibrated on a near-black glossy mask: a bronze bell burnt out at its
   default level). It prints `EXPOSURE`: give that value with `--exposure` to the other views, and to the engine
   (`exposure.json`). For the engine, bake the cavity term (`blender_bake_surface.py`) and build the same material
   with `scripts/three/zone-material.js`.

**The concept projected onto the model.** `blender_concept_camera.py` finds the concept's camera on the generated model
(the view whose silhouette matches the concept's alpha: IoU 0.82 to 0.93 on four models, in seconds) and projects
the concept's pixels into a 2048 texture on the faces the concept saw (`albedo-proj.png`); `first_render.py` does it
by default, and every later step uses that texture. Sharper and truer than the generated 1024 texture: a marble
bust's cracks, a fish's glowing dots, a dragon-turtle's scales. Not for openwork thinner than the alignment error
(a lantern's lattice got streaks): `material --no-projection`. A face is projected where the concept sees it, and
the surface's own relief does not hide it: counted as occluders, the wrinkles of an old man's face left 78 % of
its skin with the blurred generated texture, which read as grey metal (hits closer than 0.8 % of the size are
ignored: 34 000 vertices projected instead of 10 800; at 2 %, a samurai's hair locks were ignored too and their black
landed on his face). The search for the concept's camera covers the whole turn: a full-body
animal comes out of image-to-3D side-on. The projection also writes `concept-xy.npy`: where each texel sits in the
concept, for the zones' `concept_box`.

A silhouette can hold still while the camera turns. A hooded old man's outline fitted at IoU 0.964 with the camera
8 degrees too high: his concept's eyes landed on the model's eyelids, his mouth on his chin, and the eye domes sat
on his brows. The camera is now refined on the model's own texture, compared edge for edge with the concept over
14 degrees around the silhouette's camera, and moves only for a clear peak (`TEXTURE agreement` in the log: 0.03 to
0.16 for that face; near 0 on the nine other subjects, whose generated textures are too soft to share the concept's
edges, and whose cameras did not move).

The image-to-3D model can also rebuild a part at another place or size than the concept: a diving helmet's dome came
out taller, its band 50 pixels lower and its portholes 25 lower and spaced otherwise. Projected as is, the concept's
band and brass rings were painted beside the model's in relief: the band doubled, the portholes doubled and out of
line. No camera fixes that. The concept is now warped onto the model along its rows and its columns (edges matched
by dynamic time warping, monotonic, within 8 % of the image: it slides, it cannot tear or smear; `WARP` in the log,
kept in `camera.json`, followed by the eyes), and only where it measurably helps on a texture that shares the
concept's edges at all (agreement 0.06 or more after it). Kept on the helmet (up to 60 pixels), the old man (16)
and the samurai (25, no visible change); not on the seven others, whose soft textures make the profiles noise (on a
marble bust it made things worse). A dense 2D alignment field was tried first and dropped: on those soft textures
it was noise, and gating the projection on it would have cut half the bench.

For what the warp leaves doubled, list the part in the plan, as boxes read on the concept: `"no_projection":
[[x0, y0, x1, y1], ...]`. It keeps the model's own texture, which matches its relief, recoloured zone by zone to the
concept's colours (a shift learnt on the texels the concept saw). Check every part that repeats or lines up
(portholes, eyes, bands, buttons, rivets, teeth) at 100 % in the first render: a doubled outline is this case.

**Real eyes.** An image-to-3D model leaves the eyes as a dull patch of its texture: no cornea, no catchlight; and the
eyes are the focal point of a creature or a face. `"eyes"` in the plan (see `blender_eyes.py`) rebuilds each one as
a dome: the concept's own eye (iris, pupil, eyelid) cropped as its texture, a clear coat of roughness 0.02 for the
wet cornea, a catchlight placed per eye from the camera (Blender: a small card seen only in reflections, computed
so that its reflection lands on the dome; engine: `scripts/three/eyes.js`, a highlight that follows the camera).
Placing them was the hard part: cast from the concept's fitted camera, eyes landed beside their sockets whenever
the silhouettes matched poorly (0.81, 0.82). What held: `"detect": true` (the iris's hue found in the model's own
texture, near the camera's guess: a wolf) or `"tile"` on the zone board's front or side tile, read on a clay view
(a dragon-turtle, a fish). Fur keeps away from the eyes. The concept's eyes are left out of the projection.

Second round, after the owner's "far from perfect":
- **Sharp eyes**: the concept's eye is some 40 pixels wide, so its crop read blurred. An image edit of a crop of it
  (`mflux-generate-flux2-edit`, « the same image, sharper », with the species' eye described: a first wolf edit
  grew a white sclera, a fish's a brown iris) and the concept's own colours put back (the edit's detail on the
  crop's blurred colours, in Lab) give a sharp texture; `"sharp": {"image", "centre", "half"}` per eye, `"flip"`
  for the far eye of a three-quarter concept.
- **Placement**: `"tile"` combined with `"detect"`: the iris's hue searched in the model's own texture near the
  tile point. A ray from the front tile hit a dragon-turtle's brow and the dome sat below its socket, leaving the
  generated eye as a ghost beside it; detected, the two eyes came out symmetric and in their sockets.
- A dome placed from a tile is not foreshortened (dividing by the view angle made a fish's eye oval). Eyelids as
  geometry were tried (a broad textured ring, a thin dark rim): they read as crescents or not at all; off.
- Fur grows up to the eye with short strands at its edge (kept away, it left a bald ring).

On four more subjects (a salamander, a hooded old man, a helmet, an obsidian owl):
- The sharp textures are made by the command: `"sharpen": "<the eye described>"` in the plan's `"eyes"`
  (`eye_sharpen.py`, about 15 s per eye under both guards; `"sharp_from": 0` reuses eye 0's for a barely seen far eye).
- An iris whose hue the body shares (a newt's amber eye among orange embers) grew into one group with the embers:
  a dome as wide as the head. A group much larger than the concept's eye is recentred on an eye-sized patch near
  the camera's guess.
- One eye found of two: the other is its mirror across the head's own plane, found on the surface near the eyes
  (a posed salamander mirrored across y near its head, not across x through its body's centre).
- No eye found (an owl's gold eyes were not in its generated texture): the eyes are placed from the concept's
  camera instead of being dropped (dropped, and left out of the projection, the owl had no eyes at all).

What else a plan can carry, each tested on the bench of six first renders:

- **Real fur**: `"fur": {"length": 0.03, "density": 120000, "comb": 0.65, "saturation": 0.45, "avoid": [...],
  "short": [...]}` on a zone. Blender grows strands (`zone_fur.py`, coloured by the generated albedo, combed
  downwards), the engine draws shells (`scripts/three/fur-shells.js`). A stag-wolf head whose fur the image-to-3D
  model had carved into slabs read as a grey wolf in both. `avoid` keeps strands off the eyes and a bark collar
  (regions of the board's front tile); moss reads best as very short, dense fibres (`length` 0.007).
- **Worn edges**: `"edge_wear": {"color": [0.4, 0.3, 0.15], "amount": 0.85, "from": 0.62}` turns the ridges to bare
  metal (a verdigris helmet with brass edges).
- **A light inside**: `"inner": [r, g, b, watts]` at the plan's top level (a lantern). In the engine, which has no
  shadows, the faces turned towards that light are darkened and tinted by it, and a glowing core fills the inside.
- **The rim's colour**: `"accent": [r, g, b]` (default warm orange; a cool one for a grey wolf).
- **Zones that must stay in a region**: `"where"` (gold only on a crown: by colour alone it took the moss in the
  cracks of a marble bust). Read the region on the concept itself: `"where": {"concept_box": [x0, y0, x1, y1]}` (or
  `"concept_boxes"`), in the concept's pixels, through the projection's map of where each texel sits in the concept
  (`concept-xy.npy`); no board needed first. `"own": true` also keeps the other zones out of the box. Needed whenever
  two materials share a hue: skin and copper (the copper took an old man's face), copper, steel and brass on a
  helmet (all warm in the concept: by colour, the copper took the steel bands), leather straps and brass.
- **A glow at the concept's own colour**: `"emission": "concept"` (with `pick`): the renderers do not scale emission
  with the exposure and the Standard view clips above 1, so a hand-set strength of 6 turned orange embers white.
- **The exposure on the focal material**: `"match_on": "<zone>"` at the plan's top level, when the focal material is
  a minority of the picture (a face in a black hood: matched on the whole subject, the hood set the light).
- **The light rig** follows the matter: subjects mostly of skin, cloth or leather (half of the texture or more) get
  a broad soft key (`--rig soft`; stone, wood, bone and moss kept the default rig, which held on the bench); the default rig was set on a
  black glossy mask (a narrow high key, strips, a strong rim) and turned an old man's face into grey metal.
  `"rig": "soft" | "glossy"` in the plan overrides the choice. A matte cloth also needs `"specular": 0.1` (in the
  `cloth` look): at 0.5 a black hood mirrored the softboxes as grey satin.
- **Small saturated zones among pale ones** (cyan dots on teal-tinted nacre): `"fixed": true` and
  `"snap_chroma": 0.75`, or `"spots"` (by local contrast in the texture or in the cavity map) for studs and dots.
- **Simple plans win on organic subjects**: a dragon-turtle read best with the projected texture as it is
  (`"look": "albedo"`) and only horns, moss and roots as zones, each held to its region; a full skin/stone/moss
  plan split its face between three close colours.
- **Pale reflective matter** (nacre) needs `"reflect_env": 0.8` in the plan: at the default 0.15 it stayed dark grey.
- **Chrome and silver** are rendered with `--reflect_env` (set by `first_render.py`): a light studio seen only in
  reflections; in the black world they reflected black.

```bash
P=trellis/.venv/bin/python; G=<skill>/scripts/generation
$P $G/material_zones.py model.glb plan.json zones/
blender -b --factory-startup --python $G/blender_paint_zone.py -- model.glb plan.json zones/     # if a zone is painted
blender -b --factory-startup --python $G/blender_zone_board.py -- model.glb zones/ board.png --concept concept.png
blender -b model.blend --python <skill>/scripts/blender_hero_lookdev.py -- --out hero.png --plan zones/ \
    --match concept-rgba.png --view front --size 1920x1080 --samples 128 --frame 0.8
```

The quicker `--remap 1` (warm saturated pixels to metal, the rest to obsidian) remains for black-and-gold objects;
it is what the first asset at the level used, and it lost the core.

## One command per stage: `first_render.py`

`scripts/generation/first_render.py` runs the chain and stops at the two gates where the user decides:

```bash
python3 $G/first_render.py new      work/bell --brief brief.json     # concepts and their checks -> gate A
python3 $G/first_render.py choose   work/bell A-s7 [--edit "the gem in red"] [--seed 11]   # cut, 3D, clay -> gate B
python3 $G/first_render.py material work/bell --plan plan.json       # zones, board, hero stills: the first render
python3 $G/first_render.py export   work/bell --to public/models/bell [--flex flex.json]
```

Tools are found in `~/.config/3d-model-skill/tools.json` (paths to the image and 3D environments and to Blender).
One heavy run at a time on the machine (a lock folder), and only with 20 GB available. Image to 3D retries with
another seed on the known export failure. The hero stills' exposure is matched to the chosen concept: two or three
small previews, the subject's mean linear luminance inside its alpha against the concept's (the rig was calibrated
on a near-black glossy mask: a bronze bell came out burnt at its default level, and no rule on the zones held for
every subject). Measured on a ritual bell, end to end: concepts 21 s, image to 3D 3 min 39, material and stills about
a minute; the engine still matched the hero still. Image to 3D on four more subjects: a smooth salamander 1 min 54,
a hooded bust 6 min, an owl 4 min, a helmet with grilles, bolts and straps 10 min 37 (the export's UV unwrap grows with
fine detail, more than with the kind of subject).

The first render's two stills are the concept's own view (`--view concept`, from `camera.json`), with the exposure
matched there, and the canonical front. A full-body animal comes out of image-to-3D side-on (a salamander faced +X):
its "front" is a profile, and only the concept's view compares with the concept. Both are framed on the subject's
extent as the camera sees it, width included (framed on its height, a long salamander overflowed the picture).

## Life: moving parts without cutting, and a head that turns

- **The separate pieces of a generated mesh are not parts.** After welding its UV seams, the leaf mask had 53
  pieces: the separate leaves turned out to be ragged back layers, which an opening only shows as scraps
  (`blender_split_parts.py` finds them, with pivots, if a model does have real ones).
- **Bend instead of cut**: `scripts/three/flex.js` turns regions of the surface in the vertex shader, each drawn as a
  polygon on the zone board's front or side tile, with a hinge and a ramp of weights from the hinge to the tip: petals
  that open on the beat, pendants that swing, a jaw seen from the side. Nothing tears; the surface stretches at the
  hinge, invisible up to about 15 degrees. A jaw opens on what the model has inside: a generated muzzle has no
  modelled mouth cavity.
- **A bust that turns its head**: `blender_head_turn.py` places a neck and a head bone from the mesh's own width
  profile (the neck is the narrowest slice), and Blender's automatic (bone-heat) weights worked on the raw generated
  mesh: a 40-degree turn, 30 consecutive frames, no tear. Its separate pieces (an eyebrow wire, an ear stud) had no
  weight and stayed behind until they took their nearest neighbour's. QuadriFlow retopology was refused in headless
  Blender (cancelled at once on the raw mesh and after a voxel remesh): a turning head did not need it.
- Not tested: a body that acts (text-to-motion models are CUDA-only, trained on non-commercial data, or excluded in
  the EU), facial expressions, cloth.

## What is still weak

- Measured on the bench of six first renders (helmet, lantern, marble bust, porcelain armour bust, dragon-turtle,
  deep-sea fish), after one to six material passes each: all six read as their concept in Blender and in the engine;
  thin dark strands (a dragon-turtle's root beard) stayed darker than the concept through two material changes and a
  fill light; the generated hands-on detail (painted roses, the fine pattern of a porcelain armour) is softer than
  the concept where the concept did not see it.

- An emissive core in the concept (a glowing slit) did not survive in the generated texture: paint it (see above).
- Leaf edges came out slightly irregular, and metal inlays a uniform gold.
- The image-to-3D model sculpts fur as chunky plates: grow fur on it (above); the shells in the engine look fuzzier
  and less stranded than the curves in Cycles. Saturated details (moss) can come out neon in the texture.
- An image-to-3D run can fail at the very end, in the UV unwrap of the export ("chart_ids must be non-negative"):
  run it again with another `--seed`.
- The port's own export report flags its mesh as a "preview" tier: its simplifier is not the reference one, and it
  reports topology gaps. Expect small holes and non-manifold spots; the meshes are fine for rigid objects seen in a
  render, and need clean-up before anything deforms them.
- The generated textures are 1024: fine wear (scratches, chips) seen in a concept is lost, and a material can come out
  duller than the concept (a jade handle came out grey-green; the zone hints are snapped to the texture's hue).
- In the engine (three.js r187, headless Chrome, 1080p, pixel ratio 1, M5 Pro), 60 frames per second held with 40
  copies of a generated mask (7.7 million triangles, its zone material and five area lights): one copy costs well
  under half a millisecond. Not measured at the screen's real pixel ratio in a visible window, nor on Windows, Linux
  or a smaller GPU. A rigged model was not taken to the engine.

## Lessons

- **[user]** After scripted masks judged "too simple" (layered plates, clean surfaces, scanned textures included),
  a mask generated from a chosen concept image was judged "at the level".
- **[self]** Image-to-3D reproduces the richness of its input: a sober render in, a sober model out.
- **[self]** The same chain, run on the other test briefs, gave an android bust with correct anatomy, chrome seams
  and hair strands, and a stag-wolf creature head with muzzle, ears, antlers and bone charms, each in a few
  minutes: far beyond the scripted versions of the same briefs. Organic subjects, where scripting had failed every
  time, work through this path.
- **[self]** A watchdog on process memory did not see MLX memory; two runs forced a 48 GB Mac to restart. Limit
  memory inside the process and watch the system's available memory.
- **[self]** A busy background is part of the object for background removal: render or generate the subject alone
  on a plain background.
