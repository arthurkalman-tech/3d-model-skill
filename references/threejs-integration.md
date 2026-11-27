# three.js integration (WebGPU and TSL)

Written against **three.js r187** (`three/webgpu`, `three/tsl`). The API names below were checked
in the r187 sources; the code blocks were assembled for this document and **not executed as
written**. three.js renames things between releases (`PostProcessing` became `RenderPipeline` in
r183, for example): read the version in your `package.json` and check names in `node_modules/three`
before relying on them.

## Contents

- The first goal: reproduce the Blender still
- A minimal skeleton
- Materials: keep glTF's or rebuild by name
- Wiring baked maps
- Reflections and environment
- Glow and post-processing
- Pitfalls we hit on r187
- Live is the verdict
- Debug views

## The first goal: reproduce the Blender still

Before adding motion or effects, load the GLB, place the camera from the exported description
(see `baking-and-export.md`) and reproduce the hero still at the same framing. Put the two side by
side at 100 %. List the gaps and close them one at a time. In the project the first engine still
was already close in sharpness; the gaps were all in light and material: the glow that should bathe
the eye frames, highlights broken into dashes by over-decimation, engravings thinner than a pixel,
missing haze, a different tone mapping.

Record what the engine cannot afford and say so: soft shadows from several small point lights cost
39 ms per frame in our scene and were left out.

## A minimal skeleton

```js
import * as THREE from 'three/webgpu';
import { pass, mrt, output, emissive, texture, uv, normalMap } from 'three/tsl';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const renderer = new THREE.WebGPURenderer({ canvas, antialias: true });
await renderer.init();
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;      // decide by side-by-side

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(23, window.innerWidth / window.innerHeight, 0.1, 100);
const gltf = await new GLTFLoader().loadAsync('model.glb');
scene.add(gltf.scene);

const pipeline = new THREE.RenderPipeline(renderer);
const scenePass = pass(scene, camera);
scenePass.setMRT(mrt({ output, emissive }));             // a second target with what should glow
const glow = bloom(scenePass.getTextureNode('emissive'), 0.6, 0.15, 0.0);   // strength, radius, threshold
pipeline.outputNode = scenePass.getTextureNode('output').add(glow);

await scenePass.compileAsync(renderer);                  // compile shaders before the first frame
renderer.setAnimationLoop(() => pipeline.render());
```

## Materials: keep glTF's or rebuild by name

For a prop, the materials that `GLTFLoader` creates are fine. For a hero, rebuild them as node
materials in the engine, keyed by the material **name** exported from Blender, with the shared
numbers read from a JSON written by the export script. You get control over every layer, values
that can be driven live, and one source of truth for constants.

```js
gltf.scene.traverse((object) => {
  if (!object.isMesh) return;
  const build = MATERIALS[object.material.name];         // your table: name -> function
  if (build) object.material = build(object);
});
```

`THREE.MeshPhysicalNodeMaterial` accepts the usual properties (`color`, `roughness`, `metalness`,
`clearcoat`, `clearcoatRoughness`, `ior`, `transmission`, `thickness`) and node slots that replace
them per pixel: `colorNode`, `normalNode`, `roughnessNode`, `metalnessNode`, `emissiveNode`,
`aoNode`, `clearcoatNode`, `clearcoatRoughnessNode`, `clearcoatNormalNode`, `transmissionNode`,
`positionNode`. A dark lacquer or volcanic glass is a dielectric with a coat: `metalness: 0`,
`ior: 1.5`, `clearcoat` near 1 (see `material-and-light.md`).

Find moving parts by object name and animate their transforms; keep each one a separate node in
the GLB.

## Wiring baked maps

```js
async function dataTexture(url) {
  const map = await new THREE.TextureLoader().loadAsync(url);
  map.colorSpace = THREE.NoColorSpace;    // data, not colour: no sRGB decoding
  map.flipY = false;                      // matches the UVs of a glTF mesh
  map.anisotropy = 8;
  return map;
}

const normals = await dataTexture('maps/low-normal-tangent.png');
const packed = await dataTexture('maps/low-ao-masks.png');   // R occlusion, G relief, B edge fade

material.normalNode = normalMap(texture(normals, uv()));     // tangent space
material.aoNode = texture(packed, uv()).r;
```

- Textures loaded apart from the GLB need `flipY = false` to line up with the mesh's UVs
  (`GLTFLoader` sets this on its own textures).
- **Object-space normals**: decode to -1..1, swap axes from Blender to glTF, (x, y, z) to
  (x, z, -y), then transform to view space for `normalNode` (r187's `NormalMapNode` does that last
  step with `transformNormalToView` when its `normalMapType` is `THREE.ObjectSpaceNormalMap`). A
  part that rotates must rotate its baked normal with it.
- **ID maps**: `magFilter` and `minFilter` to `THREE.NearestFilter`, `generateMipmaps = false`.
- **Sub-pixel relief** disappears into mipmaps. Either widen the relief, or switch mipmaps off on
  that tile and supersample.
- **Specular aliasing**: glossy highlights sparkle along low-poly edges and over fine relief. Where
  the mip-averaged normal is shorter than unit length, the normal varies inside the pixel; raise
  the roughness there (Toksvig's method), and again with the screen-space variation of the normal.
  This removed the sparkle and the white outlines around panels.

## Reflections and environment

On a smooth glossy form, the reflected world is the look. Options, cheapest first:

- an environment built in code or a small HDR, prefiltered with `THREE.PMREMGenerator` and set as
  `scene.environment`;
- analytic reflection bands computed in the material (we exported Blender's rectangular lights and
  evaluated their reflection directly: long, sharp, controllable highlights);
- a cube camera that renders the real scene around the subject (six extra scene renders at a small
  size), and a planar reflector for a mirror floor.

Screen-space reflections miss everything off screen, and transmission does not see another
transmissive object. Measure each option (`performance.md`).

## Glow and post-processing

- Glow on a dedicated channel, as in the skeleton: only materials that write to `emissive` (or to
  your own MRT output) bloom. Keep it tight: short radius, and only the elements chosen to glow.
  A wide glow veils the image and was the main cause of "not sharp".
- Anti-aliasing: a temporal method (TRAA) hides shimmer on fine detail but needs warm-up frames and
  a history reset on cuts. Supersampling (rendering larger and reducing) gives the cleanest thin
  lines when the budget allows.
- A 2D layer over the 3D (distortion, echoes, chromatic shifts) can add a lot. Keep the subject
  readable, and keep its focal colour (the eyes) stable under whatever palette the layer applies.

## Pitfalls we hit on r187

- **Render targets ignore the renderer's pixel ratio.** r187 renders a render target at a pixel
  ratio of 1 (`Renderer._renderScene` multiplies the viewport and scissor by the pixel ratio only
  for the canvas). Viewports and scissors set on a `RenderTarget` are in that target's own pixels.
  Code that divided by `renderer.getPixelRatio()` was correct in frame-by-frame exports (ratio 1)
  and wrong live on a high-density screen: tiles written at the wrong place and size, and the
  WebGPU error "Scissor rect ... not contained in the render area" as soon as the scale dropped
  under 1.
- **A material with its own `mrtNode` needs a target that has those outputs.** `MRTNode` keeps
  only the outputs whose names match a texture of the current target. Rendering such a material
  into a plain target gave an empty output structure, the WGSL error "structures must have at
  least one member", and a pipeline that never became ready. Name the target's texture
  (`renderTarget.texture.name = 'output'`), as `pass()` does for its own.
- **Precompile in the state you render in.** `renderer.compileAsync(scene, camera)` compiles for
  the current target and MRT. Called outside the scene pass it compiled the wrong variants (and
  triggered the error above). `PassNode.compileAsync(renderer)` sets the pass's target and MRT
  first.
- **Toggling visibility of lights recompiles materials.** Hiding a group that contains lights
  changed the light set and stalled the frame. Leave the lights in the scene and set their
  intensity to 0.
- **A NaN spreads.** One NaN pixel entering the bloom becomes a black or white frame. Bisect with a
  direct `renderer.render(scene, camera)`, without the pipeline. `scripts/flash_check.py` reports
  isolated black frames.
- **A hidden tab or panel renders nothing.** `requestAnimationFrame` stops and the WebGPU canvas
  reads back as a flat image. Captures and measurements need a visible page.
- **Temporal effects lag in stills.** A still taken right after a seek shows the previous history.
  Render some warm-up frames first (we used 24).
- **GPU timestamp queries misreported** in our browser (32 ms shown at 120 frames per second). Do
  not trust `trackTimestamp` without cross-checking against frame intervals.
- **Hot reload during a capture** reloads the page mid-render. Do not edit a file that a running
  capture depends on.

## Live is the verdict

A frame-by-frame export hides what a viewer gets: the real resolution on a high-density screen,
dynamic resolution dropping, shader-compile stalls, missed frames, WebGPU validation errors in the
console. A first version judged only on exported frames was found buggy, pixelated and
unresponsive at its first live viewing.

- Look at it running in a visible browser, at the screen's real pixel ratio, with the console
  open, before presenting.
- Run the whole sequence, not a 14-second sample. An effect that was fine at the start overflowed
  three minutes in.
- Headless browsers give orders of magnitude and iteration images, not the verdict.
- Then measure (`performance.md`), live as well as back-to-back.

## Debug views

Give every layer a switch, by URL parameter or key, that can show it **alone** or turn it **off**:
the background, each post-processing step, each light group, each map (normal, AO, masks, IDs).
A background that stayed black after a strong musical moment resisted three rounds of parameter
tuning, none of which changed the picture. Displaying that layer alone showed it was rendered, and
bright: a halo mask applied after it, meant to darken the area behind the subject, was hiding it,
and in close-ups the subject's silhouette covered most of the screen. We had been tuning a layer
that was never the problem. Look first, tune afterwards.
