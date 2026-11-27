# Music-reactive visuals

Read this only when the model lives in an audio-driven piece: a visualiser, stage visuals, a music
video in real time. Everything in `animation-and-life.md` applies; this adds what is specific to
music.

## Contents

- Three time scales
- From signal to motion
- Shots and cuts
- Flashes
- Reproducibility
- Checking a piece

## Three time scales

Studying stage visuals frame by frame against their audio showed something counter-intuitive: the
average brightness barely moves after a kick drum (within a few percent). The music is visible
through form and motion, not through global flashes. And everything pulsing on every beat is what
a first attempt does, and what reads as amateur.

| Scale | What changes |
|-------|--------------|
| Phrase (4 or 8 bars), build-up, drop | One large transformation of the subject or its world; a new shot |
| Bar | The frame, the hue, which zone is lit |
| Beat | Light pulsing around the subject, a jaw, a small accent; not a full-screen flash |

Between transformations, motion is continuous and organic. One large gesture per phrase reads
better than a hit on every beat. Calm passages stay sober but never frozen.

When the piece is analysed ahead of time (a file), you know the structure: beats, bars, phrases,
sections, drops. Drive large gestures from the structure, and small ones from the signal. Live
input has no future: keep a slower, safer set of reactions for it.

## From signal to motion

- Never wire a raw band level to a transform. Use an envelope: attack 40-60 ms, release
  200-350 ms.
- Give each visual element its own instrument (kick, snare, hats, bass, lead). Five elements each
  following its own part read as rich; five elements following the same level read as one.
- Springs for impacts: superpose them, never restart a value from zero while it is moving.
- Nothing oscillates above about 5 Hz. A tremor on bass was our own idea and read as a bug.
- Normalise gestures (0 to 1) so that the same choreography works on any track, loud or quiet.

## Shots and cuts

- One shot per phrase, cut on its first beat, never the same shot twice in a row, a slow push
  inside each shot. On an obsidian mask the four shots were: front and tighter; eyes in close-up;
  three-quarter from below; wide.
- Nothing stays on the same composition much beyond a phrase. A 26-second passage on a single
  composition was the first weakness we found in one clip.
- A transition lasts at least a bar and has one strong idea. The one that was chosen in the end:
  everything goes dark during the build-up, only the two eyes remain and grow, and on the drop the
  whole subject appears around them, with a hard cut. It replaced two more elaborate proposals.
- Keep the subject centred and large. Camera moves timed on the music were liked; transitions too
  brief to read were criticised.

## Flashes

Do not forbid yourself flashes, glitches and impact frames: stage visuals use them, and a piece
with none looks tame. Keep them within a limit, and measure it.

- **At most three flashes in any one second**, on the whole picture **and on each tile of a 3 x 3
  grid**. The per-tile check matters: on dark scenes the whole-picture average showed nothing while
  one region strobed.
- A drum roll breaks the limit by itself. Follow at most three kicks per second: ignore a hit that
  arrives less than 0.34 s after the last one you kept, and compute that list once for the whole
  track so that it is the same on every playback.
- Several events can stack in one second (an impact, panels opening, panels closing, a cut to
  black) and add up to four flashes although none of them is a strobe. Check the worst seconds.
- **Replace full-frame white flashes by light.** A white frame is flat and harsh. A burst of
  exposure keeps the picture: multiply the colour, so black stays black and lit areas flare.
  Ours was `colour x (1 + 2.5 x L) + tint x 0.1 x L` for a burst level L between 0 and 1.
- At cuts between very different pictures (dark red to pale pastel), fade the arriving scene up
  over a few tenths of a second.

```bash
python3 scripts/flash_check.py piece.mov
```

The script is a screening tool, not a certification of photosensitive safety.

## Reproducibility

If the same track must give the same piece, and pause and seek must land on the exact picture:

- compute positions, phases and choices as pure functions of musical time and a seed (a hash of
  the phrase index picks the shot; particles are functions of index and time);
- give every stateful effect (echo, feedback, trails, simulations) a way to rebuild after a seek,
  for example by replaying the last 40 frames of history;
- a pre-rendered video layer is addressed by time, not played freely.

## Checking a piece

- Render the complete piece on at least two contrasting tracks before showing it, and watch each
  in full: one frame per second for the whole, every transition at full rate.
- Run `motion_check.py` and `flash_check.py` on the whole duration, not on an excerpt.
- Then watch it live, with sound, in a visible browser. The first live viewing of a piece whose
  exports all passed still showed bugs or trembling: live playback has dropped frames and
  resolution changes that exports do not.
- When the user reports "bugs" without detail, ask where and when (minute, scene) before changing
  anything.
- Do not play sound on the user's machine uninvited; measurements can run muted.
- A subject that suits one kind of music may not suit another. In the project the mask was
  scheduled by the mood of the track rather than shown on everything.
