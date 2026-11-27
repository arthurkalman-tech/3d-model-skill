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
- Writing the concept prompts
- From image to 3D
- Rebuilding the material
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
   side. The user picks, mixes or asks for new directions (a new direction is seconds away).
3. **3D**: the chosen image through the image-to-3D model (about 3 minutes at the safe settings).
4. **Check in clay** from three views (`blender_clay_views.py`), like any base: it must read without its texture.
5. **Material and light**: rebuild the material from the generated albedo (`blender_hero_lookdev.py --remap 1`),
   then light it with the usual recipe. Judge next to the concept.
6. **Then the usual steps**: clean-up where needed, export, engine, cost, life. A generated mesh is dense (about
   200,000 faces after simplification) and has a baked texture: budget it like any hero.

## Consent, licences, downloads

Show each download before it happens (link, author, licence, size). What the project used, checked in November 2026:

| Part | Licence | Notes |
|------|---------|-------|
| mflux (code, image generation on MLX) | MIT | `pip install "mflux>=0.24"` |
| FLUX.2 klein 4B (weights, text to image) | Apache 2.0, commercial use allowed | not gated; about 22 GB in the Hugging Face cache |
| mlx-spatial (code, TRELLIS.2 on MLX) | MIT | install from its main branch for the 8-bit bundle |
| TRELLIS.2 weights (Microsoft) | MIT | |
| 8-bit bundle `appautomaton/trellis2-mlx-8bit` | several licences | about 11 GB, not gated; it includes RMBG-2.0 (**CC BY-NC 4.0, non-commercial**) and DINOv3 (Meta licence with conditions): the whole bundle is non-commercial unless commercial rights to RMBG-2.0 are obtained |

A public skill or repository must not redistribute the weights: each user downloads them. Image models whose
licence was excluded: Hunyuan3D (its licence does not apply in the EU, the UK or South Korea), FLUX.2 klein 9B and
Qwen-Image 2.1 (non-commercial). Generated images and models are new work, but write prompts without names of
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
uv pip install --python trellis/.venv/bin/python "mlx-spatial @ git+https://github.com/appautomaton/mlx-spatial.git@main"
trellis/.venv/bin/hf download appautomaton/trellis2-mlx-8bit --local-dir trellis/weights/trellis2-mlx-8bit
trellis/.venv/bin/mlx-spatial-trellis2 --root trellis/weights/trellis2-mlx-8bit validate     # ready=True
```

The released mlx-spatial 0.0.3 did not read the 8-bit bundle; its main branch did. Downloads can stop silently
when a session ends: rerun the same `hf download`, it resumes, and check there is no `*.incomplete` file left.

## Other machines, and no generation at all

The skill does not depend on generation: without it, step 2 uses rough clay variants and the scripted tools, which
remove the known failures but stayed "simple" for the project's owner. What changes by machine (only the Apple
silicon path was run in the project):

- **Linux or Windows with an NVIDIA GPU**: the official TRELLIS.2 (github.com/microsoft/TRELLIS.2, MIT) needs an
  NVIDIA GPU with at least 24 GB of memory and installs with its own `setup.sh` (CUDA). FLUX.2 klein 4B runs
  through Hugging Face diffusers or ComfyUI. GPU memory is separate from system memory there: running out raises
  an error instead of freezing the machine, but keep one generation at a time.
- **Apple silicon with 16 to 32 GB**: stay at the 512 pipeline, a 1024 texture and 4-bit image generation (`-q 4`),
  lower `mlx_guard.py`'s limit to about half the memory, and close other heavy applications.
- **No suitable GPU**: no local generation. Use concept art from the user, or the scripted path. A hosted service
  is a cost and sends the brief outside: only with the user's explicit agreement.
- **Hunyuan3D** was not used: its licence does not apply in the EU, the UK or South Korea. Check each model's
  licence for the user's country and use, model by model.

## Memory: the two guards, and the settings that held

This is not optional. On a 48 GB Mac, an image-to-3D run on a busy image (a subject in front of a detailed mandala)
filled the memory and forced a restart, twice, once in "economy" settings, under a watchdog that watched the
process's memory. MLX allocates unified (Metal) memory, which does not appear in the process's resident memory:
that watchdog saw nothing.

- Run every generation through `scripts/generation/mlx_guard.py`, which sets the limit inside the process, and
  `scripts/generation/system_guard.sh`, which watches the memory available to the whole system:

```bash
G=<skill>/scripts/generation
$G/system_guard.sh 6 run.log -- trellis/.venv/bin/python $G/mlx_guard.py 16 mlx-spatial-trellis2 \
    generate-textured trellis/weights/trellis2-mlx-8bit concept.png --output model.glb \
    --dino-root trellis/weights/trellis2-mlx-8bit/dinov3 --rmbg-root trellis/weights/trellis2-mlx-8bit/rmbg \
    --pipeline-type 512 --seed 42 --texture-size 1024 --max-num-tokens 32768
```

- One generation at a time. Ask the user before a heavy run, and say what is running.
- Measured with these settings on an M5 Pro, 48 GB: image to 3D at 512 in 2 min 44 to 2 min 54, MLX peak 5.8 GB;
  text to image at 1024 x 1024 in about 14 s, peak 8.1 to 8.6 GB. The `1024_cascade` pipeline with a 2048 texture
  took 6 min on a simple image and overflowed on a busy one: keep it for simple, isolated subjects.
- The input image must show the subject alone on a plain background. Background removal did not isolate a subject
  from a busy background, and the whole picture became "the object".

## Writing the concept prompts

- One sentence of design per direction, rich from the start: several sub-assemblies (a crown, side pieces,
  pendants, a mechanism), the materials, one accent, the focal point. "Too simple" was never fixed later by adding
  detail to a sober direction; it is decided here.
- The same framing suffix for every direction, so that the images are comparable and ready for image-to-3D:
  `single isolated object, centered, three-quarter front view, plain pure black background, dramatic studio
  lighting, highly detailed sculpture, sharp focus, product render`.
- Four directions, two seeds each, one contact sheet. Name the directions by what they are, not by number.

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

## Rebuilding the material

The generated texture is a good map of where each material is, and a poor material: the project's obsidian came
out as silver plastic, the bronze washed out. `blender_hero_lookdev.py --remap 1` rebuilds it from the albedo:
warm, saturated pixels become metal (gold or bronze), the rest a coated near-black obsidian, bright orange pixels
an emissive core. Then light it with the usual recipe.

```bash
blender -b model.blend --python scripts/blender_hero_lookdev.py -- --out hero.png --remap 1 \
    --view three_quarter --size 1920x1080 --samples 128 --frame 0.8
```

## What is still weak

- An emissive core in the concept (a glowing slit) did not survive: the generated texture was not bright or orange
  enough for the remap to detect it. Add the core as an object afterwards.
- Leaf edges came out slightly irregular, and metal inlays a uniform gold.
- Fur comes out as chunky sculpted plates rather than hair, and saturated details (moss) can come out neon in the
  generated texture.
- An image-to-3D run can fail at the very end, in the UV unwrap of the export ("chart_ids must be non-negative"):
  run it again with another `--seed`.
- Not yet tested: the generated mesh in the real-time engine, its cost, animation, Windows and Linux.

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
