# 3d-model-skill

A skill for Claude Code: building a 3D model to a precise brief with **Blender** (through an MCP
server or headless Python scripts) and delivering it in **three.js** (glTF export, WebGPU and TSL,
real-time rendering).

It is a method with gates, not a bag of tricks: brief, references, blockout, forms, material and
light, baking, glTF export, engine integration, frame cost, animation, critique. Every step says
what evidence to produce before moving on. The content comes from three weeks on a real project,
including what failed, and each lesson is marked as confirmed by the person who commissioned the
work or as our own finding.

It does not promise a level of art. It helps avoid predictable failures and makes quality visible
early.

## What is inside

```
3d-model-skill/
├── SKILL.md                      the workflow, the gates, the rules, the recurring failures
├── references/
│   ├── brief-sheet.md            questions, tiers, brief template, consent and licences
│   ├── references-and-critique.md  studying references, side-by-sides, richness bar, critique
│   ├── blender-modeling.md       MCP or headless, blockout, fused mass, ornaments, scripted sculpting
│   ├── generation.md             text to concept images to 3D, locally: chain, licences, memory guards
│   ├── sculpt-brushes.md         finishing with Blender's real sculpt brushes, driven by script
│   ├── material-and-light.md     lookdev order, layered materials, palette, sharpness, integration
│   ├── baking-and-export.md      low-poly, UVs, maps, bake settings, glTF export and checks
│   ├── threejs-integration.md    loading, node materials, post-processing, r187 pitfalls
│   ├── performance.md            budgets, cost per item, pixel ratio, resolution
│   ├── animation-and-life.md     what makes a subject alive, camera, jitter, measuring motion
│   ├── music-reactive.md         audio-driven visuals only: time scales, flashes, shots
│   ├── lessons.md                every failure and success, with its fix
│   └── checklists.md             one checklist per gate
└── scripts/
    ├── blender_inventory.py      scene QA as it would be exported
    ├── blender_clay_views.py     grey captures from fixed angles, with thumbnails
    ├── blender_bake_maps.py      normal and AO maps from high to low poly
    ├── glb_inspect.py            what is inside a GLB
    ├── motion_check.py           jitter, calm frames, frozen spans in a clip
    ├── flash_check.py            flashes per second, whole picture and per tile
    ├── generation/               local text-to-image and image-to-3D: memory guards, GLB import
    ├── blender_hero_lookdev.py   the hero still: material presets, key, strips, rim, bands, embers, --remap
    ├── blender_hard_mass_kit.py  carved hard forms and quick design variants
    ├── surface_lines.py          lines of a form read from its surface, as stroke paths
    ├── example_lower_face_plan.py  worked example: lines of a lower face to a stroke plan
    ├── blender_sculpt_strokes.py real sculpt brushes from a JSON plan (needs a Blender window)
    └── review_sheets.py          side-by-sides, contact sheets, consecutive frames, ProRes 4444
```

## Install

Copy or clone this folder so that `SKILL.md` sits directly inside a folder named `3d-model-skill`:

```bash
# for you, in every project
git clone https://github.com/arthurkalman-tech/3d-model-skill.git ~/.claude/skills/3d-model-skill

# or for one project only
git clone https://github.com/arthurkalman-tech/3d-model-skill.git <your-project>/.claude/skills/3d-model-skill
```

Claude Code lists the skill at the next session start. No other skill is required. If you also have
specialised Blender or three.js skills installed, this one tells Claude to use them for the depth
of a step and keeps the order of the steps and the gates.

## Requirements

- **Blender 4.5 LTS** or later for the Blender scripts (tested on 4.5 only). Driving Blender live
  needs a Blender MCP server and its add-on; headless use needs only the `blender` executable.
- **Python 3.8+** and **ffmpeg / ffprobe** on the PATH for the clip and GLB scripts. No Python
  package to install.
- **three.js r187** is the version the integration notes were checked against. Other versions
  work with the method; check API names in your installed copy.

## Example requests

- "Model an obsidian ceremonial mask in Blender and put it in my three.js scene. It must hold 60
  frames per second at 1080p."
- "This dragon head looks cheap and I can't say why. Can you find out and fix it?"
- "Bake my high-poly statue onto a low-poly and export a GLB under 300 000 triangles."
- "My model looks great in the export and flickers live in the browser."
- "Make this character feel alive on the music; right now it just sits there."
- "I need a low-poly prop of a lantern for a product page, as a GLB."

## The scripts on their own

```bash
blender -b model.blend --python scripts/blender_inventory.py -- --max-tris 500000
blender -b model.blend --python scripts/blender_clay_views.py -- --out clay/
blender -b model.blend --python scripts/blender_bake_maps.py -- --high High --low Low --out maps/
python3 scripts/glb_inspect.py model.glb
python3 scripts/motion_check.py clip.mov
python3 scripts/flash_check.py clip.mov
python3 scripts/review_sheets.py pair mine.png reference.png side-by-side.png
```

Each script documents its options in its header. The Blender scripts never save the `.blend`.

## What was tested

- Blender scripts: run headless on Blender 4.5.14 (macOS, Apple silicon) on a generated scene,
  with known triangle counts and deliberate defects. Baking was tested on CPU.
- `glb_inspect.py`: checked against a GLB exported from that scene (triangle counts, bounding box,
  attributes, materials, animation).
- `motion_check.py` and `flash_check.py`: checked against synthetic clips with known answers (a
  smooth pan, a pan with tremor, a hold, film grain; strobes at 2, 3 and 4 Hz, a strobe confined to
  one tile, a single black frame), with ffmpeg 9.
- `review_sheets.py`: every sub-command run once on test material.
- `blender_sculpt_strokes.py`, `surface_lines.py`, `example_lower_face_plan.py`: run end to end on a
  CC0 base head (Blender Studio's Human Base Meshes), in a script-launched window and in a live MCP
  session; the result was compared blind with the bare base.
- `blender_hard_mass_kit.py` and `blender_hero_lookdev.py`: used to build and light a mask through a
  design gate, three test variants and detail passes (Cycles on Metal GPU).
- Test cases in `evals/` (the `claude plugin eval` format): three briefs, a creature head, a ritual
  mask and a stylised bust, with their graders.
- three.js code in `references/`: API names checked in the r187 sources, **not executed as
  written**.
- Not tested: the design gate run by a fresh agent with a user in the loop (it was run once, by the
  author, on one hard-surface mask; a fresh agent's results with the brushes shrank to a few points,
  so expect the same caution here), the design gate on organic subjects, Windows and Linux, Blender versions other than 4.5, a GPU bake,
  glTF compression.

`flash_check.py` is a screening tool. It is not a certification of photosensitive-epilepsy safety.

## Licence

MIT. See [LICENSE](LICENSE).
