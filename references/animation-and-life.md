# Animation and life

## Contents

- What "alive" turned out to mean
- What a script animates well, and what it does not
- The camera
- Vivid is fluid, never vibrating
- Measuring motion
- Looking at motion
- Iterating fast

## What "alive" turned out to mean

A head was judged to lack life badly although it had animation: lights pulsing, sparks, small
oscillations, seen from the front by a fixed camera. Compared frame by frame with admired
references, the difference was clear. They changed twice as much from one half-second to the next,
and in specific ways:

1. **The subject is never frontal and still.** It turns, or the camera orbits; the angle changes
   all the time. Lights switch on and off by zone.
2. **The subject performs.** Large gestures of the whole body, with anticipation, arcs and
   overshoot; hands reaching toward the camera in foreshortening. Slow at the start of a gesture,
   fast in the middle, slow at the end.
3. **Secondary elements live.** Smoke leaving a mouth, hair, branches, cloth, sparks.
4. **Or the edit does the work.** Cuts on the beat, palette flips, mirrored and duplicated
   subjects.

A recipe that turned the verdict to "better":

- permanent rotation or orbit, a new angle at each strong moment;
- large poses instead of small oscillations;
- lights by zone, a real volume of smoke behind;
- a few cuts (eyes close-up, three-quarter, profile, wide) and an echo effect.

The next request went further in the same direction: the whole face should play (mouth, eyes,
moving parts), and so should the background.

And one from another admired piece, which had no cuts and a fixed frontal camera: a character with
a dense, layered model, acting one continuous gesture in a seamless loop of four seconds. Loops of
4 to 15 seconds were the norm in that set. A short loop with real acting beats a long sequence of
effects.

## What a script animates well, and what it does not

**Works: mechanisms, light and procedural matter.** A jaw on hinges driven by an envelope, blades
that fan out, rings that turn by notches, irises that track, panels that light up in sequence,
smoke and particles computed from time. These are functions of a few parameters, and they can be
driven live by any input.

**Does not work: acting written as keyframes in code.** A body was refused three times; the third
refusal was its dance, animated by key poses written in code. Frame by frame, its staff twirled
like a majorette's baton and passed through the head, the torso stayed rigid, and only the arms
flapped.
The motion statistics matched the reference's. You cannot judge a performance you never watch
continuously, and writing keys by code is exactly that.

If a body must act:

- use motion capture (check its licence and ask before downloading), or an analysis of a video
  the user provides, and retarget it; add hand-made layers only on top (breathing, weight);
- or keep the body out and let a mask, a head or an object live by mechanisms, light and smoke.
  That was the final choice in the project, and the version that was kept.

Deforming meshes need a real rig and clean weights; a base mesh that comes rigged saves that work.
Rigid parts need only pivots.

For motion that must be reproducible (pause, seek, export), prefer **stateless** animation: every
value is a function of time and inputs. Anything with state (springs, feedback, simulations) must
be able to rebuild itself after a seek, for instance by replaying a short history.

## The camera

- A fixed frontal camera for 80 seconds killed a beautiful object. The same object with **one
  shot per phrase** came alive: front and tighter; a close-up on the eyes that follows the head; a
  three-quarter view from below; a wide shot showing the surroundings. Cut on the first beat of
  the phrase, never the same shot twice in a row, alternate the side of the three-quarter, and
  push in slowly (about 8 %) within each shot.
- A fixed frontal camera is fine **when the subject itself performs**. The failure is a static
  camera on a static subject.
- Low angles and wide lenses make a subject larger than life. Keep it large in the frame and whole
  most of the time; distant cameras and huge spaces lose it.
- A close-up that follows a moving head should follow a smoothed orientation, not the raw one, or
  the frame inherits every twitch.
- Motion blur with a rotating camera turns fine detail to mush. Use a short shutter or none.
- A transition is a moment in itself: give it at least a bar of music and one strong, legible
  gesture. A build made of many small steps (pieces assembling one by one) read as weak next to
  the simpler idea that replaced it: darkness, two eyes, then the whole subject appearing on the
  hit. Do not let the focal element shrink on its way.

## Vivid is fluid, never vibrating

A version built to be "very animated" was seen as flickering and shaking, as if it were bugged.
The measured cause: the picture went back and forth from
one frame to the next on half or more of its frames. An oscillation near the frame rate reads as a
defect. "Very animated" means large fluid gestures.

Causes we found, and their fixes:

| Cause | Fix |
|-------|-----|
| A fast tremor added on purpose (on bass) | Nothing oscillates above about 5 Hz |
| Raw, unsmoothed input signals driving transforms | Envelopes with an attack of 40-60 ms and a release of 200-350 ms |
| Springs restarted from zero at each event | Superpose springs; never reset a moving value |
| Brightness jumping between frames | Bound the change in brightness per frame |
| Grain or sub-pixel detail crawling when upscaled | Smooth the upsampling; supersample; size detail in pixels |

## Measuring motion

```bash
python3 scripts/motion_check.py clip.mov                      # centre crop at full resolution
python3 scripts/motion_check.py clip.mov --whole              # whole picture, reduced
python3 scripts/motion_check.py clip.mov --start 40 --duration 10
```

**Back-and-forth ratio** (jitter). Smooth motion sits near 0.5; above 0.9 a frame undoes the
previous one. In the project the good version had a median of 0.58 with 0 to 1 % of frames above
0.9; the "bugged" one had 0.86 to 1.10 with 47 to 81 % above. The script's verdict uses the share
above 0.9 (under 5 %) and the longest run (under 30 frames). The median is informative only: film
grain and fields of points raised it to 0.66-0.76 on versions that looked fine. Compare with
`--whole` or with a grain-free render when in doubt.

**Calm frames.** The share of frames that change much less than the median. Measured the same way
on a reference that "never stops": 2 %. On our passes: a blocking with held poses, 97 %; simple
Bezier interpolation between keys, 32 %; with a continuous layer of life on top, 21 %; a finished
phrase, 2 %. The calm falls right after each key, where curves flatten on arrival: overshoot and
continuous secondary motion fill it.

**Frozen spans.** A second where nothing moves is either an intention or a stalled export.

Two warnings that cost us:

- **A good number does not prove good acting.** The refused dance had the reference's 2 % of calm
  frames.
- **A global frame difference does not measure life.** Smoke and grain inflate it.

Always measure the reference and your clip with the same script and the same window.

## Looking at motion

Numbers tell you where to look. Then look:

```bash
python3 scripts/review_sheets.py consecutive clip.mov check.png --start 12.0 --frames 30
python3 scripts/review_sheets.py sheet clip.mov sheet.png --fps 6
```

- **Thirty consecutive frames at full rate** show interpenetration, a rigid torso, jitter and
  popping. Sheets at one or six frames per second cannot show any of them.
- A sheet at six frames per second shows rhythm: where the picture renews itself and where it
  stalls.
- Watch the clip at speed, in the real player, with sound if there is sound.
- Check the **whole duration**. A 14-second sample passed; the problem was three minutes in.
- Run `scripts/flash_check.py` on anything with fast light changes (see `music-reactive.md`).

## Iterating fast

The pace was judged too slow several times. What slowed us: full-resolution exports at every
round, several rereads of every clip, changes of method mid-way, and several subjects competing
for one machine.

- Stills first. Then clips of 3 to 4 seconds at 540p. A full-resolution export only when the short
  clip convinces.
- One gate, one visible proof. At most two tries per detail before stepping back.
- Test the animation and the effects early, on a rough model, instead of polishing stills. The
  moving result is what gets judged.
- One subject at a time, with the whole machine.
