# Failure modes we hit, and what worked

Three weeks on a real-time music-visual project in the browser: a mercury character, a dragon, an
obsidian mask, a body for that mask, a stylised heart, several environments, and a blind test on a
witness zone (a lower face) run afterwards to compare methods. Blender 4.5 for modelling and baking,
three.js r187 (WebGPU, TSL) for rendering.

Each entry says how well it is established:

- **[user]** the person who commissioned the work gave that verdict, or validated the fix on screen;
- **[self]** our own side-by-side or measurement only. Treat these as hypotheses that held so far.

Verdicts are reported in substance, not word for word. Nothing here promises a level of quality:
the best outcome was judged good, with more to push.

## Contents

- Framing the request
- References
- Forms
- Material and light
- Baking and export
- Real time
- Animation and camera
- Process
- What worked

## Framing the request

| What happened | Fix |
|---------------|-----|
| **[user]** The request was a head seen from the front. After the first gate we switched to profile because the front view was weak. The result was judged poor, and the owner reminded us that the front had been asked for. | The hero view is the user's. Every gate image uses it. Ask before changing it. |
| **[user]** A mask was animated as a pre-rendered clip for more than a day before its owner understood that such a clip plays one fixed performance on one piece of music. The goal was any music. | State the consequence of real time versus pre-rendered in the brief. |
| **[user]** A temple was built around a mask. The owner wanted the mask to stay the centre of attention, as the scene itself. | The subject fills the frame. Add no context that was not asked. |
| **[user]** A detailed scanned statue was placed as a character and rejected on sight: the expectation was a creature that moves, turns its head, opens its mouth. | Ask whether the subject moves before choosing a rigid asset. |
| **[user]** Four subjects in parallel, none convincing. The owner asked for one scene at a time. | One active subject, with the whole machine. |
| **[user]** A base mesh, add-ons and motion capture were each downloaded only after their source, licence and size had been shown and accepted. Model downloads were refused more than once. | Default to no download. Present candidates and wait. |

## References

| What happened | Fix |
|---------------|-----|
| **[user]** A scene iterated against its own earlier versions was shown and judged very cheap. | Side-by-side with references before showing anything. |
| **[user]** The redo copied a reference almost exactly, and was rejected: references are inspiration, not something to follow to the letter. | Extract principles, then invent. |
| **[self]** A body animation was approved as "the poses of the reference's loop", which copied its choreography. | Never validate against a reference's poses. |
| **[user]** A study with one frame every two seconds was judged too coarse. | Six frames per second or more, a full loop frame by frame, 100 % crops. |
| **[self]** Motion figures taken with different crops and scales do not compare. | Same script, same crop, same window for the reference and for our clip. |

## Forms

| What happened | Fix |
|---------------|-----|
| **[user]** A dragon built from spheres, cones and tubes passed our review under a dark glossy material, and was judged far below the expected quality. In grey, from the front, it looked like a spider. | Clay gate before any final render. One mesh with real planes. |
| **[user]** Thousands of scales, strands and sparks were added at the same density over a head with no secondary forms. The verdict went from "lacks detail" to "messy". | Primary, secondary, tertiary. Varied density, rest areas, size gradients. |
| **[user]** A pass changed scale sizes and hair clumping in code. The owner saw almost no difference, apart from the light. | Show a pass only when the before/after at the same crop is visible without explanation. |
| **[user]** A head covered in bolted panels and filigree was judged too mechanical next to the smooth surfaces of the references. The fused, continuous, lacquered version was approved on sight. | Large continuous surfaces, rare integrated detail. |
| **[user]** A mask of placed parts (octagonal frames, discs, tubes) read as "a set of metal plates". Fused into one mass, it was judged better, and still below the level. | Fuse, soften, then carve with exact booleans. Then ornaments per panel. |
| **[self]** The first fused mass was all rolls and tubes and read as an owl. | Add faceted volumes before fusing, smooth barely, carve planes and sharp ridges. |
| **[self]** One sparse motif per ornament panel read as a label; a uniform repeated tile was not what the references did. | Ornament designed per panel, filled to 80-90 % at three scales; smooth skin between panels. |
| **[self]** Engraving 2 mm wide was under a pixel at the hero framing. | Size detail in pixels at the delivery resolution. |
| **[user]** A stocky body of welded masses, four gates chained without side-by-side, was judged awful. On an anatomical base mesh it became "simple, but a start". | Welded primitives do not make anatomy. Use a base mesh, or say what scripting it will cost. |
| **[user]** We announced, before trying, that a script would not reach the reference's organic detail. The owner asked why not. A hand then reached an unexpected level in one hour of short rounds. | Prove or disprove a ceiling on a witness zone, next to the reference. |
| **[self]** A jaw fused into the head had to be cut out again for animation. | Decide moving parts before fusing and baking. |
| **[self]** Brushes that snapped a guide curve vertex by vertex left zigzag cracks. | Smooth guide curves on the surface before carving. |
| **[user]** A stylised heart drawn by script (metaballs, swept vessels, grooves carved with booleans) passed the clay gate: in grey at 200 px it read as a heart. Seen live, it was judged very bad: one level of form, regular pipes. It was the third organic subject drawn by script to fail, after the dragon and the body. | Reading as the subject is not richness. For an organic hero, the clay gate also checks three levels of form next to the reference. |
| **[self]** Blind test on a lower face, 13 short rounds in all. Drawn from nothing, first as fused SDF volumes (balls and sausages), then as a relief drawn from profiles like a designer's sections, the result ranked last of six panels: "automatic, about 85 % sure". An artist's base mesh (CC0), alone and untouched, ranked just below the two professional references. | For an organic subject, start from an artist's base, with consent and a licence check. Drawing from nothing stays recognisably procedural. |
| **[self]** Scripted strokes on that base (ridges and pinches of 0.2 to 0.5 mm along the detected lip borders) were spotted at once by the blind critic as drawn lines: a segmented contour, a hard highlight along the mouth line, a flat upper lip with a traced edge. A duel at equal scale preferred the bare base. | On a good base, keep only strokes that win a blind before/after. A sculptor's edge is a change of plane over several millimetres, not a narrow ridge. |
| **[self]** In the relief drawn from profiles, every profile that ended with a slope (a power below 1, a window cut short) made a panel edge, and the upper lip read as a box. | End every profile tangent to the surface (smoothstep falloffs). Fade a relief to zero before the edge of its box. |
| **[self]** Landmarks read automatically from a depth map of the base (mouth line, lip borders, corners) zigzagged, and the strokes laid along them did too. | Fit detected curves with a smooth function before brushing along them. |
| **[self]** A contact pass (lips pressed together, lost volume pushed forward) made no visible difference on a closed mouth. Its first try added a ridge, because a hard band mask cut the falloff. | Test contact where it shows (flesh against a hard part, folds). Never cut a falloff with a hard mask. |
| **[user]** Blender's real sculpt brushes, driven by script along the same detected lines, finished the artist base and won a blind duel against it (the owner picked it too, in both views; the sides were shuffled, but that answer was offered first: not a strict blind test) from the front and from three-quarters, after three plans. The first plan cut a trench with Crease Sharp around the vermilion edge; the second notched the mouth line and engraved a line under the lip. | Real brushes for finishing. Pinch an edge and flatten beside it; crease only where no line exists; hollows wide and soft. See `sculpt-brushes.md`. |
| **[self]** A scripted run inflated a whole face: the brush library was still loading, `asset_activate` silently kept Draw active, and every stroke was drawn with Draw. | Check the active brush after activating; wait and retry. |
| **[self]** Strokes smeared a nostril area: the multiresolution modifier was subdivided while in Sculpt mode and the strokes landed on a coarse level. | Subdivide in Object mode; set `sculpt_levels` to `total_levels`. |

## Material and light

| What happened | Fix |
|---------------|-----|
| **[user]** Environments of boxes, planes and tubes, and soft textures filling the frame, were rejected as cheap; scenes of light on black, dark glass and assumed 2D graphics were kept. | Light and material first. No primitive scenery in real time. |
| **[user]** A mask was judged too metallic and not sharp enough. The lacquer was a true metal; a glow covered the whole subject. | Dielectric with a clear coat; glow on eye cores only; reflections traced at full resolution. |
| **[user]** The next version was judged good, but less sharp than the reference renders. Our review files were 4:2:0, which smears saturated red on black; our plates were bare where the references were engraved. | Review in 4:4:4; supersample; fine engraved detail; near-white core on thin lines. |
| **[self]** The near-white core turned thin red rings to salmon. | Test the hot core per element; keep plain saturated lines where it fails. |
| **[user]** The surface was still judged cheap and metallic, lacking the fine grain of the references. | Micro-relief grain in the normal, roughness raised with it, accent colour pulled back into the grooves. |
| **[self]** Everything red (smoke, mask, lines): the dark body was lost. | Near-black background, dark body, accent in lines only. |
| **[self]** A violet rim light over a violet haze melted the silhouette. | Rim colour different from what is behind; neutral background. |
| **[self]** Lit ground under dark ornament ribbons read as lace, then as red patches. | Light the raised ridges on a dark ground; fade toward the panel border. |
| **[user]** A subject and its smoke background were judged poorly integrated. | Shared light both ways, background darker than subject, same post-processing and grain. |
| **[self]** A material pass on the body read as a frosted latex glove; an ornament pass as a carnival costume. | Fine grain, dark reflections, soot; dark palette with one accent. |
| **[user]** Flat cel-shaded energy effects were judged cheap, like a comic book. **[self]** Three real-time rounds of a volumetric aura then stayed under the bar (it read as cotton wool). | Volume, particles, light and glow for energy. Push one effect fully before the rest; after three rounds under the bar, put the method to the user. |

## Baking and export

| What happened | Fix |
|---------------|-----|
| **[self]** Decimating the shell to 22 % faceted it; thin highlights broke into dashes. | Decimate less on glossy surfaces (60 % held). |
| **[self]** Jagged low-poly edges and white outlines brought the "plates" back in the engine. | Specular anti-aliasing from normal variance; no light outline around panels. |
| **[self]** Baked files were copied by hand into the served folder. | Write to the served folder by script; check date and size in the engine. |
| **[user]** A character whose shape lives in a vertex shader was rebuilt in Blender for a transition shot. The owner asked why the real one was not used. | Render the real-time character in the engine and composite, instead of re-creating it elsewhere. |

## Real time

| What happened | Fix |
|---------------|-----|
| **[self]** A 420 000-triangle mask was blamed for 27 to 46 ms frames. Without the full-screen ray-marched smoke behind it, the scene took 9 ms. | Measure per item. Cap soft effects in absolute pixels (640 px wide), fewer steps, smoothed read: 16-20 ms. |
| **[user]** White squares and lines appeared live. A render-target viewport was divided by the renderer's pixel ratio; three r187 renders targets at a ratio of 1. Exports (ratio 1) were clean. | Target viewports and scissors are in target pixels. Test at the real pixel ratio. |
| **[user]** The first live viewing of a version judged only on exported frames found it buggy, pixelated and unresponsive. Later, a full piece whose exports all passed still showed bugs or trembling live. | Judge live, in a visible browser, at the screen's pixel ratio. Measure live too. |
| **[self]** A check on 14 seconds passed; an effect overflowed three minutes in. | Check the whole duration. |
| **[self]** A material writing to named MRT outputs was rendered into an unnamed target: WGSL error "structures must have at least one member", and an error at every load from `compileAsync`. | Name the target's texture; precompile in the pass's own target and MRT. |
| **[self]** Hiding a group that contained lights recompiled every material. | Keep lights in the scene at intensity 0. |
| **[self]** Dynamic resolution oscillated every 45 seconds in heavy scenes. | Per-scene memory of the working scale, sustained slowness before lowering, a soft floor. |
| **[user]** Three rounds of tuning a background that stayed black changed nothing on screen. The owner remarked that we were looping on a detail. | Display the layer alone first. After two tweaks without visible effect, stop and show what works. |

## Animation and camera

| What happened | Fix |
|---------------|-----|
| **[user]** A head with pulsing lights and sparks, front view, fixed camera, was judged lifeless. With rotation, large poses and cuts, it was judged better. | Rotation or orbit, big gestures, zone lighting, secondary motion. |
| **[user]** A dance written as key poses in code was refused outright. Its calm-frame share matched the reference's. | No acting by code-written keys. Motion capture, or no body. A good number does not prove good acting. |
| **[user]** A version made "very animated" was seen as flickering and shaking, as if bugged. 47 to 81 % of its frames reversed the previous one. | Envelopes, superposed springs, nothing above 5 Hz; measure the back-and-forth ratio; look at 30 consecutive frames. |
| **[user]** A good object under one fixed frontal shot for 80 seconds was judged good, to be pushed further. | **[self]** One shot per phrase: tighter front, eyes, low three-quarter, wide. |
| **[user]** Two elaborate transition storyboards were rejected. The owner's own idea: dark, the two eyes, then the subject appears on the hit. | One strong, legible gesture. |
| **[user]** Full-frame white flashes and hard cuts between very different pictures were found too brutal. | Exposure bursts instead of white frames; fade the arriving scene in over 0.4 s. |
| **[self]** Kick-drum rolls produced four flashes per second in one tile. | Follow at most three kicks per second; check per tile. |
| **[self]** Motion blur plus a rotating camera gave mush. | Short shutter or none. |

## Process

| What happened | Fix |
|---------------|-----|
| **[user]** The owner asked why we kept settling for simple versions when our own critique listed the improvements. | Write a richness bar, run three critique rounds before showing. |
| **[user]** A version we had called below the bar was shown anyway, and judged very simplistic. | Below the bar is not a result. Show early only to ask a direction question. |
| **[self]** Four gates were chained "without serious doubt" and without side-by-side; all four rested on a failed first one. | Every gate goes through the side-by-side. |
| **[user]** The pace was judged too slow, more than once. | Stills, then 3-4 s clips at 540p; two tries per detail; one gate, one proof. |
| **[self]** A helper agent asked to add ornaments also changed the mask. | Scope each delegated pass to named objects and files; refuse the rest. |
| **[self]** A shared file was edited while a render that depended on it was running (no damage that time). | Never modify what a running render or capture depends on. |
| **[user]** A heart was brought into the engine "to see it move" although the side-by-side already placed it below the bar. Seen live, it was judged very bad. | Motion does not save weak forms. Enter the engine step only after the material step held its side-by-side. |
| **[user]** Scripted versions of that mask, restructured in layers with clean surfaces and uniform bevels, then given scanned textures, were still judged "too simple". Four concept directions generated locally from text (two seeds each), one chosen by the owner, turned into 3D by an image-to-3D model and given a rebuilt material, were judged "at the level". | When generation is allowed, design with concept images and build the base by image-to-3D (`generation.md`). |
| **[self]** Image-to-3D reproduced a sober input as a sober model and a rich input as a rich one. | The level is decided at the concept image. |
| **[self]** Two image-to-3D runs on a busy image filled a 48 GB Mac and forced a restart, under a watchdog on process memory, which does not see MLX's unified memory. | Limit memory inside the process (`mlx_guard.py`) and watch the system (`system_guard.sh`); subject alone on a plain background. |
| **[user]** Four rough clay variants of a ritual mask (a leaf split into two blades, a stepped shield, a raptor, a split face), built in about half an hour, were shown before any detail. The owner picked the leaf; pushed through forms, material and light with the kit and the hero-still script, it was judged good ("push the detail"). | A design gate with the user, early and rough, is the step that decides the level. |
| **[self]** Knapped obsidian edges (conchoidal scars) tried twice as carved spheres: small, they read as noise along the edge; large, as round craters. Fine cheek engravings read as cracks. Both were removed; the engraved veins with bronze filaments on the forehead stayed. | A conchoidal scar is flat, elongated and leaves a ridge between neighbours: a scoop does not make one. Keep rest areas free of engraving. |
| **[self]** A second ritual mask, built with the generalised method of the project's best mask (designed loft, carved ridges, chiselled planes, exact booleans) in five rounds and about 80 minutes, stayed an egg or leaf with pieces on it: blades that read as plates, terraced eye sockets that read as goggles, chiselled planes that made ledges. The original took days, with the owner choosing a silhouette and judging each gate. | Script tools do not design. Put the design to the user early, on rough clay variants, and push the chosen one in rounds. |
| **[user]** The owner chose "drawn by script" over a sculpted base without being told that organic subjects by script had already failed twice. | When you offer a method, give its record on this kind of subject. |
| **[self]** Three test runs with this skill (a creature head, a mask, a bust), each given 45 minutes, stopped after 5 to 10 minutes, without a side-by-side or a blind check; the bust stayed close to its base and read as a generic doll. In the next version the runs took longer and wrote three design decisions, and the bust was still called a generic doll. | Neither more time nor written decisions fixed it. The design gate with the user is what worked, on a mask; it is untested on a bust. |
| **[user]** A blind reviewer, checked against the owner's past verdicts over three shuffles, kept the extremes right every time but ranked a glossy, detailed dragon above a mask the owner confirmed he preferred. Given the owner's written bar, it did no better and became unstable. | Use blind reviewers for duels between versions of one asset; leave the ranking of designs to the user. |

## What worked

- **[user]** Light and material before geometry: the scenes that were kept were made of light,
  dark glass and graphic 2D.
- **[user]** A continuous, fused, lacquered surface with rare detail, approved on sight.
- **[user]** A cheap palette mock-up by hue shift, validated in one look before any material work.
- **[user]** Three rough silhouettes to choose from; two background stills to choose from.
- **[user]** The real-time decision taken on a side-by-side of one offline still and one engine
  still at the same framing, with milliseconds measured.
- **[user]** The final mask: fused mass, carved planes, per-panel ornament, layered dielectric with
  fine grain, living by its jaw, eyes, light and smoke. Judged good, with more to push.
- **[self]** High-to-low baking: object-space normals in 16 bits, short-distance AO, masks baked
  through emission, curvature and thickness maps driving the layered material.
- **[self]** Rebuilding materials in the engine by exported name, with shared constants in a JSON.
- **[self]** Measuring cost per item before touching the model.
- **[self]** Short rounds on a witness zone next to the reference (17 rounds, one hour, one hand).
  A second witness zone (a lower face) did not repeat it from nothing: short rounds made it
  readable, not professional.
- **[self]** A fast Workbench matcap loop, headless: 0.5 s per view, about 10 s per round including
  the mesh, grey clay plus a dark glossy matcap that shows curvature in the reflection.
- **[self]** A blind critique: shuffled grey panels including the references, given to a separate
  reviewer without the hypothesis, asked to rank them and to name what reads cheap. It overturned
  our own reading once (our styling had made a base worse).
- **[user]** Real sculpt brushes driven by script, along lines read from the surface: the first
  scripted finishing to beat an artist's base, blind for the reviewer, and picked by the owner
  (whose choice was not strictly blind).
- **[self]** A ladder of stills changing one variable per rung to find what blurred the image.
- **[user]** Exposure bursts instead of full-frame white flashes, asked for as a softening.
- **[self]** One shot per musical phrase on the mask (verdict pending when this was written).
