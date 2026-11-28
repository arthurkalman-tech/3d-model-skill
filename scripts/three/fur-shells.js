/**
 * Fur on a generated model in three.js r187 (WebGPU, TSL): shells, the real-time counterpart of `zone_fur.py`.
 *
 *   import { furShells } from './fur-shells.js';
 *   const fur = await furShells({ mesh, dir, zones, box });   // after zoneMaterial; adds an InstancedMesh to mesh
 *   fur.wind.value = 0.3;                                     // a gust, for life (0 to 1)
 *
 * The same zones and parameters as in Blender (`"fur": {length, comb, saturation, value, avoid, short}` on a zone
 * of `zones.json`). The mesh is drawn again `layers` times (one instanced draw), each copy pushed out along the
 * normal by a share of the strand length and bent towards the comb direction; in each copy, a fragment is kept only
 * inside a strand: a hash per cell of a grid in UV space places one strand per cell, whose radius shrinks with the
 * height. Colour: the generated albedo, desaturated as in the plan, darker at the root and lighter at the tip.
 *
 * Shells are an approximation of the curves Cycles renders: seen edge-on, the layers can show as lines (more layers
 * hide it, at a cost: measure). Coordinates: the GLB is Y-up and faces +z; the tile (for `avoid` and `short`) is the
 * zone board's orthographic front view of `box` (the whole model's bounding box in the mesh's local space).
 */
import * as THREE from 'three/webgpu';
import {
  Discard, Fn, If, clamp, float, floor, fract, hash, instanceIndex, luminance, mix, normalLocal, positionLocal,
  smoothstep, step, texture, uniform, uv, vec2, vec3,
} from 'three/tsl';

const loader = new THREE.TextureLoader();

export async function furShells({ mesh, dir, zones, box, layers = 24, cells = 900 }) {
  const furZones = zones.zones.filter((z) => z.fur && !z.paint);
  if (!furZones.length) return null;
  const albedo = mesh.material.userData?.albedoMap ?? mesh.material.map ?? null;
  const masks = await Promise.all(furZones.map((z) => loader.loadAsync(`${dir}zone-${z.name}.png`).then((t) => {
    t.flipY = false;
    t.colorSpace = THREE.NoColorSpace;
    return t;
  })));
  const bb = box ?? (mesh.geometry.computeBoundingBox(), mesh.geometry.boundingBox);
  const C = bb.getCenter(new THREE.Vector3());
  const S = 2.1 * bb.getSize(new THREE.Vector3()).length() / 2;
  const H = bb.max.y - bb.min.y;
  const tu = positionLocal.x.sub(C.x).div(S).add(0.5);
  const tv = float(0.5).sub(positionLocal.y.sub(C.y).div(S));
  const inBox = (b) => step(b[0], tu).mul(step(tu, b[2])).mul(step(b[1], tv)).mul(step(tv, b[3]));

  // per zone: its mask (with its `avoid` regions cut out), its length (with its `short` regions), its colour knobs
  let w = float(0), len = float(0), sat = float(0), val = float(0), comb = float(0);
  furZones.forEach((z, i) => {
    const f = z.fur;
    let m = texture(masks[i], uv()).r;
    for (const b of f.avoid ?? []) m = m.mul(float(1).sub(inBox(b)));
    let l = float(f.length ?? 0.025);
    for (const [b, k] of f.short ?? []) l = mix(l, l.mul(k), inBox(b));
    w = w.add(m);
    len = len.add(l.mul(m));
    sat = sat.add(float(f.saturation ?? 1).mul(m));
    val = val.add(float(f.value ?? 1).mul(m));
    comb = comb.add(float(f.comb ?? 0.6).mul(m));
  });
  const ws = w.max(1e-4);
  const L = len.div(ws).mul(H), SAT = sat.div(ws), VAL = val.div(ws), COMB = comb.div(ws);
  const furHere = smoothstep(0.35, 0.6, w);

  const wind = uniform(0);
  const h = float(instanceIndex).add(1).div(layers);                 // 0 at the skin, 1 at the tips
  // push out along the normal, bend towards -y (combed down) and a little with the wind; bend grows with h²
  const down = vec3(0, -1, 0);
  const tang = down.sub(normalLocal.mul(normalLocal.dot(down))).normalize();
  const bend = h.mul(h).mul(COMB.mul(0.8)).add(wind.mul(h.mul(h)).mul(0.3));
  const offset = normalLocal.mul(h.mul(L).mul(float(1).sub(COMB.mul(0.5)))).add(tang.mul(bend.mul(L)))
    .add(vec3(wind.mul(h.mul(h)).mul(L).mul(0.4), 0, 0));

  const mat = new THREE.MeshPhysicalNodeMaterial();
  mat.positionNode = positionLocal.add(offset.mul(furHere));
  // one strand per cell of a UV grid; its position and length are random per cell, its radius narrows to the tip
  const cell = floor(uv().mul(cells));
  const rnd = hash(cell.x.add(cell.y.mul(7919)));
  const rnd2 = hash(cell.x.mul(3.1).add(cell.y.mul(17.3)).add(11));
  const local = fract(uv().mul(cells)).sub(vec2(rnd, rnd2).mul(0.5).add(0.25));
  const strandLen = rnd.mul(0.8).add(0.6);                         // 60 to 140 % of the length, as in Blender
  const radius = float(0.45).mul(float(1).sub(h.div(strandLen)));
  mat.colorNode = Fn(() => {
    If(furHere.lessThan(0.5).or(h.greaterThan(strandLen)).or(local.length().greaterThan(radius)), () => {
      Discard();
    });
    const a = albedo ? texture(albedo, uv()).rgb : vec3(0.1);
    const g = vec3(luminance(a));
    const c = mix(g, a, SAT).mul(VAL);
    return c.mul(mix(float(0.55), float(1.25), h));
  })();
  mat.roughnessNode = float(0.55);
  mat.metalnessNode = float(0);
  mat.sheenNode = vec3(0.5);
  mat.sheenRoughnessNode = float(0.4);
  mat.side = THREE.DoubleSide;

  const shells = new THREE.InstancedMesh(mesh.geometry, mat, layers);
  const id = new THREE.Matrix4();
  for (let k = 0; k < layers; k++) shells.setMatrixAt(k, id);
  shells.frustumCulled = false;
  mesh.add(shells);
  return { shells, wind, layers };
}
