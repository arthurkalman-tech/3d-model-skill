# Material and light

## Contents

- Why this comes before fine geometry
- The lookdev ladder
- Dark glossy materials: dielectric, not metal
- A material in layers
- Light that sculpts, and something to reflect
- Palette and hierarchy
- What glows
- Sharpness, and the file format that steals it
- Tone mapping
- Integrating the subject with its background
- Diagnosing a look that feels wrong

## Why this comes before fine geometry

Looking back over two weeks of verdicts, the pattern was plain. What was liked was made of light
(points and beams on black), of a strong material (dark glass, liquid metal), or of confident 2D
graphics. What was rejected as cheap was simple procedural geometry (boxes, planes, tubes) or a soft
texture filling the frame. Scenes where everything glows and nothing is lit looked like wireframe.

Once the forms pass the clay gate, settle the material and the light on one still before spending
on fine geometry. A plain model with good values and one accent colour beats a dense model lit
flat, and the look decides which fine detail is worth modelling at all.

## The lookdev ladder

Work on **one still at the hero framing**, and change **one thing per rung**. Keep every rung as an
image with the same camera and size, so that any two can be compared.

A ladder that turned around a mask judged too metallic and not sharp, one rung at a time:

1. Remove the busy pattern from the surface (large continuous areas).
2. Replace the metal by a dielectric with a clear coat.
3. Replace the sky reflections by a few long, sharp reflection bands.
4. Remove the full-frame glow and the lens distortion.
5. Trace reflections at full resolution instead of half.
6. Then, together: small bevels with hardened normals that catch a thin line of light, the accent
   colour kept to a few engraved lines, a tight glow on the eye cores only, a long soft light from
   above and a deep coloured rim for the modelling of the large planes.

The measured causes of the softness were, in order: the glow over the whole subject (a veil), the
surface pattern, half-resolution reflections, and bevels rendered as dotted lines at low sample
counts. Not the bit rate, and not the model.

## Dark glossy materials: dielectric, not metal

The "too metallic" verdict came from a lacquer built as a true metal (metallic 1.0 under a clear
coat). Volcanic glass, lacquer, wet stone and polished plastic are **dielectrics**:

- metalness 0, index of refraction around 1.5, a base colour that is nearly black;
- reflections come only from Fresnel and from the coat: weak facing the camera, strong at grazing
  angles, tinted by the scene's lights;
- a clear coat with very low roughness on top of a slightly rougher base gives depth.

Starting values that carried from Blender's Principled BSDF to three.js `MeshPhysicalNodeMaterial`
for obsidian: base colour about (0.006, 0.006, 0.007), roughness 0.08 to 0.2, coat (clearcoat) 0.7
to 1.0 with coat roughness 0.01 to 0.05, IOR 1.5. Tune them by ladder, on your light.

Reserve true metal for chrome and gold, and then give it a world to reflect.

## A material in layers

At 100 %, the references were never uniform. Ours were a uniform black, then something like a
frosted latex glove. The layered version, with a fine grain added afterwards, is the one that
finally earned "good, keep pushing". The recipe:

- **Bake two maps from the high-poly**: curvature (convex ridges against concave hollows) and
  thickness (thin parts against thick). See `baking-and-export.md`.
- **Roughness varies**: ridges polished, hollows matte.
- **Hollows are dirtier**: a dark, slightly coloured soot in the cavities.
- **Ridges are worn**: a cooler, lighter tint on sharp edges. Keep it subtle; white edge lines
  outline every piece and bring back the "set of plates".
- **Thin parts let light through**: a little transmission or a subsurface tint driven by the
  thickness map, on edges and blades.
- **Wet parts**: eyes and the inside of a mouth get their own glossy layer.
- **Fine grain**: a micro-relief that perturbs the normal, with the roughness raised where the
  grain is strong. This is what removed the "cheap metallic" read. It cost under a millisecond per
  frame in the engine.
- Irregularity everywhere: lines of light that vary in width like embers, not uniform neon.

Failures on the way: a strong accent colour covering 60 % of the surface (pull it back into the
grooves); a "lizard" grain that was too coarse; saturated ornaments that read as a carnival costume
(dark palette, one accent).

## Light that sculpts, and something to reflect

- A **key** from one side or above that models the large planes. A long soft source works well on
  glossy dark forms.
- A **rim** that separates the subject from the background. Give it a colour that differs from
  whatever is behind the subject: a violet rim on a violet haze melted antlers, hair and mane into
  the background; removing the haze made the silhouette crisp at once.
- **Light the dark holes that matter**: a mouth and a muzzle rendered as black holes for lack of
  any light from the front.
- **A glossy surface shows its surroundings.** On a smooth form, nothing else produces the look of
  chrome or lacquer. Give it a world cut into strong shapes: long bands, tubes, points of light,
  visible only in reflection if you wish. Reflection bands should be narrow and long.
- Soft shadows, occlusion in the hollows, light in the air (a thin haze, beams) are what make an
  object sit in a space. Each has a cost in real time: measure it.

## Palette and hierarchy

From the references that were admired, and confirmed by our own gates:

- One accent hue per shot, plus black and white or chrome. Two at most.
- The body stays dark and neutral. Light arrives through thin lines and the eyes, not through
  large glowing surfaces.
- The background is black, grey or desaturated. No coloured halo behind the subject.
- **Something leads.** Usually the eyes: brightest element, hot core. If a throat, a whisker or a
  panel is brighter than the eyes, the eye goes there.
- When the accent floods the image (red smoke, red mask, red lines), the subject's dark body is
  lost and contrast drops. A black mask with red lines on near-black smoke recovered it.

Check the hierarchy on a grey version and on a thumbnail: which element is brightest, and is it the
one you meant?

## What glows

- Keep emission for a few lines and the focal point. Make it irregular.
- Put the glow **tight**: high threshold, short radius, on a dedicated channel that only the
  chosen elements write to. In our studies, four looks out of seven were first veiled by a glow
  that was too wide. It is the first post-processing setting to fix.
- On raised ornament, light the ridges, not the ground (see `blender-modeling.md`).
- A thin emissive line reads sharper with a near-white core and a coloured fringe: luminance then
  carries the drawing. Test it per element, though: on thin rings it turned saturated red into
  pale salmon, and the plain saturated line was kept there.

## Sharpness, and the file format that steals it

The next version was judged good, but not as sharp as the reference renders. Part of the cause was
not in the render:

- **Chroma subsampling.** Ordinary H.264 (`yuv420p`) and ordinary JPEG store colour at half
  resolution. A saturated colour on black carries little luminance, so thin red lines smear. Review
  and deliver in 4:4:4: PNG stills, JPEG without subsampling, ProRes 4444 clips
  (`scripts/review_sheets.py` writes these). For video played in a browser, test which 4:4:4
  codecs your target decodes.
- **Supersampling.** Rendering at twice the size and reducing with a Lanczos filter gave a clear
  gain on thin lines, offline and in real time.
- **Fine detail.** The references were covered in fine engraved ornament; our large plates were
  bare. Perceived sharpness comes from fine, crisp detail, sized in pixels.
- **No motion blur on a rotating camera** unless you want mush: a short shutter (0.15 to 0.2) or
  none.
- **Texture filtering.** Mipmaps average sub-pixel grooves away; high anisotropy helps at grazing
  angles.

## Tone mapping

Decide it with a side-by-side on your scene, early, because it changes every colour decision
after it. On saturated emissive colours we saw ACES push neons toward white and yellow, and AgX
(without a contrast look) turn a saturated red toward salmon. Match the view transform between
Blender and the engine before comparing stills, or note that they differ.

## Integrating the subject with its background

The verdict "poorly integrated" was about a red-lit mask pasted on a violet nebula. What fixed it:

- **Shared light.** The background lights the subject (its colours appear on the subject's rims),
  and the subject's own lights colour the nearby background.
- **The background stays darker than the subject**, and darkest right behind it.
- **Same post-processing** for both: same tone mapping, same film grain over the whole frame.
- **Soft contact**: no hard depth cut where the background meets the silhouette.
- The background follows the subject's movement slightly.
- Elements that crossed in front of the face (smoke from the mouth) were removed: the face must
  stay readable.

## Traps met while scripting the hero still

From a second obsidian mask, lit with `scripts/blender_hero_lookdev.py`:

- **A large frontal key turns black glossy grey.** Shown alone, a soft box 0.45 times the subject's height
  painted the whole face grey-brown (measured 39/255 on the face against 10 for the background), and
  obsidian read as grey plastic. The strips, the reflection bands and the rim, each alone, kept it black
  with crisp lines. Keep the key long, thin, high and low in energy on near-black subjects.
- **A square rim paints a flank.** A rim 1.2 times the height across turned a convex flank into one matte
  beige area at three-quarters. A narrow rim draws a line instead.
- **A uniform bright outline reads as plastic.** Two equal strips on both sides drew a white line all
  around the silhouette. Make them unequal, or move one higher.
- **A flat emissive almond reads as a sticker.** An ember at the bottom of an eye slit needs a small light
  in front of it, so that the walls of the opening carry a gradient from the hot core to a dark rim.
- **ShaderNodeMix has three sockets named 'A'** (float, vector, colour), and as many 'B' and 'Result'.
  `inputs['A']` is the float one: a colour set through it is ignored without error, and the mix outputs
  its default grey. Pick sockets by name and type.
- **Pale bronze reads as a yellow stick.** A darker base (about 0.36, 0.22, 0.10) with a green-grey patina
  in the hollows reads as bronze.

## Diagnosing a look that feels wrong

- **Is it noise?** Render two 100 % crops clean (high samples, denoised). If the "draft" look
  stays, it is not noise.
- **Is it the preview or the model?** The clay capture answers.
- **Which contributor is it?** Work on a copy and switch off suspects one at a time, rendering a
  row of small tests. A throat that glowed too much was lit neither by its own emission nor by the
  lamps we suspected.
- **Is it the format?** Compare the PNG with the video frame.
- **Show the layer alone.** Before tuning any layer (a halo, a mask, a fog), display it by itself.
