# References, side-by-sides and critique

## Contents

- What references are for
- Studying them densely
- The side-by-side
- The richness bar
- Critique rounds
- What to show, and how
- Ceilings: prove them, do not announce them

## What references are for

References set the **level of quality** you must reach and teach **principles**. They do not set
the design. Two failures from the project:

- A scene rebuilt by nearly copying a reference (the same broken rings around the same dark body)
  was rejected: references are inspiration, not something to follow to the letter.
- A body animation approved as "the poses of the reference's cycle" reproduced that reference's
  choreography. It had to be redone as an original phrase.

So: from each reference, write principles in your own words, then invent. State your intention in
one or two sentences of your own before building. When the direction is open, propose two or three
original directions and let the user choose. Keep downloaded reference videos private: study only,
no redistribution, no extraction of assets.

Principles that came out of the studies and held up afterwards:

- One hero, centred, that holds the picture. No set dressing that steals attention.
- Negative space: the hero does not touch the edges. An uncropped object reads as real.
- It is born from shadow and revealed by light: silhouette first, then lines that switch on.
- Depth without immensity: layers in front and behind, a mirror floor, a compact space around the
  hero. Huge worlds and distant cameras lose the subject.
- The camera makes it larger than life: low angle, wide lens, slow push from bust to eyes.
- One dominant hue and white, or black with one accent. The body stays dark and neutral; light
  comes through thin lines and eyes, not through large glowing surfaces. The eyes lead.
- Matter in volume, lit: thick shapes, shaded glass, chrome. Flat additive sprites and one-pixel
  lines on 90 % black read as cheap.
- Sometimes the model is simple and the art direction does the work: values, one colour, a few
  strong effects.

## Studying them densely

A frame every two seconds was judged far too coarse, and rightly: it shows neither motion nor how a
shot renews itself.

- Sample at 6 frames per second or more; for one full loop or one phrase, look at every frame.
- Look at 100 % crops of the best frames at the highest resolution you can get. That is where you
  see what the quality is made of. On a creature close-up it was: a material in layers, never
  uniform (pores, stains, creases at the knuckles, lacquered nails on matte skin, painted luminous
  marks); light passing through thin parts; soft shadows; wet eyes; teeth modelled one by one; an
  anatomy with physical logic.
- Measure what you can, on the reference and on your render **with the same chain** (same crop,
  same scale, same script). Numbers from different chains do not compare.
- Note the structure: several admired hero pieces were a single continuous shot, a fixed frontal
  camera, and a loop of 4 to 15 seconds. The quality was in the character and its acting.

```bash
python3 scripts/review_sheets.py sheet reference.mp4 ref-sheet.png --fps 6 --start 60 --duration 8
python3 scripts/motion_check.py reference.mp4 --start 60 --duration 8
```

## The side-by-side

The rule: nothing is shown, and no gate is passed, without your image next to the reference at the
same framing, and a 100 % crop of the same region of each.

```bash
python3 scripts/review_sheets.py pair mine.png reference.png pair.png --height 1080
python3 scripts/review_sheets.py pair mine.png reference.png crop.png --height 800 \
    --crop 800x800+560+140 --crop-right 800x800+900+300
```

Read it in this order, and write what you see:

1. **Thumbnail.** Shrink both to about 200 px. Which one reads at once? What is the first thing the
   eye lands on in each?
2. **Values.** Convert both to grey. Where is the brightest element? Is the subject separated from
   the background?
3. **Forms.** Count the levels of form (large masses, secondary forms, fine detail) in each.
4. **Material at 100 %.** Uniform or layered? What do highlights look like: long and clean, or
   broken into dashes and sparkles?
5. **Edges and sharpness.** Are thin lines crisp? Is the softness in the render or in the file
   format (see `material-and-light.md`)?

The comparison judges quality, not resemblance. "Mine is different" is fine; "mine is flatter,
emptier, blurrier" is the finding.

Why it matters: a scene iterated only against its own previous versions was shown with confidence
and judged very cheap at first sight. Next to the references the causes were obvious: flat sprites,
hairline strokes, no light sculpting anything, tiny elements lost in black, muddy colours.

## The richness bar

Write the bar in the brief, before work. It describes a level, where a list of features would
describe a minimum.

| Axis | The bar |
|------|---------|
| Silhouette | Reads as the subject at 200 px, in grey; its recognisable signs are clean in outline |
| Forms | Large masses, secondary forms and fine detail all present; density varies; areas of rest |
| Material | In layers: roughness varies, hollows are dirtier, ridges are polished or worn, thin parts let light through; holds at 100 % |
| Light | A key that sculpts, a rim that separates, something to reflect; one accent colour |
| Focus | One element leads (often the eyes); the rest supports it |
| Close-up | Detail is sized for the closest shot: nothing important is thinner than two pixels there |
| Life | If it moves: never still, large gestures, secondary motion, parts that play |
| Integration | Subject and background light each other and share the same post-processing |

"The smallest version that works" is a sound habit for code and the wrong one here. If your own
critique finds five ways to enrich the piece, those five things were the job.

## Critique rounds

Before showing a result, at least three rounds:

1. Capture at the hero framing. Build the side-by-side and the 100 % crop.
2. List the gaps the eye hits first, most visible first. Be concrete: "the antlers are smooth
   chrome tubes", "the teeth are identical, like a comb", "the panels are outlined in white".
3. Fix the top two or three. One variable at a time when you are diagnosing; several when the
   causes are known.
4. Capture again at the same framing. If the before/after does not show the change without
   explanation, the round did not happen.

Use a fresh pair of eyes when you can: a reviewer (another agent, or the user's colleague) who has
not followed the work, given only the image and the question "what is this, and what looks cheap?".
Your own reading is anchored on what you meant to build. A fresh reviewer is a check, not a
verdict: the direction stays the user's.

### The blind duel

When two versions of the same asset compete (two finishing passes, two methods on one zone), let a
reviewer who does not know which is which decide:

- Same framing and render for both; shuffle the sides; show front and three-quarters.
- Ask which is more convincing as finished professional work, what differs and where, whether the
  difference shows without being pointed at, and "what betrays an automatic process?". That last
  question found every scripted tell we had: mirror symmetry, constant-thickness ribbons, drawn
  lines, notches, a segmented contour.
- Use a fresh reviewer for each duel. One who has already seen the panels compares with memory.
- A professional anchor helps when it is rendered the same way (a licensed sculpt in the same
  matcap). A frame from a finished video is recognised by its texture and smoke.

What it is not for: ranking different designs. Checked against an owner's past verdicts on five
assets over three shuffles, a blind reviewer kept the professional reference first and the rejected
assets last every time, but it placed a detailed glossy dragon above a mask the owner preferred. Given
the owner's own written bar (graphic read, focal point, restraint, light, material, no automatic
tells), it did no better, and its ranking became unstable from one shuffle to the next. It rewards
density of detail; the owner rewarded a strong read and restraint. A blind verdict is evidence for a
duel, never the user's verdict on a design.

When a diagnosis is yours alone, treat it as a hypothesis. A "hierarchy" pass, verified against our
own eye and a reference, left the user seeing almost no difference apart from the light: the
changes were real in the code and invisible in the picture.

## What to show, and how

- **For a decision** (which silhouette, which palette, which background): show early, show rough,
  and ask one precise question. Two or three variants side by side work well.
- **As a result**: only above the bar, after the rounds, in the real deliverable. A version we
  described as below the bar and showed anyway was judged very simplistic, and cost trust.
- Always with the reference next to it, and with a plain list of what is still weak.
- Separate in your report: the user's decisions, your observations, your measurements, your
  proposals, your assumptions. Do not claim to have judged what your tools cannot see or hear.
- Lead with the picture. Mention the checks that failed; a list of checks that passed tells nobody
  how it looks.
- One active subject at a time. Four parallel subjects produced four slow, unconvincing results;
  the only clear progress that day came from the one that got all the attention.

## Ceilings: prove them, do not announce them

We wrote, before trying, that a script would not reach the organic detail of the reference, and
relayed it. The user's answer was to ask why not. A limit announced in advance sets a ceiling and
lowers the effort, the same way a feature list does.

- Do not announce a ceiling before the attempt. Name the real difficulty instead (organic sculpture
  is thousands of strokes judged by eye; a code-render-look loop is slower than a hand).
- Pick a small **witness zone**, the hardest one (a hand rather than a forearm), and push it in
  short rounds, under a minute each, every round captured at 100 % next to the reference's crop.
  As many rounds as it takes. Conclude only with the sheets in hand.
- Use the levers before concluding: scripted brushes on a subdivided mesh, separate levels of
  detail, measured anatomical landmarks, zone-by-zone rounds.
- If the gate still fails after a real attempt, say so with the evidence and offer the alternatives
  (a base mesh, a licensed sculpt, a different representation, pre-rendering). The choice is the
  user's.

This is compatible with "stop after two tweaks without visible effect". That rule is about
fiddling with parameters of a detail; this one is about not declaring a method dead before testing
it properly. And when one method fails the same gate twice (welded primitives failed for a dragon,
then for a body), it is the method that must change.
