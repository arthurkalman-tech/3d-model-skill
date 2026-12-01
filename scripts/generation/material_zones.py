"""Split a generated model's texture into material zones, from a short material plan.

    python material_zones.py model.glb plan.json out_dir/

A generated texture says WHERE each material is, not what it is (an obsidian came out as silver plastic, a bronze
washed out). The plan names the materials (2 to 5) with a rough colour each, as they look in the chosen concept; this
script finds each one in the texture and writes one mask per zone, in the model's UV space. The materials themselves
are then built from the zones' parameters, in Blender (`blender_hero_lookdev.py --plan`) and in the engine, with the
same numbers.

plan.json:

    {"zones": [
      {"name": "obsidian", "hint": [0.05, 0.05, 0.06], "look": "obsidian"},
      {"name": "gold",     "hint": [0.80, 0.55, 0.20], "look": "gold", "metal": 1},
      {"name": "core",     "hint": [1.00, 0.70, 0.25], "look": "emission", "fixed": true}
    ]}

- `pick`: [[x, y], ...] pixels of the concept image where the zone is (one to five, on its typical shade, not on a
  highlight): the zone's colour is read there. Preferred to `hint`.
- `hint`: the zone's colour in the concept, sRGB 0-1 as a colour picker gives it (eyeballed values came out too dark:
  a helmet's copper hint matched its leather in the texture). Hints are starting points: the
  centres move to the texture's real colours (k-means), unless `"fixed": true`: the centre is then snapped once to
  the texture's colours of the hint's hue and kept there (a small saturated zone, such as glowing dots, otherwise
  drifts towards its pale neighbours and swallows them).
- `metal`: 0 or 1 when the zone is clearly metal or not. Used only when the texture's metal map is informative
  (two clear groups); on the test models it was on a bust, and uniform (all metal) on a mask.
- `look`: the material preset; see `references/generation.md`. Other keys are passed through to the material.
- `spots`: {"contrast": 0.12, "sigma": 5, "min_value": 0.5, "grow": 3, "source": "albedo" | "cavity"}: small details
  standing out from their surroundings by `contrast` (value minus its blur over `sigma` texels): glowing dots, studs,
  rivets. `"source": "cavity"` looks for bumps in the baked cavity map instead of bright dots in the texture. They override the
  colour zones.
- `paint`: the zone is not in the texture (a glowing core the image-to-3D model rendered dark): it is painted from a
  view instead, by `blender_paint_zone.py`, and skipped here.
- `where`: where the zone is, in the coordinates of the zone board's front tile (0-1 from its top-left corner):
  `{"box": [u0, v0, u1, v1]}`, `{"boxes": [[...], [...]]}` or `{"at": [u, v], "radius": r}`. Texels outside pay a penalty growing with their
  distance (`strength`, default 200: 5 % of the tile outside costs as much as 10 colour units). Simpler: a box read
  on the concept image itself, in its pixels: `{"concept_box": [x0, y0, x1, y1]}` or `{"concept_boxes": [...]}` (needs
  the projection's `concept-xy.npy`, made by `first_render.py material`); `"own": true` also keeps the other zones
  out of those boxes (straps against brass of a close tan). The tile boxes need `position.png`
  from `blender_bake_surface.py`. On a creature head, colour alone put the white muzzle with the bone antlers and
  part of the antlers with the moss; a box above the ears for the antlers settled it.
- `snap_chroma` (default 0.25): the hint snaps to texels of the same hue with at least this share of its chroma.
  Raise it (0.7) for a small saturated zone among pale ones of a close hue (cyan glowing dots on teal-tinted
  nacre: at 0.25 the dots' zone took half the fish).
- `"emission": "concept"` (with `pick` or `hint`): the glow's colour and strength are the concept's own, in linear
  light (`emission_gain`, default 1, scales it); given by hand, `[r, g, b, strength]` renders above 1 as white.
- `match_on` (top level): the zone the hero still's exposure is matched on (`--match`), when the focal material is
  a minority of the picture (a face in a black hood came out dull, the hood's median having set the light).
- `lightness_weight` (top level, default 0.35): how much lightness counts against hue and chroma.
- `softness` (top level, default 2.5): how soft the masks' borders are (a higher value blends close zones).
- `no_projection` (top level, boxes in the concept's pixels): parts left to the model's own texture by the projection
  (`first_render.py material` passes them to `blender_concept_camera.py --exclude-boxes`): parts the image-to-3D
  model rebuilt elsewhere than the concept. Here they are recoloured to the concept's colours, zone by zone.
- `"fill": true`: holes inside the zone's patches join it (a glowing dot's white centre has no hue: by colour alone,
  the dots came out as hollow rings).

Writes `zone-<name>.png` (8-bit masks, soft at the borders), `zone-id.png` (one colour per zone, for the board),
`albedo.png` and `mr.png` (the textures extracted from the GLB), and `zones.json` (the plan plus each zone's share of
the texture and its final colour). Needs numpy, Pillow and scipy.
"""
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

PALETTE = [(230, 60, 60), (60, 200, 90), (70, 120, 255), (250, 200, 40), (200, 70, 220), (40, 210, 220),
           (255, 140, 30), (150, 150, 150)]


def glb_textures(path):
    data = open(path, 'rb').read()
    total = struct.unpack('<I', data[8:12])[0]
    off, js, binc = 12, None, None
    while off < total:
        ln, typ = struct.unpack('<II', data[off:off + 8])
        chunk = data[off + 8:off + 8 + ln]
        if typ == 0x4E4F534A:
            js = json.loads(chunk)
        else:
            binc = chunk
        off += 8 + ln

    def image(tex_index):
        src = js['textures'][tex_index]['source']
        bv = js['bufferViews'][js['images'][src]['bufferView']]
        o = bv.get('byteOffset', 0)
        return Image.open(io.BytesIO(binc[o:o + bv['byteLength']]))
    pbr = js['materials'][0].get('pbrMetallicRoughness', {})
    albedo = image(pbr['baseColorTexture']['index'])
    mr = image(pbr['metallicRoughnessTexture']['index']) if 'metallicRoughnessTexture' in pbr else None
    return albedo, mr


def srgb_to_lab(rgb):
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def lab_to_srgb(lab):
    fy = (lab[..., 0] + 16) / 116
    f = np.stack([fy + lab[..., 1] / 500, fy, fy - lab[..., 2] / 200], -1)
    xyz = np.where(f > 0.206893, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.95047, 1.0, 1.08883])
    m = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    c = np.clip(xyz @ m.T, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def recolour_unprojected(out, proj, gen_albedo, ids, zones, w, h):
    """The parts left to the model's own texture (the plan's `no_projection`, a diving helmet's portholes rebuilt
    elsewhere than the concept's) put in the concept's colours, zone by zone: the mapping from the generated texture
    to the projected one (a shift of the Lab median) is learnt on the texels the concept saw, and applied where it did not.
    Unrecoloured, the model's pale orange copper sat in a band across the concept's deep copper. Reads the
    projection as written (`albedo-proj-raw.png`, kept on the first run) and rewrites `albedo-proj.png`."""
    raw = os.path.join(out, 'albedo-proj-raw.png')
    if not os.path.exists(raw):
        Image.open(proj).save(raw)
    A = np.asarray(Image.open(raw).convert('RGB').resize((w, h), Image.BILINEAR), np.float32) / 255
    G = np.asarray(gen_albedo.convert('RGB').resize((w, h), Image.BILINEAR), np.float32) / 255
    XY = np.load(os.path.join(out, 'concept-xy.npy'))
    Wt = XY[(np.arange(h) * XY.shape[0] // h)[:, None], (np.arange(w) * XY.shape[1] // w)[None, :], 2]
    la, lg = srgb_to_lab(A), srgb_to_lab(G)
    res = la.copy()
    for k, z in enumerate(zones):
        zk = ids == k
        seen, un = zk & (Wt > 0.8), zk & (Wt < 0.99) & (A.max(-1) > 0)
        if seen.sum() < 500 or not un.any():
            continue
        # (a shift of the mean only: with the spread matched too, a helmet's copper went from 0.49 to 0.13, its seen
        # copper being a smooth dome in the generated texture, the porthole band's shade then doubled)
        t = lg[un] - np.median(lg[seen], 0) + np.median(la[seen], 0)
        res[un] = la[un] + (1 - Wt[un])[:, None] * (t - lg[un])     # (the generated share replaced by its recolour)
        print(f'RECOLOURED {z["name"]}: {un.mean():.1%} of the texture, from the {seen.sum()} texels the concept saw',
              flush=True)
    Image.fromarray((lab_to_srgb(res) * 255 + 0.5).astype(np.uint8)).save(proj)


def main():
    glb, plan_path, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    plan = json.load(open(plan_path))
    for f in os.listdir(out):                     # (zones of an earlier plan would be exported with the new ones)
        if f.startswith('zone-') and f.endswith('.png'):
            os.remove(os.path.join(out, f))
    # `"pick": [[x, y], ...]`: the zone's colour read on the concept at these pixels (a 7 x 7 median each), instead of
    # an eyeballed hint (eyeballed, a helmet's copper came out as dark as its leather, and the leather took the copper)
    cpath = plan.get('concept')
    for z in plan['zones']:
        if z.get('pick'):
            if not cpath or not os.path.exists(cpath):
                sys.exit(f'zone {z["name"]} has "pick": the plan needs "concept": <the concept image> (first_render.py '
                         'material sets it)')
            cim = np.asarray(Image.open(cpath).convert('RGB')).astype(np.float32) / 255
            cols = [np.median(cim[max(int(y) - 3, 0):int(y) + 4, max(int(x) - 3, 0):int(x) + 4].reshape(-1, 3), 0)
                    for x, y in z['pick']]
            z['hint'] = [round(float(v), 3) for v in np.median(np.array(cols), 0)]
            print(f'PICK {z["name"]}: hint {z["hint"]} from {len(cols)} concept pixel(s)', flush=True)
            for (x, y), c in zip(z['pick'], cols):
                if np.abs(c - np.array(z['hint'])).max() > 0.25:
                    print(f'  WARN pick {x},{y} of {z["name"]} reads {np.round(c, 2).tolist()}, far from the others '
                          '(a highlight, a shadow, another material?)', flush=True)
    zones = [z for z in plan['zones'] if not z.get('paint') and not z.get('spots')]   # painted: blender_paint_zone.py
    spot_zones = [z for z in plan['zones'] if z.get('spots')]
    albedo, mr = glb_textures(glb)
    # the concept projected onto the model (blender_concept_camera.py --project): sharper and truer on the faces the
    # concept saw; same UVs, so the zones found in it fit the model's texture as well
    proj = os.path.join(out, 'albedo-proj.png')
    gen_albedo = None
    if os.path.exists(proj):
        gen_albedo = albedo
        albedo = Image.open(proj)
        if mr is not None and mr.size != albedo.size:
            mr = mr.resize(albedo.size, Image.BILINEAR)
    albedo.convert('RGB').save(os.path.join(out, 'albedo.png'))
    rgb = np.asarray(albedo.convert('RGB')).astype(np.float32) / 255
    h, w = rgb.shape[:2]
    # lightness weighs less than hue and chroma: a generated texture carries baked light (a near-black glossy
    # surface comes out in dark and light greys), while the hue is what tells gold from obsidian. With plain Lab,
    # the light greys took the gold zone and the gold took the next one.
    lw = float(plan.get('lightness_weight', 0.35))
    if 'lightness_weight' not in plan:
        # two zones without colour that differ only in lightness (white porcelain and black hair): lightness must
        # count, or the porcelain's grey shading went to the hair (a samurai's face came out black once the concept
        # was projected over all of it)
        hl = [srgb_to_lab(np.array(z['hint'], np.float32)) for z in plan['zones'] if 'hint' in z]
        if any(np.hypot(*a[1:]) < 12 and np.hypot(*b[1:]) < 12 and abs(a[0] - b[0]) > 35
               for i, a in enumerate(hl) for b in hl[i + 1:]):
            lw = 0.9
            print('LIGHTNESS weight 0.9: two zones without colour differ only in lightness', flush=True)
    LW = np.array([lw, 1.5, 1.5], np.float32)
    lab_px = srgb_to_lab(rgb)
    if gen_albedo is not None and plan.get('zones_lightness', 'generated') == 'generated':
        # the lightness from the generated texture, the hue and chroma from the projected concept: the concept
        # carries its own light and shade (a samurai's white porcelain went grey on its shaded side, and the black
        # hair zone took it), the generated texture is nearly unlit; shade changes lightness far more than hue
        g = np.asarray(gen_albedo.convert('RGB').resize((w, h), Image.BILINEAR)).astype(np.float32) / 255
        lab_px[..., 0] = srgb_to_lab(g)[..., 0]
    feats = [lab_px * LW]
    metal_w = 0.0
    if mr is not None:
        mr.convert('RGB').save(os.path.join(out, 'mr.png'))
        metal = np.asarray(mr.convert('RGB'))[..., 2].astype(np.float32) / 255
        lo, hi = (metal < 0.2).mean(), (metal > 0.8).mean()
        if lo > 0.1 and hi > 0.1:                 # two clear groups: the metal map carries information
            metal_w = 40.0
    if metal_w:
        feats.append((metal * metal_w)[..., None])
    X = np.concatenate(feats, -1).reshape(-1, len(feats) + 2 if metal_w else 3)

    def hint_feat(z):
        lab = srgb_to_lab(np.array(z['hint'], np.float32)) * LW
        if metal_w:
            return np.append(lab, z.get('metal', 0.5) * metal_w)
        return lab
    C = np.stack([hint_feat(z) for z in zones]).astype(np.float32)
    fixed = np.array([bool(z.get('fixed')) for z in zones])
    # zones that say where they are: a penalty growing with the distance outside their region, in the coordinates of
    # the zone board's front tile (0-1 from its top-left corner), from the baked position map
    pen = np.zeros((h * w, len(zones)), np.float32)
    pos_path, box_path = os.path.join(out, 'position.png'), os.path.join(out, 'bbox.json')
    tile_where = [z for z in zones if z.get('where') and not any(k.startswith('concept_') for k in z['where'])]
    if any(z.get('where') and any(k.startswith('concept_') for k in z['where']) for z in zones):
        # a box read on the concept image itself (pixels of the 1024 concept), through the projection's map of where
        # each texel sits in the concept (concept-xy.npy, from blender_concept_camera.py --project): no board needed
        # first. Texels the concept did not see are placed by where they project too.
        xyp = os.path.join(out, 'concept-xy.npy')
        if not os.path.exists(xyp):
            sys.exit('a zone has "where": {"concept_box": ...}: project the concept first (blender_concept_camera.py '
                     '--project, done by first_render.py material)')
        XY = np.load(xyp)
        if XY.shape[:2] != (h, w):
            yi = (np.arange(h) * XY.shape[0] // h)[:, None]
            xi = (np.arange(w) * XY.shape[1] // w)[None, :]
            XY = XY[yi, xi]
        cs = json.load(open(os.path.join(out, 'camera.json')))['concept_size'] if os.path.exists(os.path.join(out, 'camera.json')) else [1024, 1024]
        cu, cv = XY[..., 0].ravel() * cs[0], XY[..., 1].ravel() * cs[1]
        for k, z in enumerate(zones):
            wh = z.get('where') or {}
            boxes = wh.get('concept_boxes', [wh['concept_box']] if 'concept_box' in wh else [])
            if not boxes:
                continue
            d = np.full(cu.shape, np.inf)
            for x0, y0, x1, y1 in boxes:
                d = np.minimum(d, np.hypot(np.maximum(np.maximum(x0 - cu, cu - x1), 0),
                                           np.maximum(np.maximum(y0 - cv, cv - y1), 0)))
            # (in concept pixels, default strength 1000: 2 % of a 1024 image outside costs as much as 20 colour units.
            # At 200, a helmet's glass took the leather straps 20 pixels beside the portholes' boxes)
            pen[:, k] = (d / max(cs) * float(wh.get('strength', 1000))) ** 2
            if wh.get('own'):
                # `"own": true`: inside its boxes the zone also wins over the others of a close colour (a helmet's
                # leather straps against its brass: both tan, by colour the brass took the straps)
                inside = d == 0
                for j in range(len(zones)):
                    if j != k:
                        pen[inside, j] += float(wh.get('own_cost', 900))
    if tile_where:
        if not (os.path.exists(pos_path) and os.path.exists(box_path)):
            sys.exit('a zone has "where": bake position.png first (blender_bake_surface.py model.glb ' + out + ')')
        bb = json.load(open(box_path))
        lo, hi = np.array(bb['lo']), np.array(bb['hi'])
        pim = Image.open(pos_path).convert('RGB')
        if pim.size != (w, h):
            pim = pim.resize((w, h), Image.NEAREST)        # (the projected albedo can be larger than the bakes)
        P = lo + np.asarray(pim).reshape(-1, 3) / 255.0 * (hi - lo)
        Cc, S = (lo + hi) / 2, 2.1 * np.linalg.norm(hi - lo) / 2
        tu, tv = (P[:, 0] - Cc[0]) / S + 0.5, 0.5 - (P[:, 2] - Cc[2]) / S
        for k, z in enumerate(zones):
            wh = z.get('where')
            if not wh or z not in tile_where:
                continue
            if 'box' in wh or 'boxes' in wh:
                d = np.full(tu.shape, np.inf)
                for u0, v0, u1, v1 in wh.get('boxes', [wh.get('box')]):
                    d = np.minimum(d, np.hypot(np.maximum(np.maximum(u0 - tu, tu - u1), 0),
                                               np.maximum(np.maximum(v0 - tv, tv - v1), 0)))
            else:
                d = np.maximum(np.hypot(tu - wh['at'][0], tv - wh['at'][1]) - wh.get('radius', 0.05), 0)
            pen[:, k] = (d * float(wh.get('strength', 200))) ** 2
    # (after the regions) snap coloured hints onto the texture's own colours of the same hue: a generated texture is duller than the
    # concept (a jade handle came out dark grey-green), and a saturated hint then lost to a neutral neighbour (the
    # bell's jade took 0 % of the texture). Texels within 25 degrees of the hint's hue, with some chroma, give the
    # zone its starting centre when they are at least 0.1 % of the texture.
    lab_all = lab_px.reshape(-1, 3)
    chroma = np.hypot(lab_all[:, 1], lab_all[:, 2])
    hue = np.degrees(np.arctan2(lab_all[:, 2], lab_all[:, 1]))
    for k, z in enumerate(zones):
        if 'hint' not in z:
            continue
        hl = srgb_to_lab(np.array(z['hint'], np.float32))
        hc = float(np.hypot(hl[1], hl[2]))
        if hc < 15:
            continue
        hh = float(np.degrees(np.arctan2(hl[2], hl[1])))
        dh = np.abs((hue - hh + 180) % 360 - 180)
        cand = (dh < 25) & (chroma > max(6.0, float(z.get('snap_chroma', 0.25)) * hc))
        if z.get('where'):
            cand &= pen[:, k] == 0          # (inside the zone's region only: a crown's gold had snapped onto olive moss)
        if cand.mean() >= 0.001:
            C[k] = X[cand].mean(0)
            z['snapped'] = round(float(cand.mean()), 4)
    rng = np.random.default_rng(0)
    valid = np.flatnonzero(rgb.reshape(-1, 3).max(1) > 0)           # (exact black: texels outside the UV islands)
    pick = rng.choice(valid, size=min(len(valid), 250000), replace=False)
    sample, spen = X[pick], pen[pick]
    for _ in range(15):
        d = ((sample[:, None, :] - C[None]) ** 2).sum(-1) + spen
        lab = d.argmin(1)
        for k in range(len(zones)):
            if not fixed[k] and (lab == k).sum() > 50:
                C[k] = sample[lab == k].mean(0)
    d = ((X[:, None, :] - C[None]) ** 2).sum(-1) + pen
    # (6 let a dull jade zone bleed over 56 % of a bronze bell, 13 % on average: the masks must be near 0 or 1
    # except at real borders; 2.5 kept the earlier models' zones as they were)
    sigma = float(plan.get('softness', 2.5))
    p = np.exp(-(d - d.min(1, keepdims=True)) / (2 * sigma ** 2))
    p /= p.sum(1, keepdims=True)
    P = p.reshape(h, w, len(zones))
    # `"fill": true`: holes inside the zone's patches join it (a glowing dot's white centre has no hue: by colour,
    # the dots came out as hollow rings)
    for k, z in enumerate(zones):
        if z.get('fill'):
            from scipy import ndimage as _ndf
            core = P[..., k] > 0.5
            # closed first (a ring broken by one texel was not a hole: half the fish's dots stayed rings), and only
            # small holes (a dot's centre), never a large region that the zone happens to encircle
            closed = _ndf.binary_closing(core, iterations=2) | core
            holes = _ndf.binary_fill_holes(closed) & ~core
            hl, hn = _ndf.label(holes)
            if hn:
                hs = _ndf.sum(holes, hl, range(1, hn + 1))
                holes = np.isin(hl, 1 + np.flatnonzero(hs <= 0.002 * h * w))
            filled = holes
            if filled.any():
                P[filled] = 0
                P[filled, k] = 1
    ids = P.argmax(-1)
    if plan.get('no_projection') and gen_albedo is not None and os.path.exists(os.path.join(out, 'concept-xy.npy')):
        recolour_unprojected(out, proj, gen_albedo, ids, zones, w, h)
    idimg = np.zeros((h, w, 3), np.uint8)
    report = []
    for k, z in enumerate(zones):
        Image.fromarray((P[..., k] * 255 + 0.5).astype(np.uint8), 'L').save(os.path.join(out, f'zone-{z["name"]}.png'))
        idimg[ids == k] = PALETTE[k % len(PALETTE)]
        members = rgb.reshape(-1, 3)[ids.ravel() == k]
        colour = members.mean(0).round(3).tolist() if len(members) else z['hint']
        report.append(dict(z, share=round(float((ids == k).mean()), 4), texture_colour=colour,
                           id_colour=PALETTE[k % len(PALETTE)]))
        print(f'ZONE {z["name"]:<12} {(ids == k).mean():6.1%} of the texture, texture colour {colour}', flush=True)
    # spot zones: small details brighter than their surroundings (glowing dots, studs, rivets), found by local
    # contrast in the albedo's value, not by colour (a deep-sea fish's pale glowing dots had the same pastel hues as
    # its iridescent scales: by colour, the "spots" zone took the whole head). They override the colour zones.
    from scipy import ndimage as _nd
    V = rgb.max(-1)
    for j, z in enumerate(spot_zones):
        sp = z['spots']
        src = V
        if sp.get('source') == 'cavity':
            # bumps sculpted by the image-to-3D model: peaks of the baked cavity (Pointiness) map
            cp = os.path.join(out, 'cavity.png')
            if not os.path.exists(cp):
                sys.exit('a spots zone uses the cavity: bake it first (blender_bake_surface.py)')
            src = np.asarray(Image.open(cp).convert('L')).astype(np.float32) / 255
            if src.shape != V.shape:
                src = np.asarray(Image.open(cp).convert('L').resize((V.shape[1], V.shape[0]))).astype(np.float32) / 255
        hp = src - _nd.gaussian_filter(src, float(sp.get('sigma', 5)))
        c0 = float(sp.get('contrast', 0.12))
        m = np.clip((hp - c0) / (0.5 * c0), 0, 1)
        if sp.get('min_value'):
            m *= src > float(sp['min_value'])
        m = _nd.binary_opening(m > 0.5, iterations=1).astype(np.float32) * m
        if sp.get('grow'):
            # the texture's dots can be smaller than the bumps the model sculpted under them: widen them, softly
            g = int(sp['grow'])
            core = _nd.binary_dilation(m > 0.5, iterations=g)
            m = np.maximum(m, _nd.gaussian_filter(core.astype(np.float32), g / 2) * core)
        k = len(zones) + j
        Image.fromarray((m * 255 + 0.5).astype(np.uint8), 'L').save(os.path.join(out, f'zone-{z["name"]}.png'))
        for i2, z2 in enumerate(zones):
            p2 = np.asarray(Image.open(os.path.join(out, f'zone-{z2["name"]}.png'))).astype(np.float32) / 255
            Image.fromarray(((p2 * (1 - m)) * 255 + 0.5).astype(np.uint8), 'L').save(os.path.join(out, f'zone-{z2["name"]}.png'))
        idimg[m > 0.5] = PALETTE[k % len(PALETTE)]
        report.append(dict(z, share=round(float((m > 0.5).mean()), 4), id_colour=PALETTE[k % len(PALETTE)]))
        print(f'ZONE {z["name"]:<12} {(m > 0.5).mean():6.1%} of the texture (spots, by local contrast)', flush=True)
    Image.fromarray(idimg).save(os.path.join(out, 'zone-id.png'))
    # `"emission": "concept"`: the glow's colour and strength read on the concept (its picked or hinted colour, in
    # linear light), so that the glow renders at the concept's own value: the renderers do not scale emission with
    # the exposure, and the Standard view clips above 1 (a strength of 6 turned a salamander's orange embers white)
    for z in report:
        if z.get('emission') == 'concept':
            c = np.array(z['hint'], np.float64)
            c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
            m = float(c.max()) or 1.0
            z['emission'] = [round(float(x / m), 4) for x in c] + [round(m * float(z.get('emission_gain', 1.0)), 4)]
            print(f'EMISSION {z["name"]}: {z["emission"]} (from the concept)', flush=True)
    json.dump({'zones': report, 'metal_map_used': bool(metal_w), 'size': [w, h], 'match_on': plan.get('match_on')},
              open(os.path.join(out, 'zones.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
