/**
 * The engine side of a generated model's material zones (three.js r187, `three/webgpu` and TSL).
 *
 *   import { zoneMaterial } from './zone-material.js';
 *   const mat = await zoneMaterial({ mesh, dir: '/models/mask/', zones, looks });
 *   mesh.material = mat;
 *
 * `zones` is `zones.json` from `material_zones.py` (+ `blender_paint_zone.py`), `looks` is `looks.json`: the same
 * numbers Blender uses (`blender_hero_lookdev.py --plan`). Each base zone has a mask `zone-<name>.png` in the model's
 * UV space; the material's parameters (colour, roughness, metal, coat, sheen, emission) are the masks' weighted
 * average of the zones' looks. A painted zone (a glowing core) is projected from its view with `paint-<name>.png`,
 * exactly as in Blender, and goes on top. `cavity.png` (`blender_bake_cavity.py`) stands for Blender's Pointiness:
 * 0 in hollows, 1 on ridges.
 *
 * Differences with Cycles, by design: subsurface is not reproduced (a small `sss` is dropped); the parameters are
 * blended, where Blender blends whole shaders (identical where masks are 0 or 1, which they nearly all are).
 * Coordinates: the GLB is Y-up; Blender's (X, Y, Z) is (x, -z, y) here.
 */
import * as THREE from 'three/webgpu';
import { texture, uv, positionWorld, normalWorld, vec3, vec2, float, mix, clamp, luminance, saturation, step, dot, uniform, smoothstep } from 'three/tsl';

const loader = new THREE.TextureLoader();
const load = (url, colour, flipY) =>
  loader.loadAsync(url).then((t) => {
    t.flipY = flipY;
    t.colorSpace = colour ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.anisotropy = 8;
    t.needsUpdate = true;
    return t;
  });

const LOOK_KEYS = ['base', 'albedo_mix', 'saturation', 'value', 'rough', 'metal', 'coat', 'coat_rough', 'sss', 'sheen',
  'grain', 'emission', 'emission_hot', 'cavity_tint', 'tint', 'transmission', 'thin_film', 'edge_wear', 'specular'];

export async function zoneMaterial({ mesh, dir, zones, looks }) {
  const src = mesh.material;
  // the concept projected onto the model when present (albedo-proj.png, blender_concept_camera.py), else the generated
  // albedo (glTF UVs, flipY false)
  let albedoTex = src.map;
  try { albedoTex = await load(dir + 'albedo-proj.png', true, false); } catch { /* none: the generated texture */ }
  const A = texture(albedoTex).rgb;
  const MR = src.metalnessMap ? texture(src.metalnessMap) : null;   // G roughness, B metal
  let cavTex = null;
  try { cavTex = await load(dir + 'cavity.png', false, false); } catch { /* no cavity map: flat */ }
  const cav = cavTex ? texture(cavTex).r : float(0.5);

  const lookOf = (z) => {
    const l = { ...(looks[z.look ?? 'albedo'] ?? looks.albedo) };
    for (const k of LOOK_KEYS) if (z[k] !== undefined) l[k] = z[k];
    return l;
  };
  const params = (l, p) => {
    let col;
    if (!Array.isArray(l.base)) col = saturation(A, l.saturation ?? 1).mul(l.value ?? 1);
    else {
      col = vec3(...l.base);
      if (l.albedo_mix) {
        const m = l.albedo_mix;
        col = col.mul(clamp(luminance(A).div(0.6), 0, 1).mul(2 * m).add(1 - m));
      }
    }
    if (l.tint) col = col.mul(vec3(...l.tint));
    if (l.cavity_tint) col = mix(col.mul(vec3(...l.cavity_tint)), col, cav);
    let rough = l.rough === 'map' && MR ? MR.g : Array.isArray(l.rough) ? mix(float(l.rough[1]), float(l.rough[0]), cav) : float(l.rough === 'map' ? 0.5 : l.rough ?? 0.5);
    let metal = l.metal === 'map' && MR ? MR.b : float(l.metal === 'map' ? 0 : l.metal ?? 0);
    if (l.edge_wear) {
      // worn edges, as in Blender: on the ridges the colour, metal and roughness move to the bare metal
      const ew = l.edge_wear;
      const w = smoothstep(ew.from ?? 0.6, 1, cav).mul(ew.amount ?? 0.8);
      col = mix(col, vec3(...(ew.color ?? [0.45, 0.32, 0.16])), w);
      metal = mix(metal, float(1), w);
      rough = mix(rough, float(0.25), w);
    }
    let emis = vec3(0);
    if (l.emission) {
      const e = l.emission;
      emis = l.emission_hot && p ? mix(vec3(...e.slice(0, 3)), vec3(...l.emission_hot), p.mul(p)).mul(e[3]) : vec3(...e.slice(0, 3)).mul(e[3]);
    }
    return { col, rough, metal, coat: float(l.coat ?? 0), coatRough: float(l.coat_rough ?? 0.03), sheen: float(l.sheen ?? 0),
      trans: float(l.transmission ?? 0), irid: float(l.thin_film ? 1 : 0), emis, spec: float((l.specular ?? 0.5) * 2) };
  };
  const blend = (a, b, w) => Object.fromEntries(Object.keys(a).map((k) => [k, mix(a[k], b[k], w)]));

  // base zones: normalised weighted average of their looks
  const base = zones.zones.filter((z) => !z.paint);
  const masks = await Promise.all(base.map((z) => load(`${dir}zone-${z.name}.png`, false, false)));
  let acc = null, wsum = float(0);
  base.forEach((z, i) => {
    const w = texture(masks[i], uv()).r;
    const p = params(lookOf(z), null);
    const scaled = Object.fromEntries(Object.entries(p).map(([k, v]) => [k, v.mul(w)]));
    acc = acc ? Object.fromEntries(Object.keys(acc).map((k) => [k, acc[k].add(scaled[k])])) : scaled;
    wsum = wsum.add(w);
  });
  let P = Object.fromEntries(Object.entries(acc).map(([k, v]) => [k, v.div(wsum.max(1e-4))]));

  const gains = {};
  // painted zones: projected from their view (Blender coordinates rebuilt from the Y-up glTF ones)
  for (const z of zones.zones.filter((z) => z.paint && z.proj)) {
    const pr = z.proj;
    const tex = await load(dir + pr.image, false, true);
    const bx = positionWorld.x, by = positionWorld.z.negate(), bz = positionWorld.y;
    const h = pr.h === 'X' ? bx : by, hc = pr.h === 'X' ? pr.C[0] : pr.C[1];
    const pu = h.sub(hc).mul(pr.sign / pr.S).add(0.5), pv = bz.sub(pr.C[2]).div(pr.S).add(0.5);
    const inside = step(0, pu).mul(step(pu, 1)).mul(step(0, pv)).mul(step(pv, 1));
    const nb = vec3(normalWorld.x, normalWorld.z.negate(), normalWorld.y);
    const facing = step(pr.facing, dot(nb, vec3(...pr.look).negate()));
    const posB = vec3(bx, by, bz);
    const near = pr.front_half ? step(dot(posB, vec3(...pr.look)), pr.C[0] * pr.look[0] + pr.C[1] * pr.look[1] + pr.C[2] * pr.look[2]) : float(1);
    const p = texture(tex, vec2(pu, pv)).r.mul(inside).mul(facing).mul(near);
    const zp = params(lookOf(z), p);
    // (a gain per painted zone, for life: `mat.userData.emissionGain[name].value`, 1 by default)
    gains[z.name] = uniform(1);
    zp.emis = zp.emis.mul(gains[z.name]);
    P = blend(P, zp, p);
  }

  const mat = new THREE.MeshPhysicalNodeMaterial();
  mat.colorNode = P.col;
  mat.roughnessNode = P.rough;
  mat.metalnessNode = P.metal;
  mat.clearcoatNode = P.coat;
  mat.clearcoatRoughnessNode = P.coatRough;
  mat.sheenNode = vec3(1).mul(P.sheen);
  mat.sheenRoughnessNode = float(0.5);
  // (Blender's Specular IOR Level 0.5 is three.js's specularIntensity 1; a matte fleece is about 0.1, i.e. 0.2 here)
  mat.specularIntensityNode = P.spec;
  mat.emissiveNode = P.emis;
  if ((zones.zones ?? []).some((z) => lookOf(z).transmission)) mat.transmissionNode = P.trans;
  // (the thin film of Blender's Principled BSDF: one thickness per material here, the largest of the zones)
  const films = zones.zones.map((z) => lookOf(z).thin_film ?? 0);
  if (Math.max(...films) > 0) {
    mat.iridescenceNode = P.irid;
    mat.iridescenceIOR = 1.4;
    mat.iridescenceThicknessRange = [Math.max(...films), Math.max(...films)];
  }
  mat.userData.zoneParams = P;     // (the blended parameters, for debug views)
  mat.userData.emissionGain = gains;
  mat.userData.albedoMap = albedoTex;     // (for fur-shells.js)
  return mat;
}
