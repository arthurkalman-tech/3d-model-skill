#!/usr/bin/env python3
"""Review images for the gates: side-by-sides, contact sheets, consecutive frames, 4:4:4 clips.

    python3 scripts/review_sheets.py pair LEFT RIGHT OUT.png [--height 1080] [--crop WxH+X+Y] [--crop-right WxH+X+Y] [--time S] [--time-right S]
    python3 scripts/review_sheets.py sheet VIDEO OUT.png [--fps 6] [--cols 8] [--width 320] [--start S] [--duration D]
    python3 scripts/review_sheets.py consecutive VIDEO OUT.png --start S [--frames 30] [--cols 6] [--width 480]
    python3 scripts/review_sheets.py prores INPUT OUT.mov [--fps 60]

Needs ffmpeg and ffprobe on the PATH; standard library only (Python 3.8+).

- pair         two stills (or one frame of two videos) side by side at the same height. With
               `--crop`, the same region of each at 100 %: the honest comparison with a reference.
               `--crop-right` when the reference is framed differently.
- sheet        a contact sheet at N frames per second: how a shot renews itself over time. Six
               per second or more for studying motion; one every two seconds shows nothing.
- consecutive  30 frames in a row at the clip's own rate: the only sheet that shows jitter,
               interpenetration and frozen parts. Sub-sampled sheets hide all three.
- prores       a ProRes 4444 clip from a video or a numbered image sequence (`frame-%04d.png`).

Everything is written without chroma subsampling (RGB PNG, 4:4:4 ProRes). A saturated colour on
black, thin red lines for instance, smears in ordinary 4:2:0 H.264 or JPEG, and the model then
gets blamed for a softness that the file format added.
"""
import json
import math
import subprocess
import sys


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.decode('utf-8', 'replace').strip() or cmd[0] + ' failed')
    return proc.stdout


def probe(path):
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
               'stream=width,height,avg_frame_rate,r_frame_rate:format=duration', '-of', 'json', path])
    info = json.loads(out)
    st = info['streams'][0]
    rate = st.get('avg_frame_rate') or '0/0'
    if rate in ('0/0', '0'):
        rate = st.get('r_frame_rate', '25/1')
    num, _, den = rate.partition('/')
    try:
        duration = float(info.get('format', {}).get('duration', 0) or 0)
    except ValueError:
        duration = 0.0
    return int(st['width']), int(st['height']), float(num) / float(den or 1), duration


def options(args, spec):
    opts = dict(spec)
    rest = []
    i = 0
    while i < len(args):
        if args[i] in opts and i + 1 < len(args):
            opts[args[i]] = args[i + 1]
            i += 1
        else:
            rest.append(args[i])
        i += 1
    return opts, rest


def crop_filter(text):
    size, _, offset = text.partition('+')
    w, h = size.lower().split('x')
    x, _, y = offset.partition('+')
    return f'crop={int(w)}:{int(h)}:{int(x or 0)}:{int(y or 0)}'


def pair(args):
    opts, rest = options(args, {'--height': '1080', '--crop': None, '--crop-right': None, '--time': None, '--time-right': None})
    if len(rest) != 3:
        raise SystemExit('pair LEFT RIGHT OUT.png')
    left, right, out = rest
    height = int(opts['--height'])
    chains = []
    for index, crop in ((0, opts['--crop']), (1, opts['--crop-right'] or opts['--crop'])):
        steps = ([crop_filter(crop)] if crop else []) + [f'scale=-2:{height}:flags=lanczos', 'setsar=1', 'format=gbrp']
        chains.append(f'[{index}:v]' + ','.join(steps) + f'[v{index}]')
    graph = ';'.join(chains) + ';[v0][v1]hstack=inputs=2'
    cmd = ['ffmpeg', '-v', 'error', '-y']
    for path, t in ((left, opts['--time']), (right, opts['--time-right'] or opts['--time'])):
        cmd += (['-ss', str(t)] if t else []) + ['-i', path]
    run(cmd + ['-filter_complex', graph, '-frames:v', '1', '-update', '1', out])
    print('wrote', out)


def sheet(args):
    opts, rest = options(args, {'--fps': '6', '--cols': '8', '--width': '320', '--start': None, '--duration': None})
    if len(rest) != 2:
        raise SystemExit('sheet VIDEO OUT.png')
    video, out = rest
    _, _, _, total = probe(video)
    start = float(opts['--start'] or 0)
    duration = float(opts['--duration']) if opts['--duration'] else max(0.0, total - start)
    fps, cols = float(opts['--fps']), int(opts['--cols'])
    count = max(1, int(math.floor(duration * fps + 1e-6)))
    rows = int(math.ceil(count / cols))
    cmd = ['ffmpeg', '-v', 'error', '-y'] + (['-ss', str(start)] if start else []) + ['-t', str(duration), '-i', video,
           '-vf', f'fps={fps},scale={int(opts["--width"])}:-2:flags=area,format=gbrp,tile={cols}x{rows}',
           '-frames:v', '1', '-update', '1', out]
    run(cmd)
    print(f'wrote {out}: {count} frames at {fps:g} per second, {cols} x {rows}')


def consecutive(args):
    opts, rest = options(args, {'--start': '0', '--frames': '30', '--cols': '6', '--width': '480'})
    if len(rest) != 2:
        raise SystemExit('consecutive VIDEO OUT.png --start S')
    video, out = rest
    frames, cols = int(opts['--frames']), int(opts['--cols'])
    rows = int(math.ceil(frames / cols))
    run(['ffmpeg', '-v', 'error', '-y', '-ss', str(opts['--start']), '-i', video, '-frames:v', str(frames),
         '-vf', f'scale={int(opts["--width"])}:-2:flags=area,format=gbrp,tile={cols}x{rows}', '-update', '1', out])
    print(f'wrote {out}: {frames} consecutive frames from {opts["--start"]} s, {cols} x {rows}')


def prores(args):
    opts, rest = options(args, {'--fps': '60'})
    if len(rest) != 2:
        raise SystemExit('prores INPUT OUT.mov')
    source, out = rest
    cmd = ['ffmpeg', '-v', 'error', '-y']
    if '%' in source:
        cmd += ['-framerate', str(opts['--fps'])]
    cmd += ['-i', source, '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuv444p10le', '-an', out]
    run(cmd)
    print('wrote', out)


COMMANDS = {'pair': pair, 'sheet': sheet, 'consecutive': consecutive, 'prores': prores}

if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    COMMANDS[sys.argv[1]](sys.argv[2:])
