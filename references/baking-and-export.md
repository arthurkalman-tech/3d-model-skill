# Baking high to low, and exporting glTF

Verified on Blender 4.5 LTS. Code blocks marked *tested* were run headless on that version.

## Contents

- Do you need to bake at all?
- Before the bake
- The low-poly and its UVs
- Which maps
- Bake settings
- Extra masks through emission
- Checking a bake
- Exporting glTF
- Camera, lights and axes
- Verifying the file
- Weight and compression

## Do you need to bake at all?

Baking exists to keep the look of a dense model on a light one. Measure before assuming you need
it. In the project, a 663 000-triangle mask rendered in 5.1 ms per frame at 1080p with its full
material (one Apple-silicon laptop, three.js r187, whole engine included). Triangles were not the
problem; fill rate was (see `performance.md`).

Bake when:

- the relief you want (ornament, pores, engraving) would take millions of triangles;
- you want maps that drive a layered material (occlusion, curvature, thickness, masks);
- the asset must be small to download.

Skip it for a prop that fits the budget as modelled.

## Before the bake

- **Bake in the pose and space you export.** Place everything as it will be exported, then bake.
  An object-space normal map then plugs straight into the engine.
- **Moving parts are separate objects**, each baked against its own high-poly, in the rest pose.
- **Keep the high-poly details as separate objects** in the bake file (the mass, the ornaments).
  You will want to bake masks that tell them apart.
- **Apply scale** on both models. Run `scripts/blender_inventory.py`: unapplied scale, non-manifold
  edges and missing UVs each break a bake in their own way.
- **Hide everything else from render.** Other objects occlude and get hit by rays. In a test made
  for this skill, a nearby object printed a dark blob into the AO map, and with an unlimited ray
  distance it was baked into the normal map of a model a metre away.

## The low-poly and its UVs

For a rigid hero object, a decimated copy of the fused mass is enough; a hand-made retopology is
for meshes that deform.

```python
# from the project's bake script (Blender 4.5): decimate with symmetry, keep hard edges
decimate = low.modifiers.new('decimate', 'DECIMATE')
decimate.ratio = min(1.0, target_triangles / current_triangles)
decimate.use_symmetry, decimate.symmetry_axis = True, 'X'
# ...apply the modifier, then:
for poly in low.data.polygons:
    poly.use_smooth = True
low.data.set_sharp_from_angle(angle=math.radians(35))
```

- Do not decimate too far on glossy surfaces. At a ratio of 0.22 the shell became faceted and thin
  highlights broke into dashes; 0.6 held. Jagged low-poly edges also bring back visible "plates".
- One UV atlas for the parts that share maps. Smart UV Project is sufficient for a bake atlas:
  `bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0015)` followed by
  `bpy.ops.uv.pack_islands(margin=0.0015, rotate=True)`.
- UV islands must not overlap. `scripts/blender_bake_maps.py` prints the share of the atlas that
  the islands cover; a value above 100 % means overlap.

## Which maps

| Map | Bake type | Stored as | Drives |
|-----|-----------|-----------|--------|
| Normal | `NORMAL` | 16-bit PNG, non-colour | The relief |
| Ambient occlusion | `AO`, short distance | 8-bit, one channel | Cavity darkening, soot |
| Curvature | `EMIT` of Cycles' Pointiness | 8-bit, one channel, 0.5 = flat | Polished ridges, worn edges |
| Thickness | `EMIT` of an inside AO | 8-bit, one channel | Light through thin parts |
| Relief or panel masks | `EMIT` of a vertex attribute | 8-bit; IDs with nearest filtering | What glows, per-panel control |

**Tangent or object space for normals?** Tangent space is what a standard glTF material expects
and what deforming meshes need. Object space suits a rigid hero: no tangent basis to match, no
seams from it. The project used object space. The price: the engine must rotate the normal with
the object, and convert axes (a Blender vector (x, y, z) is (x, z, -y) in glTF).

**Pack channels.** One 8-bit texture can carry occlusion in red, a relief mask in green and an
edge fade in blue. Fewer textures, fewer samples per pixel.

**ID maps** (which panel is this texel in) must be baked with a margin of 0 and sampled with
nearest filtering and no mipmaps, or neighbouring IDs blend into values that mean something else.

## Bake settings

```bash
blender -b bake.blend --python scripts/blender_bake_maps.py -- \
    --high Mass,Ornaments --low LowMass --out maps/ --size 4096 --samples 64 \
    --extrusion 0.02 --margin 6 --ao-distance 0.08 --uv smart
```

The values the project settled on, for a head about two metres tall in scene units:

| Setting | Value | Scale it with |
|---------|-------|---------------|
| Samples | 64 | Noise in AO and thickness |
| Cage extrusion | 0.02 (about 1 % of the model) | Model size and relief height |
| Max ray distance | 0.045 (a little over twice the extrusion) | Extrusion |
| AO distance | 0.08 | Size of the hollows you want darkened |
| Margin | 6 px at 4096 | Texture size |
| Map size | 4096 | Closest shot; check texel size on screen |

- Extrusion too small: rays start under the high-poly and miss it (holes, flat patches).
- Max ray distance at 0 means unlimited: a ray that misses travels on and bakes whatever lies
  behind. Always set it.
- A short AO distance gives crevice occlusion for fine relief; the default gives large soft
  shadows from the whole model.

## Extra masks through emission

Anything you can compute per vertex or per shading point on the high-poly can be baked: give the
high-poly an emission material whose strength is that value, and bake `EMIT`.

```python
# tested on Blender 4.5 (Cycles)
import bpy


def emission_from(ob, build):
    """Give `ob` a material that emits the value produced by `build(node_tree)` (a socket)."""
    mat = bpy.data.materials.new('emit-' + ob.name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    emission = tree.nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (1, 1, 1, 1)
    tree.links.new(build(tree), emission.inputs['Strength'])
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    tree.links.new(emission.outputs[0], output.inputs[0])
    ob.data.materials.clear()
    ob.data.materials.append(mat)


def attribute(name):                      # a float vertex attribute you computed (mask, panel id, fade)
    def build(tree):
        node = tree.nodes.new('ShaderNodeAttribute')
        node.attribute_name = name
        return node.outputs['Fac']
    return build


def curvature(tree):                      # 0.5 is flat, above is convex
    return tree.nodes.new('ShaderNodeNewGeometry').outputs['Pointiness']


def thickness(distance):                  # 0 thin, 1 thick, measured inside the surface
    def build(tree):
        node = tree.nodes.new('ShaderNodeAmbientOcclusion')
        node.inside = True
        node.samples = 16
        node.inputs['Distance'].default_value = distance
        return node.outputs['AO']
    return build

# emission_from(high, curvature); then bpy.ops.object.bake(type='EMIT') with selected-to-active
```

Pointiness spans a narrow range around 0.5: normalise it after the bake (we mapped the 2nd to
98th percentiles around the median). Masks we baked this way: "this texel is on a raised ribbon",
"distance to the panel border" (to fade emission toward the edge), "panel number".

## Checking a bake

- Read the script's output: share of the atlas written against share covered by the islands. A
  written share well under the island share means rays missed.
- Open the maps. Look for holes, for ghost shapes from other objects, for seams.
- Put the low-poly with its maps next to the high-poly, same camera, grey material. The
  difference should be invisible at the hero framing and acceptable at the closest shot.
- In the engine, look at glossy highlights along low-poly edges: specular aliasing shows there
  first.

## Exporting glTF

```python
# tested on Blender 4.5: export the selection as GLB
bpy.ops.export_scene.gltf(
    filepath=path, export_format='GLB', use_selection=True,
    export_apply=True,            # modifiers applied
    export_yup=True,              # glTF is +Y up
    export_normals=True, export_texcoords=True,
    export_attributes=True,       # keeps custom attributes whose name starts with "_"
    export_materials='EXPORT', export_cameras=False, export_lights=False,
    export_animations=True)
```

- **Names are the contract.** Give every object and material a stable, meaningful name. The engine
  can then rebuild each hero material by name and find each moving part by name.
- If the engine rebuilds materials, export a plain material that only carries the name, and put
  the numbers both sides need (colours, strengths, roughness) in a JSON written by the same script.
- Custom per-vertex data: store it as a float attribute whose name starts with an underscore
  (`_MASK`). three.js r187's `GLTFLoader` lowercases custom names: read it as the geometry
  attribute `_mask`.
- Blender exports a material as double-sided unless "Backface Culling" is ticked on it. Tick it on
  closed meshes.
- Clear coat on the Principled BSDF exports as `KHR_materials_clearcoat`, which three.js reads.
- Export from the bake file, by script, in the same run as the bake. In the project, bakes landed
  in an output folder and were copied by hand into the folder the engine serves: a stale-asset
  trap. Let the script write to the served folder, and check the file's date or size in the engine.

## Camera, lights and axes

To reproduce a Blender still in the engine, export the camera and the lights as data.

```python
# tested on Blender 4.5
import math
from mathutils import Vector


def to_gltf(v):
    """Blender (x, y, z), Z up  ->  glTF and three.js (x, z, -y), Y up."""
    return [v.x, v.z, -v.y]


def camera_description(scene):
    cam = scene.camera
    world = cam.matrix_world
    forward = -(world.to_3x3() @ Vector((0, 0, 1)))
    up = world.to_3x3() @ Vector((0, 1, 0))
    aspect = scene.render.resolution_x / scene.render.resolution_y
    horizontal = 2 * math.atan(cam.data.sensor_width / 2 / cam.data.lens)   # landscape frame
    vertical = 2 * math.atan(math.tan(horizontal / 2) / aspect)
    return {'position': to_gltf(world.translation), 'target': to_gltf(world.translation + forward * 10),
            'up': to_gltf(up), 'fov': math.degrees(vertical)}                # three.js fov is vertical
```

For lights, export position, direction, colour, power and size, and expect to calibrate once.
Blender's watts and three.js intensities are different units. We matched one still by eye with a
single factor per light type, starting from "point intensity = power / 4 pi" and, for a rectangular
area light used as a reflection band, "radiance = power / (area x pi)". Treat those as starting
points.

## Verifying the file

```bash
python3 scripts/glb_inspect.py model.glb --max-tris 500000 --max-texture 4096
```

Check triangle count against the Blender inventory, the bounding box in metres, the attributes
(NORMAL, TEXCOORD_0, your custom ones), the materials and their maps, the extensions, and the
animations. Then load it in the engine and compare with the Blender still at the same framing.

## Weight and compression

Four 4K maps and a dense mesh add up: the mask's files weighed about 100 MB uncompressed. A 4096 x
4096 RGBA8 texture takes about 67 MB on the GPU, about 89 MB with mipmaps, and twice that at 16
bits per channel.

The project did not compress its assets, so nothing here is tested: mesh compression (Draco,
meshopt) and GPU texture compression (KTX2) reduce download and memory, each needs its decoder set
up on the loader, and lossy normal-map compression can damage glossy highlights. If you compress,
compare stills before and after. A dedicated glTF optimisation skill or tool is the right place
for that step.
