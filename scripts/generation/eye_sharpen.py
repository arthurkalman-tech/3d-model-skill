"""A sharp texture for one eye of a concept: a crop around it, an image edit that only sharpens it, the concept's own
colours put back.

    python3 eye_sharpen.py concept.png out_dir/ --centre 534 456 --half 39 --describe "a reptile's amber eye" \
        --flux <flux env dir> [--seed 21] [--mlx-limit 16] [--min-free 6]

The concept's eye is some 40 pixels wide: a texture cropped from it reads blurred on screen. The crop (centre +- half,
in the concept's pixels) is scaled to 1024 and edited ("keep this image exactly, only make it sharper"), with the
eye described as it is: left to itself the edit grew a white sclera on a wolf and a brown iris on a fish. The edit's
detail is then laid on the crop's own blurred colours, in Lab (the edit drifts the colours; the concept's are the
ones asked for). Writes `eye-<x>-<y>-crop.png`, `-edit.png`, `-final.png` in out_dir and prints `SHARP <final>`.
An edit already made with the same prompt and seed is reused.

`first_render.py material` runs it for each eye when the plan's `"eyes"` carries `"sharpen": "<the eye described>"`
(see blender_eyes.py); about 15 s per eye, under both memory guards. Needs numpy, Pillow and scipy (the image-to-3D
environment's python).
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPT = ('keep this image exactly, only make it sharper and more detailed: {d}, exactly the same colours, same '
          'shape, same position, same framing, crisp detail, wet glossy surface')
M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
WHITE = np.array([0.95047, 1, 1.08883])


def lab(a):
    a = a / 255.0
    c = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    xyz = c @ M.T / WHITE
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def rgb(L):
    fy = (L[..., 0] + 16) / 116
    f = np.stack([fy + L[..., 1] / 500, fy, fy - L[..., 2] / 200], -1)
    xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * WHITE
    c = np.clip(xyz @ np.linalg.inv(M).T, 0, 1)
    s = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return (np.clip(s, 0, 1) * 255 + 0.5).astype(np.uint8)


def transfer(edit, crop, sigma=12, detail=(1.0, 0.6, 0.6)):
    """The edit's detail (minus its own blur) on the crop's blurred colours."""
    src, ref = lab(edit.astype(float)), lab(crop.astype(float))
    lo_s = np.stack([ndimage.gaussian_filter(src[..., k], sigma) for k in range(3)], -1)
    lo_r = np.stack([ndimage.gaussian_filter(ref[..., k], sigma) for k in range(3)], -1)
    return rgb(lo_r + (src - lo_s) * np.array(detail))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('concept')
    ap.add_argument('out')
    ap.add_argument('--centre', type=float, nargs=2, required=True)
    ap.add_argument('--half', type=float, required=True)
    ap.add_argument('--describe', required=True, help="the eye as the concept shows it: species, iris, pupil, lids")
    ap.add_argument('--flux', required=True, help='folder with .venv (mflux) and hf/ (weights cache)')
    ap.add_argument('--seed', type=int, default=21)
    ap.add_argument('--mlx-limit', default='16')
    ap.add_argument('--min-free', default='6')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cx, cy = a.centre
    stem = os.path.join(a.out, f'eye-{int(round(cx))}-{int(round(cy))}')
    im = Image.open(a.concept).convert('RGB')
    box = (cx - a.half, cy - a.half, cx + a.half, cy + a.half)
    crop = im.crop(tuple(int(round(v)) for v in box)).resize((1024, 1024), Image.BICUBIC)
    crop.save(stem + '-crop.png')
    prompt = PROMPT.format(d=a.describe)
    key = {'prompt': prompt, 'seed': a.seed, 'box': box}
    keyf = stem + '-edit.json'
    if not (os.path.exists(stem + '-edit.png') and os.path.exists(keyf) and json.load(open(keyf)) == json.loads(json.dumps(key))):
        env = dict(os.environ, HF_HOME=os.path.join(a.flux, 'hf'), HF_HUB_OFFLINE='1')
        cmd = [os.path.join(HERE, 'system_guard.sh'), a.min_free, stem + '.log', '--',
               os.path.join(a.flux, '.venv', 'bin', 'python'), os.path.join(HERE, 'mlx_guard.py'), a.mlx_limit,
               'mflux-generate-flux2-edit', '--model', 'flux2-klein-4b', '-q', '8', '--image-paths', stem + '-crop.png',
               '--prompt', prompt, '--width', '1024', '--height', '1024', '--seed', str(a.seed),
               '--output', stem + '-edit.png']
        r = subprocess.run(cmd, env=env)
        if r.returncode != 0 or not os.path.exists(stem + '-edit.png'):
            sys.exit(f'STOP: the eye edit failed (exit {r.returncode}); see {stem}.log')
        json.dump(key, open(keyf, 'w'))
    edit = np.asarray(Image.open(stem + '-edit.png').convert('RGB').resize((1024, 1024), Image.BICUBIC))
    Image.fromarray(transfer(edit, np.asarray(crop))).save(stem + '-final.png')
    print('SHARP', stem + '-final.png', flush=True)


if __name__ == '__main__':
    main()
