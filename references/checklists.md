# Checklists, one per gate

Copy the list for the gate you are at into your working notes and tick it with evidence (a file, a
number), not with intentions. Prop tier: gates 0, 2, 4, 5, 6. Hero: all. Animated hero: all, with
gate 8 on every clip.

## Gate 0 - Brief

- [ ] Tier chosen with the user (prop, hero, animated hero).
- [ ] Subject in one sentence; three to five recognisable signs; what it must not read as.
- [ ] Hero view, framing and closest shot written down.
- [ ] Subject alone or in a scene: stated by the user, not assumed.
- [ ] Palette (body, one accent, background) and surface language.
- [ ] Moves or not; which parts; reacts to what.
- [ ] Real time or pre-rendered, with the consequence said out loud.
- [ ] Target device, resolution, frame rate; frame budget in milliseconds.
- [ ] Download policy; licences to check; personal or commercial use.
- [ ] Generation allowed or not (about 40 GB of models; one image-to-3D component is non-commercial). If allowed,
      the design gate is made of concept images (`references/generation.md`).
- [ ] Method chosen with its record said out loud. For an organic hero, an artist's base mesh is the
      default; drawing it from nothing by script has failed every time we tried.
- [ ] Three design decisions that make it original (a proportion, a structure, a signature feature).
- [ ] Richness bar written.

## Gate 1 - References

- [ ] References chosen for their level of quality, with what is liked in each.
- [ ] Motion studied at 6 frames per second or more; one loop or phrase frame by frame.
- [ ] 100 % crops of the best frames examined.
- [ ] Principles written in your own words; nothing to copy (design, pose, choreography).
- [ ] Intention stated in one or two sentences; two or three directions proposed if open.

## Gate 2 - Design and blockout (clay)

- [ ] Three or four rough variants, each a different design decision, same framing, front and three-quarters
      (concept images when generation is allowed: four directions, two seeds each).
- [ ] The user chose, mixed or rejected them; the choice is written in the brief.
- [ ] Grey captures from the hero view and two others, same camera for every later pass.
- [ ] The 200 px thumbnail reads as the subject, and as the right subject.
- [ ] For an organic subject, more than a silhouette: three levels of form visible next to the reference.
- [ ] Proportions measured against the references.
- [ ] No welded primitives standing in for forms; limbs are not tubes.
- [ ] Side-by-side with the reference built and read.
- [ ] No final-quality render made before this gate.

## Gate 3 - Forms

- [ ] Primary, secondary and tertiary levels all present, in that order.
- [ ] One fused mass where the subject is one thing; moving parts cut apart on purpose.
- [ ] Density varies; rest areas exist; repeated parts vary in size.
- [ ] Ornament designed per zone, merged into the form, sized in pixels at the hero framing.
- [ ] Each zone gated by a before/after at the same crop, visible without explanation.
- [ ] Organic subject: an artist's base, the three design decisions applied, a finishing pass with real
      brushes (`sculpt-brushes.md`) that won a blind duel against the pass before it.
- [ ] No mirror-perfect symmetry left, unless the design asks for it.
- [ ] `blender_inventory.py` run; every warning fixed or explained.
- [ ] Each stage rebuilt by script from the previous stage's file; no source overwritten.

## Gate 4 - Material and light

- [ ] One hero still at the brief's framing, plus 100 % crops.
- [ ] Dielectric or metal chosen on purpose; a glossy surface has something to reflect.
- [ ] Material in layers: roughness varies, hollows and ridges differ, thin parts, grain.
- [ ] Key light sculpts; rim separates; rim colour differs from the background.
- [ ] One accent colour; one element leads; checked on a grey version and a thumbnail.
- [ ] Glow tight and only on chosen elements.
- [ ] Review images in 4:4:4 (PNG or ProRes 4444).
- [ ] Tone mapping decided by side-by-side.
- [ ] Holds next to the reference at the same crop, or the gaps are listed.

## Gate 5 - Bake and export

- [ ] Measured whether baking is needed at all.
- [ ] Baked in export pose and space; other objects hidden; scale applied.
- [ ] Cage extrusion and max ray distance set for the model's size; ray-miss report clean.
- [ ] Maps opened and looked at: no holes, no ghosts, no seams.
- [ ] Normal map saved in 16 bits; data maps non-colour; ID maps with margin 0.
- [ ] Low-poly with maps compared to the high-poly, same camera.
- [ ] Objects and materials named; moving parts are separate nodes.
- [ ] GLB exported by script from the bake file; `glb_inspect.py` run; numbers match Blender.
- [ ] Camera and light description exported for the engine.

## Gate 6 - Engine

- [ ] Entry condition: gate 4 held its side-by-side. Never bring an asset below the bar into the
      engine to see it move.
- [ ] Engine still matches the Blender still at the same framing; gaps listed and closed one by one.
- [ ] Data textures: no colour space, `flipY` false; ID maps nearest.
- [ ] Hero materials rebuilt by name; constants shared with the export.
- [ ] Shaders precompiled in the state they render in; no stall on first appearance.
- [ ] Render targets sized and scissored in their own pixels.
- [ ] Seen live, in a visible browser, at the screen's real pixel ratio, console open and clean.
- [ ] Every layer can be shown alone or switched off.

## Gate 7 - Cost

- [ ] Budget in milliseconds from the brief's target.
- [ ] Cost per item measured by switching each off; the largest fixed first.
- [ ] Live intervals and back-to-back throughput both measured, after warm-up.
- [ ] Measured at the real pixel ratio and at the heaviest moments.
- [ ] Margin left for heat and for everything else that runs alongside.
- [ ] Machine, browser, resolution and pixel ratio noted with each figure.

## Gate 8 - Life

- [ ] The subject is never still; gestures are large, with ease in and out.
- [ ] Parts that move do move; secondary elements live.
- [ ] Camera changes angle, or the subject performs enough to hold a fixed one.
- [ ] No acting written as keyframes in code.
- [ ] `motion_check.py`: no jitter verdict; calm-frame share compared with the reference.
- [ ] `flash_check.py`: at most three flashes per second, whole picture and tiles; no black frame.
- [ ] Thirty consecutive frames looked at, at the strong moments.
- [ ] Whole duration checked, not an excerpt.
- [ ] Watched at speed in the real player, live.

## Gate 9 - Critique and presentation

- [ ] Three rounds done: side-by-side, list of gaps, fixes, new capture.
- [ ] A fresh reviewer asked "what is this, and what looks cheap?" when possible.
- [ ] Blind duel when two versions of the same asset compete: same framing, sides shuffled, a fresh
      reviewer not told what changed. Designs are ranked by the user, not by the reviewer.
- [ ] Richness bar checked axis by axis.
- [ ] Shown: the real deliverable, next to the reference, with what is still weak.
- [ ] Report separates decisions, observations, measurements, proposals, assumptions.
- [ ] Decisions taken alone are logged with their time and presented.

## Any time: stop signals

- Two tweaks with no visible effect: stop, isolate the layer, show what works.
- The same method fails the same gate twice: change the method, ask the user.
- You are about to change the view, the palette, the delivery mode or to download something: ask.
- You are about to write "matches the reference": build the side-by-side first.
- A render or capture is running: do not touch the files it reads, and do not start another.
