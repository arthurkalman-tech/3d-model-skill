"""Generate the concept images of a brief (directions x seeds), check each one for image-to-3D, and build the sheet.

    python3 concept_sheet.py brief.json out_dir/ --flux <flux env dir> --trellis-python <python with scipy>

`brief.json`:

    {"name": "lantern", "title": "Reliquary lantern",
     "suffix": "<framing suffix, optional>",
     "seeds": [7, 21],
     "directions": [{"key": "A", "label": "Porcelain cage", "prompt": "<one rich design sentence>"}, ...]}

For each direction, one image generation process (the model loads once for all seeds), run under both memory
guards. Each image is then cut to RGBA by `concept_alpha.py`; an image that fails its checks is marked on the sheet
(red label) and should not go to image-to-3D. Writes `<key>-s<seed>.png`, `<key>-s<seed>-rgba.png`, `sheet.png`
and `concepts.json` (prompt, seed, time, check result per image). Images already present are kept (rerun to resume).
"""
import argparse
import json
import os
import subprocess
import sys
import time

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SUFFIX = (', single isolated object, centered, three-quarter front view, the whole object fully visible with a wide '
          'empty margin around it, plain pure black background, dramatic studio lighting, highly detailed sculpture, '
          'sharp focus, product render')


def font(size):
    for f in ('/System/Library/Fonts/Supplemental/Arial.ttf', '/System/Library/Fonts/Helvetica.ttc'):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('brief')
    ap.add_argument('out')
    ap.add_argument('--flux', required=True, help='folder with .venv (mflux) and hf/ (weights cache)')
    ap.add_argument('--trellis-python', required=True, help='a python with numpy, Pillow and scipy')
    ap.add_argument('--mlx-limit', default='16')
    ap.add_argument('--min-free', default='6')
    ap.add_argument('--size', type=int, default=1024)
    ap.add_argument('--quantize', default='8', help='8 (measured), or 4 on a 16-32 GB machine')
    ap.add_argument('--one-seed-per-run', action='store_true',
                    help='one process per image: lower peak memory (8.6 GB instead of 11.8 GB at 1024, 8-bit)')
    a = ap.parse_args()

    b = json.load(open(a.brief))
    os.makedirs(a.out, exist_ok=True)
    seeds = b.get('seeds', [7, 21])
    suffix = b.get('suffix', SUFFIX)
    py = os.path.join(a.flux, '.venv', 'bin', 'python')
    env = dict(os.environ, HF_HOME=os.path.join(a.flux, 'hf'), HF_HUB_OFFLINE='1')
    record = []
    for d in b['directions']:
        outs = [os.path.join(a.out, f'{d["key"]}-s{s}.png') for s in seeds]
        todo_all = [s for s, o in zip(seeds, outs) if not os.path.exists(o)]
        took = None
        for todo in ([[x] for x in todo_all] if a.one_seed_per_run else [todo_all] if todo_all else []):
            t0 = time.time()
            log = os.path.join(a.out, f'{d["key"]}.log')
            # mflux names the files <stem>_seed_<seed>.png when several seeds are given
            tmp = os.path.join(a.out, f'{d["key"]}-tmp.png')
            cmd = [os.path.join(HERE, 'system_guard.sh'), a.min_free, log, '--', py, os.path.join(HERE, 'mlx_guard.py'),
                   a.mlx_limit, 'mflux-generate-flux2', '--model', 'flux2-klein-4b', '-q', a.quantize,
                   '--prompt', d['prompt'] + suffix, '--width', str(a.size), '--height', str(a.size),
                   '--seed', *[str(s) for s in todo], '--output', tmp]
            r = subprocess.run(cmd, env=env)
            took = round(time.time() - t0, 1)
            for s in todo:
                for cand in (os.path.join(a.out, f'{d["key"]}-tmp_seed_{s}.png'), tmp):
                    if os.path.exists(cand):
                        os.replace(cand, os.path.join(a.out, f'{d["key"]}-s{s}.png'))
                        break
            if r.returncode != 0:
                print(f'STOP direction {d["key"]}: generation exit {r.returncode}, see {log}', flush=True)
                sys.exit(r.returncode)
        for s, o in zip(seeds, outs):
            if not os.path.exists(o):
                print(f'MISSING {o}', flush=True)
                continue
            rgba = o[:-4] + '-rgba.png'
            c = subprocess.run([a.trellis_python, os.path.join(HERE, 'concept_alpha.py'), o, rgba,
                                '--sheet', o[:-4] + '-alpha.png'], capture_output=True, text=True)
            record.append({'key': d['key'], 'label': d['label'], 'seed': s, 'prompt': d['prompt'] + suffix,
                           'image': os.path.basename(o), 'rgba': os.path.basename(rgba), 'seconds': took,
                           'ok': c.returncode == 0, 'check': c.stdout.strip()})
            print(d['key'], s, 'OK' if c.returncode == 0 else 'CHECK FAILED', c.stdout.strip().replace('\n', ' | '),
                  flush=True)
    json.dump({'name': b['name'], 'title': b.get('title', b['name']), 'images': record},
              open(os.path.join(a.out, 'concepts.json'), 'w'), indent=1, ensure_ascii=False)

    # the sheet: one column per direction, one row per seed, 512 px tiles, labels under each tile
    keys = [d['key'] for d in b['directions']]
    labels = {d['key']: d['label'] for d in b['directions']}
    T, L = 512, 54
    sheet = Image.new('RGB', (T * len(keys), (T + L) * len(seeds) + 70), (18, 18, 18))
    dr = ImageDraw.Draw(sheet)
    dr.text((16, 18), b.get('title', b['name']), fill=(235, 235, 235), font=font(32))
    for i, k in enumerate(keys):
        for j, s in enumerate(seeds):
            rec = next((r for r in record if r['key'] == k and r['seed'] == s), None)
            x, y = i * T, 70 + j * (T + L)
            if rec:
                sheet.paste(Image.open(os.path.join(a.out, rec['image'])).convert('RGB').resize((T, T)), (x, y))
            col = (235, 235, 235) if rec and rec['ok'] else (255, 90, 90)
            tag = f'{k} - {labels[k]} - seed {s}' + ('' if rec and rec['ok'] else '  (check failed)')
            dr.text((x + 12, y + T + 12), tag, fill=col, font=font(24))
    sheet.save(os.path.join(a.out, 'sheet.png'))
    print('SHEET', os.path.join(a.out, 'sheet.png'), flush=True)


if __name__ == '__main__':
    main()
