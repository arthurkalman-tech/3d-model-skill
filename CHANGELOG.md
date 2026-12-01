# Changelog

## 0.5.1 - 2026-12-01

- The concept's camera refined on the model's own texture, edge for edge, after the silhouette fit: a hooded old
  man fitted at IoU 0.964 was 8 degrees off in pitch, his concept's eyes on his eyelids and the eye domes on his
  brows. The camera moves only for a clear peak (`TEXTURE agreement` in the log); on the nine other subjects it did
  not move. `--no-refine` keeps the silhouette's camera.
- The concept warped onto the model along its rows and columns before it is projected (dynamic time warping of edge
  profiles, monotonic, within 8 % of the image), kept only where it measurably helps: a diving helmet's taller dome
  put its band 50 pixels and its portholes 25 lower than the concept's, and the projection painted them doubled and
  out of line. The eyes follow the warp. `--no-warp` turns it off.
- `"no_projection"` in the material plan: concept boxes left to the model's own texture, recoloured zone by zone to
  the concept's colours, for what the warp leaves doubled. A dense 2D alignment field was tried and dropped: on soft
  generated textures it was noise.

## 0.5.0 - 2026-12-01

- Four more first renders (a salamander, a hooded old man, a diving helmet, an obsidian owl), chosen for the paths
  the bench never took, and what they showed fixed in the code:
  - the projection's occlusion test counted a face's own wrinkles as occluders (78 % of the skin unprojected);
  - colours read on the concept (`"pick"`), regions read on the concept (`"concept_box"`, `"own"`), a glow at the
    concept's own colour (`"emission": "concept"`), the exposure on the focal material (`"match_on"`);
  - a soft light rig for diffuse subjects (`--rig soft`, chosen by `first_render.py`), `"specular"` for matte cloth,
    softer hollows on skin, copper, brass and steel coloured by the concept, new `brass` and `leather` looks;
  - the exposure matched on the median, not the mean (glowing markings set the light six stops down);
  - the first render's still at the concept's own view (`--view concept`), framed on the subject's width too;
  - the concept's camera searched over the whole turn (a full-body animal comes out side-on);
  - eyes: sharp textures made by the command (`"sharpen"`, `eye_sharpen.py`), an oversized iris group recentred,
    a missing eye mirrored across the head's own plane, the camera's guess used when detection finds nothing;
  - the cut drops a piece floating away from the subject; the announced 3D durations measured (2 to 11 minutes).
- The doc checked against the code: looks, flags and plan keys that were read but not documented, now documented.
- `references/generation.md` corrected: measured durations (2 to 4 minutes for a hard object, 16 to 23 for a furry
  creature, mostly in the export), the DINOv3 licence read in full, mlx-spatial pinned to commit `d2cc98e`,
  trellis-mac as a fallback, models excluded in the EU or non-commercial listed, the port's "preview" mesh tier.
- `scripts/generation/concept_alpha.py`: cuts a concept on black into RGBA, so that image-to-3D never runs its
  non-commercial background-removal model, and stops on a busy background or a cropped subject (the image that
  forced two restarts fails three checks). 0.97 to 0.997 overlap with the model's own cut-out on three concepts.
- `mlx_guard.py` now really caps MLX memory: `mx.set_memory_limit` alone let a 2 GB-limited run reach 7.4 GB.
  Both guards were made to stop a run on purpose.
- Concept edits in one sentence (`mflux-generate-flux2-edit`, same weights, offline).
- A material plan instead of one hard-coded remap: `material_zones.py` (zones found in the generated texture from
  rough colour hints, hue weighed over baked light, optional regions), `blender_zone_board.py` (the zones on the
  model, to check), `blender_paint_zone.py` (a zone the texture lost, such as a glowing core, painted from a view and
  projected in the shader), `looks.json` (28 looks with their numbers), `blender_hero_lookdev.py --plan`.
- `scripts/three/zone-material.js`: the same zones and looks as a TSL node material for three.js r187, with
  `blender_bake_surface.py` for the cavity and position maps.
- `concept_sheet.py`: the concept images of a brief, checked for image-to-3D, on one sheet.
- `first_render.py`: the chain in one command per stage (new, choose, material, export, status), with the exposure of
  the hero stills matched to the chosen concept; tested end to end on a ritual bell.
- Exposure: `blender_hero_lookdev.py --match concept-rgba.png` matches the hero still to the chosen concept (subject
  luminance inside the alpha, in linear terms); the rule fitted on three models was removed after a bell disproved it.
- `concept_sheet.py --quantize 4 --one-seed-per-run` for smaller machines (one seed per process peaks lower).
- Fur: `zone_fur.py` grows real strands on a plan's fur zones in Blender (colour from the generated albedo,
  combed, `avoid` and `short` regions), and `scripts/three/fur-shells.js` draws the same fur as shells in three.js:
  a stag-wolf head whose fur came out as carved slabs reads as a grey wolf in both.
- Looks: `edge_wear` (worn edges to bare metal, on the cavity), `thin_film` (iridescence), `pearl-metal`;
  `--reflect_env` (a light studio seen only in reflections, for chrome), `--softbox`; `"inner"` and `"accent"` in a
  plan (a light inside a lantern, the rim's colour), written to exposure.json for the engine.
- Fixed: the cavity map and painted masks were baked gamma-encoded and read as linear in the engine (worn edges
  covered a whole helmet); zone hints snap to colours inside their own region.
- `blender_concept_camera.py`: the concept's camera found by silhouette, and the concept projected onto the model
  (2048), used by default; `spots` zones, `snap_chroma`, fixed zones snapped then held, `reflect_env` in a plan,
  `nacre`; `concept_alpha.py` accepts an edited concept's near-black background.
- The bench of six first renders, end to end, Blender and engine, with live clips.
- Eyes: `blender_eyes.py` (placed by detection in the model's texture, by the zone board's tiles, or from the
  concept's camera), `zone_eyes.py` (the concept's eye under a wet cornea, a catchlight per eye),
  `scripts/three/eyes.js`; `"fill"` zones (glowing dots without hollow centres).
- Life: `scripts/three/flex.js` (regions that bend: petals, pendants, a jaw), `blender_split_parts.py`,
  `blender_head_turn.py` (a generated bust turns its head on automatic weights, no retopology needed).

## 0.4.0 - 2026-11-27

- Local generation (`references/generation.md`): concept images from text (FLUX.2 klein 4B through mflux) as the
  design gate, the chosen image turned into a textured 3D model (TRELLIS.2 through mlx-spatial), the material
  rebuilt from the generated albedo (`blender_hero_lookdev.py --remap 1`). The first asset the owner judged "at the
  level" came from this chain, after scripted versions were judged "too simple".
- `scripts/generation/`: `mlx_guard.py` (memory limit inside the process), `system_guard.sh` (watches the system's
  available memory), `blender_import_glb.py`. MLX memory does not show in a process's RSS: two runs under an RSS
  watchdog forced a 48 GB Mac to restart.
- Licences documented per component; the 8-bit image-to-3D bundle is non-commercial (RMBG-2.0).
- Also since 0.3.0: layered `plate` pieces and a uniform `finish` bevel in the hard-mass kit; scanned PBR sets and
  coat imperfections in the hero-still script; `density_veins.py` (surface density, which did not fix "too simple").

## 0.3.0 - 2026-11-27

- A design gate at step 2: three or four rough clay variants shown to the user before any detail. A mask
  designed by script alone stayed below the bar; the variant the owner chose, pushed with the same tools,
  was judged good.
- `scripts/blender_hero_lookdev.py`: the hero still with the light and material recipe (presets by object
  name, key, strips, narrow rim, reflection bands, embers, `--only` to see one light alone), and the traps
  met while writing it (a large key greys black glossy; ShaderNodeMix's homonymous sockets; pale bronze).
- `blender_hard_mass_kit.py` gains `groove` and `inlay` (engraved lines that thin out, metal filaments).
- Finishing with Blender's real sculpt brushes driven by script: `references/sculpt-brushes.md`,
  `scripts/surface_lines.py` (lines read from the surface), `scripts/example_lower_face_plan.py` (a worked
  plan) and `scripts/blender_sculpt_strokes.py` (launched window or live MCP session). It beat an artist's
  base in a blind duel and in the owner's blind pick, where numpy strokes and forms drawn from nothing lost.
- Two silent traps of scripted sculpting documented and handled: the brush library loading
  asynchronously (strokes drawn with Draw), and strokes on a coarse multiresolution level.
- A blind duel protocol for versions of the same asset, with its limit measured: checked against an
  owner's past verdicts, a blind reviewer gets the extremes right but does not rank designs the way
  the owner does, even given the owner's bar.
- An originality step in the brief (three design decisions); no hand-over without a side-by-side
  and a blind duel of the last major change.
- Test cases for `claude plugin eval` in `evals/`: a creature head, a ritual mask, a stylised bust.
- `scripts/blender_hard_mass_kit.py`: the method of the project's best mask as tools (designed loft by profiles,
  carved ridges, chiselled facets, voxel fuse, guarded exact booleans). Tools only: a second mask built with them
  alone stayed far below the first.
- Measured limits, from fresh test runs: against a same-density control, scripted finishing gives a small gain
  (a narrow win on a lower face from the front, 60 % on the eyes), not a professional level. Duels now require that
  control. `stroke()` refuses radii under three edge lengths. Read references one file at a time. Judge the first
  clay from three views. Rule 7 stops tuning, not a method whose cause has not been found.

## 0.2.0 - 2026-11-27

Lessons from a failed organic hero and from a blind test on a witness zone (a lower face).

- Organic subjects: start from an artist's base mesh. Drawing from nothing by script, by fused
  volumes or by profiles, ranked last in a blind critique; scripted strokes on a good base made it
  slightly worse.
- Profiles must end tangent; detected landmarks must be fitted before brushing; contact passes
  showed nothing on a closed mouth.
- Gate 6 now has an entry condition (gate 4 held its side-by-side). Gate 0 asks for the method's
  record. Gate 2 asks for three levels of form on organic subjects. Gate 9 adds a blind round.
- A fast headless Workbench matcap loop (about 0.5 s per view).

## 0.1.0 - 2026-11-27

First version.

- `SKILL.md`: workflow in ten gated steps from brief to critique, three tiers (prop, hero, animated
  hero), eight rules, recurring failure modes and what worked.
- Eleven reference files: brief sheet, references and critique, Blender modelling, material and
  light, baking and export, three.js integration, performance, animation, music-reactive visuals,
  lessons, checklists.
- Seven scripts: Blender inventory, clay views and high-to-low bake; GLB inspection; motion and
  flash checks on clips; review sheets in 4:4:4.
- Verified on Blender 4.5 LTS and against the three.js r187 sources. The three.js code in the
  references has not been executed as written.
