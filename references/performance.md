# Budgets and frame cost

## Contents

- Set the budget first
- What we measured
- Measure per item before optimising
- How to measure
- Pixel ratio and resolution
- Levers, in the order we would try them
- Reading the numbers honestly

## Set the budget first

The budget comes from the target, written in the brief: device, resolution, frame rate.

- 60 frames per second leaves **16.7 ms** per frame; 120 leaves 8.3 ms.
- A high-density screen multiplies pixels: a 3024 x 1964 display has 2.9 times the pixels of
  1920 x 1080. Per-pixel effects cost that much more.
- Split the frame budget between the subject, its background, post-processing, and a margin. The
  split is yours to decide and to verify; as a starting heuristic, keep a quarter of the frame
  free. A scene that just fits when the machine is cool misses frames once it has warmed up.

Triangle and texture budgets are consequences, not goals. Derive them by measuring on the target
rather than adopting figures from elsewhere.

## What we measured

One Apple-silicon laptop, Chrome (mostly headless), three.js r187 with WebGPU, 1080p unless
stated. These are project measurements, relative to our scenes; use them to know what to suspect,
not as constants.

| Item | Cost |
|------|------|
| Mask of 663 000 triangles, dark glass material, whole engine | 5.1 ms per frame |
| Same at twice the resolution (supersampled) | 19.4 ms |
| Low-poly of 320 000 triangles with a baked 4K ornament map | 3.5 ms; 17 ms supersampled |
| Low-poly 420 000 + 100 000 with layered material from four 4K maps | about 18 to 19 ms supersampled |
| Fine-grain layer in the material | +0.8 ms supersampled |
| A full-screen 2D distortion filter with eleven effects | +1 ms |
| Full-screen ray-marched smoke behind the subject, at half resolution | 20 to 37 ms |
| The same smoke capped at 640 px wide, fewer steps, smoothed upsampling | frame back to 16-20 ms in total |
| Soft shadows for a handful of small point lights | 39 ms (dropped) |
| Volumetric fog material, 32 steps | +4.3 ms at 1080p, +12.3 ms at 3024 x 1964 |
| Mirror floor plus a cube camera for reflections | +2.2 ms, nearly independent of screen size |
| Screen-space reflections instead of the mirror floor | +1.8 ms at 1080p, +4.4 ms at 3024 x 1964 |
| One million stateless particles | +0.2 to +0.5 ms |
| Four million | +7 to +10 ms |

The pattern: **triangles were cheap, pixels were expensive.** Costs that come from extra scene
renders at a fixed small size (cube camera, half-size reflector) barely change with the screen.
Costs computed per pixel (volumes, ray marching, screen-space effects, heavy materials on a subject
that fills the frame) grow with resolution and pixel ratio.

## Measure per item before optimising

The story that justifies the rule: a scene with a 420 000-triangle mask ran at 27 to 46 ms per
frame. The mask was the obvious suspect, and decimating it was the obvious plan. Switching items
off one at a time showed the scene **without the smoke behind the mask** at 9 ms. The smoke, a
full-screen ray march, cost 20 to 37 ms. The fix touched one file: cap the smoke's width at 640 px
whatever the screen (it is soft, it needs no detail), reduce the march from 10, 8 and 6 steps per
layer to 7, 6 and 4, and read the result back with four taps at 0.6 texel so that the enlarged
grain does not crawl. The whole scene went to 16-20 ms, and the mask kept every triangle.

So, before any optimisation:

1. List the items: subject, each background layer, each light with shadows, each post-processing
   step, each extra render (reflections, cube cameras, shadow maps).
2. Measure the full frame, then the frame with each item switched off. The difference is the
   item's cost. Costs are not strictly additive, so measure the final combination too.
3. Fix the largest first. Measure again.

## How to measure

Two measurements, because they answer different questions.

**Live intervals**: what the viewer gets. Render on `requestAnimationFrame` and record the time
between frames. It is capped at the display rate, so a light scene always reads 16.7 ms at 60 Hz;
it tells you whether you hold the rate, not how much margin you have.

**Back-to-back throughput**: the margin. Render N frames in a row without waiting for the display,
wait for the GPU to finish, divide.

```js
// API names checked against three r187; not executed as written. WebGPU backend only.
const raf = () => new Promise(requestAnimationFrame);

async function liveIntervals(renderFrame, frames = 45, warmup = 24) {
  for (let i = 0; i < warmup; i++) { renderFrame(); await raf(); }      // let temporal effects settle
  const gaps = [];
  let last = 0;
  for (let i = 0; i < frames; i++) {
    const t = await raf();
    if (last) gaps.push(t - last);
    last = t;
    renderFrame();
  }
  gaps.sort((a, b) => a - b);
  const budget = 1000 / 60;
  return { medianMs: gaps[gaps.length >> 1], lateShare: gaps.filter((g) => g > budget * 1.15).length / gaps.length };
}

async function throughput(renderer, renderFrame, frames = 20, runs = 2) {
  const queue = renderer.backend.device.queue;                          // GPUQueue
  const results = [];
  for (let r = 0; r < runs; r++) {
    await queue.onSubmittedWorkDone();
    const start = performance.now();
    for (let i = 0; i < frames; i++) renderFrame();
    await queue.onSubmittedWorkDone();
    results.push((performance.now() - start) / frames);
  }
  return Math.min(...results);                                          // ms per frame
}

async function costPerItem(renderer, renderFrame, items) {              // items: { name: object with .visible }
  const all = await throughput(renderer, renderFrame);
  const table = { all };
  for (const [name, item] of Object.entries(items)) {
    item.visible = false;
    table['without ' + name] = await throughput(renderer, renderFrame);
    item.visible = true;
  }
  return table;
}
```

Traps we fell into:

- Waiting for the GPU after **every** frame floors the result at the display interval: the browser
  yields at the screen's rhythm. Wait once per series.
- With a `pass()` scene pass, back-to-back renders redrew the scene only once per animation
  frame; the rest of the series re-ran post-processing alone and the throughput read 2 to 3 ms. If
  your number is implausibly low, the scene is not being redrawn. We advanced three's node frame
  by hand between renders (`renderer._nodes.nodeFrame.update()`, a private API in r187).
- Switching an item off by `visible = false` can trigger a recompile on the first frame (lights
  especially). Render a few warm-up frames after each switch.
- `renderer.info.render.drawCalls` and `.triangles` tell you what was submitted, not what it cost.
- Sustained back-to-back rendering heats the machine. A first pass gave 60 frames per second on a
  heavy scene; a second pass after several series gave 50. Read "just fits" as "does not fit".
- One measurement at a time on a machine. A capture taken while another render runs is wrong.
  When several agents share a GPU, use a lock (a directory created before a capture and removed
  after, with the owner's name inside) and wait on the lock itself, nothing else.

## Pixel ratio and resolution

- `renderer.setPixelRatio(window.devicePixelRatio)` on a high-density laptop quadruples the pixels
  of a naive 1x render. Cap it (`Math.min(devicePixelRatio, 2)`), or drive it.
- **Dynamic resolution**: lower the pixel ratio when frames run long, raise it when there is
  room. What we learned tuning one:
  - require the slowness to last (48 frames in our case) before lowering, so that a burst of slow
    frames at a scene change does not set a low scale;
  - ignore the first seconds after a scene change, when shaders compile;
  - remember the scale each scene needed, and go straight to it on re-entry, or the regulator
    oscillates: up after a calm stretch, missed frames, down again;
  - put a soft floor. Below about 62 % of 1080p we judged the loss of sharpness worse than
    running at 50 frames per second instead of 60.
- **Render targets are in their own pixels.** In r187 a render target is rendered at a pixel ratio
  of 1. Size them from the drawing-buffer size you want; never divide a viewport or a scissor by
  the renderer's pixel ratio (see `threejs-integration.md`).
- **Cap soft effects in absolute pixels**, not as a fraction of the screen. Half of a
  high-density screen is still a lot of pixels for smoke.
- **Supersampling** (twice the resolution, reduced) is the costliest sharpness lever: about four
  times the pixel work. Use it for stills and exports, and live only when the budget shows room.

## Levers, in the order we would try them

1. Measure per item. Often the fix is one item.
2. Lower the resolution of soft, per-pixel effects; cap it in absolute pixels; upsample with a
   small blur.
3. Reduce steps and samples in ray marches, volumes and blurs.
4. Drop or bake the expensive lights (soft shadows from many sources).
5. Lower the global pixel ratio, with a floor.
6. Simplify the heaviest material on the pixels it covers (fewer texture samples, fewer layers at
   a distance).
7. Only then, geometry: decimate, merge draw calls, instance repeated parts.

## Reading the numbers honestly

- State the machine, the browser, the resolution and the pixel ratio with every figure.
- A headless browser gives orders of magnitude. Verify in a visible window, on the target device
  if you can, with everything else the piece will run alongside.
- Compare figures within one session. An hour apart, on a warmer machine, the same scene settled
  at half the resolution scale it had held before.
- A budget met in a 5-second test says little about a 5-minute piece. Measure at several moments,
  including the heaviest ones and the transitions.
- Never present "fits the budget" from an export. Exports do not run at the display rate.
