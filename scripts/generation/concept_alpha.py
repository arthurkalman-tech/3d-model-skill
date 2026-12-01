"""Cut a concept image (subject on a plain black background) into an RGBA image for image-to-3D.

Why: with an alpha channel, the image-to-3D port uses the alpha directly and never runs its background-removal
model (RMBG-2.0, licensed CC BY-NC 4.0). It also checks the concept before minutes of 3D: a background that is not
plain, or a subject cut by the frame, stops here.

    python concept_alpha.py concept.png concept-rgba.png [--sheet check.png] [--holes none|all|3,7]

Exit code 0 when the image passes, 2 when a check fails (the reason is printed). Needs numpy, Pillow and scipy (all
three are in the image-to-3D environment).

How: the background is the dark region connected to the image border, where pixels are darker than `--low` and their
neighbourhood is almost all exact zeros (a generated black background is ~99 % zeros; a shadowed part of the subject
is dark too, but only ~30 % zeros, so it stays opaque). The alpha ramps from 0 to 1 between `--low` and `--high` in a
thin band around the background, so the edge stays soft.

Interior pockets of the same pure black are either see-through holes (the eyes and mouth of a mask) or deep shadows
(between two leaves, under a jaw). Their pixels do not tell which: on the test concepts, eye holes and shadow
pockets had the same size, 100 % zeros and the same rim. So they stay opaque by default, and the check sheet numbers
them in magenta: look, then rerun with `--holes 7,8` (or `all`). Against the background-removal model, on three
concepts: 0.97 to 0.997 overlap (IoU) once the eye holes were chosen.
"""
import argparse
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def cut(rgb, low, high, holes='none'):
    m = rgb.max(-1).astype(np.float32)
    # the background's own level: a generated black is exact zeros, an edited one is 1 or 2 (image edits add a little
    # noise; with exact zeros required, an edited concept failed as "100 % subject")
    edge = np.concatenate([m[:4].ravel(), m[-4:].ravel(), m[:, :4].ravel(), m[:, -4:].ravel()])
    floor_ = float(np.percentile(edge, 95))
    zeros = ndimage.uniform_filter((m <= floor_).astype(np.float32), size=9)
    dark = (m < low) & (zeros > 0.8)
    lab, n = ndimage.label(dark)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist()) - {0}
    bg = np.isin(lab, list(border))
    sizes = ndimage.sum(dark, lab, range(1, n + 1))
    pockets = [k + 1 for k in range(n) if k + 1 not in border and sizes[k] >= 0.0003 * m.size]
    chosen = pockets if holes == 'all' else [] if holes in (None, '', 'none') else \
        [p for p in pockets if p in {int(x) for x in holes.split(',')}]
    if chosen:
        bg |= np.isin(lab, chosen)
    band = ndimage.binary_dilation(bg, iterations=5) & ~bg
    alpha = np.ones(m.shape, np.float32)
    alpha[bg] = 0
    alpha[band] = np.clip((m[band] - low) / (high - low), 0, 1)
    # drop specks: keep foreground components larger than 0.5 % of the largest one
    fg = alpha > 0.5
    lab2, n2 = ndimage.label(fg)
    info = {'components': 0, 'specks_removed': 0, 'pockets': pockets, 'holes': chosen, 'labels': lab}
    if n2 == 0:
        return alpha, info
    s2 = ndimage.sum(fg, lab2, range(1, n2 + 1))
    big = s2 >= 0.005 * s2.max()
    # drop strays too: a small piece floating away from the subject (a salamander's tail tip drawn detached, 30 px
    # off the body) would become a floating blob in 3D. Small: under 5 % of the largest piece; away: more than 2 % of
    # the image's side from it (a lantern's chain links touch or nearly touch their lantern, and stay)
    main_ = lab2 == 1 + int(np.argmax(s2))
    dist = ndimage.distance_transform_edt(~main_)
    strays = 0
    for k in np.flatnonzero(big):
        if s2[k] < 0.05 * s2.max() and dist[lab2 == k + 1].min() > 0.02 * max(m.shape):
            big[k] = False
            strays += 1
    keep = np.isin(lab2, 1 + np.flatnonzero(big))
    alpha[~ndimage.binary_dilation(keep, iterations=4)] = 0
    info.update(components=int(big.sum()), specks_removed=int(n2 - big.sum() - strays), strays_removed=strays)
    return alpha, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('dst')
    ap.add_argument('--low', type=float, default=6)
    ap.add_argument('--high', type=float, default=28)
    ap.add_argument('--holes', default='none', help="interior pure-black pockets to cut: none, all, or numbers 3,7")
    ap.add_argument('--sheet', help='a check image: the source with numbered pockets, and the cut subject on grey')
    a = ap.parse_args()

    rgb = np.asarray(Image.open(a.src).convert('RGB'))
    h, w = rgb.shape[:2]
    m = rgb.max(-1)
    edge = np.concatenate([m[:4].ravel(), m[-4:].ravel(), m[:, :4].ravel(), m[:, -4:].ravel()])
    fails = []
    if np.percentile(edge, 95) > a.low:
        fails.append(f'background is not plain black at the border (95th percentile {np.percentile(edge, 95):.0f} > {a.low:.0f})')

    alpha, info = cut(rgb, a.low, a.high, a.holes)
    opaque = alpha > 0.5
    share = opaque.mean()
    ring = np.zeros_like(opaque)
    ring[:6] = ring[-6:] = True
    ring[:, :6] = ring[:, -6:] = True
    touches = (opaque & ring).sum()
    if touches > 0.002 * h * w:
        fails.append(f'the subject touches the frame ({touches} px in the outer 6 px): it is cut, regenerate with more margin')
    if share < 0.05:
        fails.append(f'the subject covers only {share:.1%} of the image')
    if share > 0.85:
        fails.append(f'the subject covers {share:.1%} of the image: the background was probably not separated')
    if info['components'] > 6:
        fails.append(f'{info["components"]} separate pieces: the background may hold other objects')

    Image.fromarray(np.dstack([rgb, (alpha * 255 + 0.5).astype(np.uint8)]), 'RGBA').save(a.dst)
    if a.sheet:
        left = Image.fromarray(rgb.copy())
        d = ImageDraw.Draw(left)
        lab = info['labels']
        for p in info['pockets']:
            edge_p = (lab == p) & ~ndimage.binary_erosion(lab == p, iterations=2)
            arr = np.asarray(left).copy()
            arr[edge_p] = (255, 0, 255)
            left = Image.fromarray(arr)
            d = ImageDraw.Draw(left)
            ys, xs = np.nonzero(lab == p)
            d.text((int(xs.max()) + 6, int(ys.mean()) - 6), str(p), fill=(255, 0, 255))
        grey = np.full_like(rgb, 128)
        comp = (rgb * alpha[..., None] + grey * (1 - alpha[..., None])).astype(np.uint8)
        Image.fromarray(np.concatenate([np.asarray(left), comp], 1)).save(a.sheet)
    print(f'ALPHA subject {share:.1%} of the image, {info["components"]} piece(s), '
          f'{info["specks_removed"]} speck(s) and {info.get("strays_removed", 0)} stray piece(s) removed; interior pure-black pockets {info["pockets"]}, cut as holes {info["holes"]}')
    for f in fails:
        print('FAIL', f)
    sys.exit(2 if fails else 0)


if __name__ == '__main__':
    main()
