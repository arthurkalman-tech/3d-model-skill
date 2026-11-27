# The brief sheet

A "precise request" is rarely precise about the things that decide the work. Fill this sheet with
the user before modelling. Ask only what you cannot infer; propose a default for the rest and let
the user correct it. Keep the sheet in the project and reread it at every gate.

## Contents

- Tiers
- Questions that change the work
- The delivery mode, and what it costs
- Downloads, licences and consent
- Changes that need a question first
- The sheet (template)
- A filled example

## Tiers

Pick the tier first: it decides which gates apply.

| Tier | What it is | Gates |
|------|------------|-------|
| Prop | Static object, seen from a distance or small on screen | Brief, blockout, material still, export check, engine still |
| Hero | Fills the frame, seen close, carries the picture | All gates, with baking and three critique rounds |
| Animated hero | A hero that moves or performs | All gates, plus the motion gate on every clip |

When unsure, ask how close the camera gets and whether the subject moves. Those two answers set
the tier.

## Questions that change the work

**The subject**
- What is it, in one sentence? What must a stranger recognise in one second?
- Which signs carry the recognition (for a dragon: muzzle and fangs, antlers, whiskers, mane,
  claws)? Those signs must be clean in silhouette and lit first.
- What must it not look like? (A mask that read as a monkey sticking out its tongue needed a
  redesign.)

**The view**
- Which view is the hero view: front, three-quarter, profile? How much of the frame does the
  subject fill? Does the camera move, and how close does it get at the closest?
- Is the subject the scene, or one element of it? In the project, a temple was built around a mask
  whose owner wanted the mask to be the whole picture, centred, filling the frame. Do not add an
  environment nobody asked for.

**The look**
- References for the level of quality (not for the design). What does the user like in each?
- Palette: body colour, one accent colour, background. A cheap hue-shift mock-up of an existing
  render settles a palette in minutes; a rebuilt material does it in hours.
- Surface language: smooth and continuous, faceted and carved, mechanical and panelled, organic?
  Matte, satin, lacquered, metallic, glass?

**Motion**
- Does it move? Which parts (jaw, eyes, wings, plates)? Does it react to something live?
- A static scan or statue used as a "character" was rejected at first sight: its owner expected it
  to move, turn its head and open its mouth. Ask before choosing a rigid asset.

**Delivery**
- Where does it run: a browser on which device, at which resolution and frame rate?
- Real time or pre-rendered (see below)? Must pause and seek reproduce the same picture?
- Which files: GLB only, or textures apart, or a Blender file too?

**Means**
- May anything be downloaded (models, base meshes, add-ons, HDRIs, motion capture)?
- May models be generated locally (text to image, image to 3D; about 40 GB to download; one component is
  non-commercial)? If yes, the design gate is made of concept images: see `generation.md`.
- Is the use personal or commercial? Licences differ.
- Which machine time is acceptable? Say so before any computation longer than about 30 minutes.

## The delivery mode, and what it costs

State the consequence of each mode before work starts. In the project a mask was animated for more
than a day as a pre-rendered clip before its owner learned that such a clip plays one fixed
performance, tied to one piece of music. The goal had always been "any music". The work was redone in real time.

| | Real time (three.js) | Pre-rendered (Blender, played as video) |
|---|---|---|
| Reacts to live input, any content | Yes | No: one clip, one timing |
| Ceiling of the picture | Lower: frame budget, screen resolution | Higher: path tracing, simulations, real volumes |
| Cost of a change | Seconds to see it | Minutes per frame, hours per shot |
| Hybrid | A pre-rendered layer under live elements is possible | It stays tied to its timing |

Decide by a side-by-side, not by belief: export one still of the model to the engine, match the
framing of the best offline still, compare at 100 % and measure milliseconds per frame. In the
project that test showed the real-time image, supersampled twice, within a hair of the offline one
in fine contrast (17.3 against 17.7 on our own sharpness measure), and the choice became obvious.

## Downloads, licences and consent

Default: download nothing. When a download would help, present it and wait.

- For each candidate model: link, preview, author, licence of the model **and** of its textures,
  triangle count, rig or not, and why this one.
- Check code, model weights, data and media separately. A permissive code licence says nothing
  about the meshes or captures that come with it.
- An add-on is a download too, and so is everything an MCP server can fetch on its own (asset
  libraries, AI model generators). Keep those integrations off unless the user turns them on.
- Verify what you install (source, version, checksum when published) and note it in the project's
  licence file with its licence and its use.
- "No download" is a legitimate answer that changes the method: everything is then built by
  script, which is slower for organic forms. Say what that choice costs, without announcing a
  ceiling you have not tested (see `references-and-critique.md`). What we did test: on a lower
  face, drawing from nothing stayed recognisably procedural in a blind critique, while an artist's
  CC0 base mesh ranked just below professional references.
- A parametric human generator distributed as a Blender extension under a public-domain dedication
  rescued a body that welded primitives could not produce. It was an exception to a "no download"
  rule, granted after the base, its source, licence and size were shown.

## Changes that need a question first

You may tune parameters freely. You may not, without asking, change:

- the hero view or the framing (front became profile once, because the front view was weak: the
  result was rejected and the detour cost about a day);
- the palette or the surface language the user validated;
- the subject's identity or its recognisable signs;
- what is on screen besides the subject;
- real time versus pre-rendered;
- anything the user explicitly chose among options.

When you act alone for a while, keep a dated log of the decisions you took and present it on the
user's return. Execute and correct what was chosen; do not open new artistic directions alone.

## The sheet (template)

```markdown
# Brief: <name>
Tier: prop | hero | animated hero
Subject (one sentence):
Recognisable signs (3 to 5):
Must not read as:

Hero view and framing:                  Closest shot:
Subject alone or in a scene:

References for quality (what is liked in each):
Palette: body / one accent / background:
Surface language:

Moves? Parts that move:                 Reacts to:
Delivery: real time | pre-rendered | hybrid    (consequence stated to the user: yes/no)
Target: device, resolution, frame rate  -> frame budget in ms:
Budgets to verify by measure: triangles / texture memory / ms for this asset:
Files to deliver:

Downloads allowed: none | listed items (licence checked):
Use: personal | commercial
Longest computation allowed without asking:

Richness bar (what "done" looks like, see references-and-critique.md):
Decisions by the user, dated:
Open questions:
```

## A filled example

```markdown
# Brief: obsidian mask
Tier: animated hero
Subject: a ceremonial mask of black volcanic glass that wakes up and performs to music.
Recognisable signs: stepped eye frames, fanged jaw, ear discs, fan headdress.
Must not read as: a helmet made of metal plates; an owl; a monkey.

Hero view and framing: front, centred, mask at 60-70 % of frame height. Closest shot: both eyes.
Subject alone or in a scene: alone; dark smoke behind, no architecture.

References for quality: stage visuals of sculpted creature heads (liked: one fused mass, fine
ornament everywhere in half-tones, light kept for a few lines; eyes lead).
Palette: near-black body / red accent / black background.
Surface language: smooth, fused, satin to lacquered; carved planes, sharp ridges; not mechanical.

Moves? jaw, eye irises, headdress blades, ornament panels that light up. Reacts to: music, live.
Delivery: real time (consequence stated: lower ceiling than offline, plays on any music).
Target: laptop, 1080p, 60 fps -> 16.7 ms. This asset: about a third of the frame, to be measured.
Budgets to verify by measure: start at 400 000 triangles, four 4K maps.
Files to deliver: GLB, baked maps, a JSON with camera and lights.

Downloads allowed: none.
Use: personal.
Longest computation allowed without asking: 30 min.

Richness bar: reads as one carved mass at 200 px; ornament fills each panel, rest between panels;
material in layers (polished ridges, matte hollows, soot, edge wear); the eyes lead; never still.
```
