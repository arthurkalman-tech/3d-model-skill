/**
 * Parts that move, on a generated mesh that has none: regions that bend in the vertex shader (three.js r187, TSL).
 *
 *   import { flexRegions } from './flex.js';
 *   const flex = flexRegions(mesh, regions);     // once per material, before the first render
 *   flex.angle['leaf-left'].value = 0.12;        // radians, each frame
 *
 * An image-to-3D model fuses what should move (a leaf, a pendant, a jaw) into one surface, and its separate pieces
 * are hidden back layers: cutting leaves holes, opening the pieces shows scraps. Bending needs no cut. A region is a
 * polygon drawn on the zone board's front tile (0-1 from its top-left corner, the same coordinates as painted zones),
 * with a hinge point and a direction; every vertex inside turns around the hinge axis by `angle x w`, where w grows
 * from 0 at the hinge to 1 at `ramp` (tile units) along the direction, and fades over `soft` at the polygon's edge.
 * Nothing tears: the surface stretches a little at the hinge, invisible up to 10-15 degrees.
 *
 * regions: [{ name, polygon: [[u, v], ...], hinge: [u, v], dir: [du, dv] (towards the tip, in tile units),
 *             ramp: 0.08, soft: 0.02, axis: 'open' | 'swing' | [x, y, z], view: 'front' | 'side' }]
 *   view 'side': the polygon is drawn on the board's side tile (seen from +x, the face on the left), for a jaw;
 *   the hinge then sits at mid-width, on the axis between the two jaw joints.
 *   'open'  : the tip comes towards the viewer (a petal opening), axis = dir x view direction;
 *   'swing' : the region swings in the picture plane (a pendant), axis = the view direction.
 * Coordinates: the GLB is Y-up and faces +z; the tile is the board's orthographic front view of the bounding box.
 */
import * as THREE from 'three/webgpu';
import { positionLocal, normalLocal, texture, vec2, vec3, float, uniform, smoothstep, cos, sin, cross, dot, transformNormalToView } from 'three/tsl';

function maskTexture(polygon, soft, N = 1024) {
  const c = document.createElement('canvas');
  c.width = c.height = N;
  const g = c.getContext('2d');
  g.fillStyle = '#000';
  g.fillRect(0, 0, N, N);
  g.filter = `blur(${Math.max(0, soft * N)}px)`;
  g.fillStyle = '#fff';
  g.beginPath();
  polygon.forEach(([u, v], i) => (i ? g.lineTo(u * N, v * N) : g.moveTo(u * N, v * N)));
  g.closePath();
  g.fill();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.NoColorSpace;
  t.flipY = true;            // (canvas row 0 is the tile's top: v measured from the top, as on the board)
  return t;
}

export function flexRegions(mesh, regions, box = null) {
  // (`box`: the bounding box of the whole model in the meshes' local space, when the GLB came as several meshes
  // sharing one material: the board's tile is that of the whole model)
  mesh.geometry.computeBoundingBox();
  const bb = box ?? mesh.geometry.boundingBox;
  const C = bb.getCenter(new THREE.Vector3());
  const S = 2.1 * bb.getSize(new THREE.Vector3()).length() / 2;
  // tile coordinates of a local position, u right, v down (board convention); glTF y is up and the model faces +z.
  // 'front' looks along -z (u = x); 'side' is the board's side tile, seen from +x (u = -z: the face on the left)
  const TU = { front: positionLocal.x.sub(C.x).div(S).add(0.5), side: float(C.z).sub(positionLocal.z).div(S).add(0.5) };
  const tv = float(0.5).sub(positionLocal.y.sub(C.y).div(S));
  let pos = positionLocal, nrm = normalLocal;
  const angle = {};
  for (const r of regions) {
    const a = uniform(0);
    angle[r.name] = a;
    const tex = maskTexture(r.polygon, r.soft ?? 0.02);
    const side = r.view === 'side';
    const tu = side ? TU.side : TU.front;
    const inside = texture(tex, vec2(tu, float(1).sub(tv))).r;
    const d = new THREE.Vector2(...r.dir).normalize();
    const along = tu.sub(r.hinge[0]).mul(d.x).add(tv.sub(r.hinge[1]).mul(d.y));
    const w = inside.mul(smoothstep(0, r.ramp ?? 0.08, along));
    // hinge point and axis in local glTF coordinates (tile v grows downwards: y = -dv)
    const hinge = side ? vec3(C.x, (0.5 - r.hinge[1]) * S + C.y, C.z - (r.hinge[0] - 0.5) * S)
      : vec3((r.hinge[0] - 0.5) * S + C.x, (0.5 - r.hinge[1]) * S + C.y, C.z);
    const dir3 = side ? new THREE.Vector3(0, -d.y, -d.x) : new THREE.Vector3(d.x, -d.y, 0);
    const view = side ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(0, 0, 1);
    let k;
    if (Array.isArray(r.axis)) k = new THREE.Vector3(...r.axis).normalize();
    else if (r.axis === 'swing') k = view.clone();
    else k = dir3.clone().cross(view).normalize();   // 'open': the tip comes towards the view
    const K = vec3(k.x, k.y, k.z);
    const th = a.mul(w);
    const c = cos(th), s = sin(th);
    // Rodrigues rotation of the position around the hinge, and of the normal
    const rot = (v) => v.mul(c).add(cross(K, v).mul(s)).add(K.mul(dot(K, v)).mul(float(1).sub(c)));
    const dp = pos.sub(hinge);
    pos = hinge.add(rot(dp));
    nrm = rot(nrm);
  }
  const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  for (const m of mats) {
    m.positionNode = pos;
    // (the bent normal, computed per vertex: lighting follows the leaf that opens)
    m.normalNode = transformNormalToView(nrm).toVarying('v_flexNormal').normalize();
  }
  return { angle, normal: nrm };
}
