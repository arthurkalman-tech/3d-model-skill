# Changelog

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
