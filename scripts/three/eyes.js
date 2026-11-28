/**
 * The eyes of `eyes.json` (blender_eyes.py) in three.js r187 (WebGPU, TSL): the same domes as in Blender, the
 * concept's own eye as their texture, a wet cornea (clear coat 0.02), and a catchlight that follows the camera.
 *
 *   import { addEyes } from './eyes.js';
 *   const eyes = await addEyes({ root, dir });      // root: the GLB's scene (the eyes follow it), dir: its folder
 *
 * The catchlight: a small bright spot where the eye's normal is halfway between the view and a light just above the
 * camera (Blender places a card there; the engine has no such card in its environment map, so it is shaded).
 * Coordinates: eyes.json is in Blender's (x, y, z); the GLB's are (x, z, -y).
 */
import * as THREE from 'three/webgpu';
import { cameraPosition, dot, float, normalWorld, normalize, positionWorld, smoothstep, texture, uv, vec3 } from 'three/tsl';

const B2G = (v) => new THREE.Vector3(v[0], v[2], -v[1]);

function dome(e, rings = 23, segs = 64) {
  const pos = [], uvs = [], idx = [];
  for (let i = 0; i <= rings; i++) {
    const r = (1.15 * i) / rings;
    for (let j = 0; j < segs; j++) {
      const a = (2 * Math.PI * j) / segs, x = r * Math.cos(a), y = r * Math.sin(a);
      pos.push(x * e.rx, y * e.ry, e.bulge * (1 - Math.min(r, 1.15) ** 2 / 1.3225));
      uvs.push(x / 2.3 + 0.5, y / 2.3 + 0.5);
      if (i) {
        const a0 = (i - 1) * segs + j, a1 = (i - 1) * segs + ((j + 1) % segs), b0 = i * segs + j, b1 = i * segs + ((j + 1) % segs);
        idx.push(a0, b0, b1, a0, b1, a1);
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

export async function addEyes({ root, dir, glow = 0.25, catchlight = 3.0 }) {
  const res = await fetch(dir + 'eyes.json');
  if (!res.ok || !(res.headers.get('content-type') ?? '').includes('json')) return [];
  const { eyes } = await res.json();
  const loader = new THREE.TextureLoader();
  const out = [];
  for (const e of eyes) {
    const mat = new THREE.MeshPhysicalNodeMaterial();
    let col = vec3(...(e.iris ?? [0.4, 0.25, 0.05]));
    if (e.texture) {
      const t = await loader.loadAsync(dir + e.texture);
      t.colorSpace = THREE.SRGBColorSpace;
      col = texture(t, uv()).rgb;
    }
    mat.colorNode = col;
    mat.roughnessNode = float(0.5);
    mat.metalnessNode = float(0);
    mat.clearcoatNode = float(1);
    mat.clearcoatRoughnessNode = float(0.02);
    const V = normalize(cameraPosition.sub(positionWorld));
    const Ldir = normalize(V.add(vec3(0, 0.45, 0)));
    const Hh = normalize(V.add(Ldir));
    const spot = smoothstep(0.9965, 0.9992, dot(normalWorld, Hh));
    mat.emissiveNode = col.mul(glow).add(vec3(1).mul(spot).mul(catchlight));
    const m = new THREE.Mesh(dome(e), mat);
    const u = B2G(e.u), v = B2G(e.v), n = B2G(e.look);
    const M = new THREE.Matrix4().makeBasis(u, v, n);
    M.setPosition(B2G(e.centre));
    m.applyMatrix4(M);
    root.add(m);
    out.push(m);
  }
  return out;
}
