#!/usr/bin/env python3
"""Approximate flash check on a clip: flashes per second, whole picture and per tile.

    python3 scripts/flash_check.py clip.mov [more clips] [--limit 3] [--grid 3] [--json out.json]

Needs ffmpeg and ffprobe on the PATH; standard library only (Python 3.8+).

A flash is counted the way WCAG 2.x describes a general flash: a pair of opposing changes in
relative luminance of 10 % or more of the maximum, where the darker state is below 0.80. The clip
FAILS when any one-second window holds more than `--limit` flashes (3 by default), on the whole
picture or on any tile of a 3 x 3 grid. The tiles matter: on a dark scene, the average of the
whole picture sees nothing while one region strobes.

It also reports isolated black frames (a single black frame between two lit ones is usually a
NaN spread by bloom, or a dropped render).

This is a screening tool for your own renders. It is an approximation, not a certification of
photosensitive-epilepsy safety: it ignores the red-flash rule and the exact area thresholds.
"""
import json
import subprocess
import sys


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.decode('utf-8', 'replace').strip() or cmd[0] + ' failed')
    return proc.stdout


def frame_rate(path):
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=avg_frame_rate,r_frame_rate',
               '-of', 'json', path])
    st = json.loads(out)['streams'][0]
    rate = st.get('avg_frame_rate') or '0/0'
    if rate in ('0/0', '0'):
        rate = st.get('r_frame_rate', '30/1')
    num, _, den = rate.partition('/')
    return float(num) / float(den or 1)


def relative_luminance(code):
    """Grey code value (0-255, display-referred) to linear relative luminance, sRGB curve."""
    c = code / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminances(path, grid):
    raw = run(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'scale={grid}:{grid}:flags=area:out_range=pc,format=gray',
               '-f', 'rawvideo', '-'])
    cells = grid * grid
    frames = len(raw) // cells
    table = [relative_luminance(v) for v in range(256)]
    tiles = [[table[raw[i * cells + k]] for i in range(frames)] for k in range(cells)]
    whole = [sum(t[i] for t in tiles) / cells for i in range(frames)]
    return whole, tiles


def transitions(lum, step=0.1):
    """Luminance swings of at least `step` between successive extremes.

    Returns [(frame, from_value, to_value), ...]: `frame` is where the swing reached `step` (the
    moment it becomes visible), the two values are the extremes it joins.
    """
    if not lum:
        return []
    values, frames = [], []
    lo = hi = cur = lum[0]
    direction = 0
    for i, v in enumerate(lum[1:], 1):
        if direction == 0:
            lo, hi = min(lo, v), max(hi, v)
            if v - lo >= step:
                values.append(lo)
                frames.append(i)
                direction, cur = 1, v
            elif hi - v >= step:
                values.append(hi)
                frames.append(i)
                direction, cur = -1, v
        elif direction == 1:
            if v > cur:
                cur = v
            elif cur - v >= step:
                values.append(cur)
                frames.append(i)
                direction, cur = -1, v
        else:
            if v < cur:
                cur = v
            elif v - cur >= step:
                values.append(cur)
                frames.append(i)
                direction, cur = 1, v
    values.append(cur)
    return [(frames[k], values[k], values[k + 1]) for k in range(len(frames))]


def flashes(lum, fps):
    """(worst count of flashes in any one-second window, frame where that window starts, total)."""
    times = [f for f, a, b in transitions(lum) if min(a, b) < 0.8]
    worst, at = 0, 0
    j = 0
    for i, t in enumerate(times):
        while j < len(times) and times[j] - t < fps:
            j += 1
        count = (j - i) // 2            # two opposing swings make one flash
        if count > worst:
            worst, at = count, t
    return worst, at, len(times) // 2


def check(path, limit=3, grid=3):
    fps = frame_rate(path)
    whole, tiles = luminances(path, grid)
    w_worst, w_at, w_total = flashes(whole, fps)
    per_tile = [flashes(t, fps) for t in tiles]
    k = max(range(len(per_tile)), key=lambda i: (per_tile[i][0], per_tile[i][2]))
    t_worst, t_at, t_total = per_tile[k]
    black = [round(i / fps, 3) for i in range(1, len(whole) - 1)
             if whole[i] < 1e-4 and whole[i - 1] > 2e-3 and whole[i + 1] > 2e-3]
    failed = w_worst > limit or t_worst > limit
    return {
        'file': path, 'fps': round(fps, 3), 'frames': len(whole), 'limit': limit,
        'whole': {'worst_per_second': w_worst, 'at_s': round(w_at / fps, 2), 'total': w_total},
        'worst_tile': {'row': k // grid, 'column': k % grid, 'worst_per_second': t_worst, 'at_s': round(t_at / fps, 2), 'total': t_total},
        'isolated_black_frames_s': black,
        'mean_luminance': round(sum(whole) / max(1, len(whole)), 4),
        'verdict': 'FAIL' if failed else 'ok',
    }


def show(r):
    w, t = r['whole'], r['worst_tile']
    print(f'{r["verdict"]:4} {r["file"]}: whole picture {w["worst_per_second"]} flash(es)/s at worst (near {w["at_s"]} s, {w["total"]} in all); '
          f'worst tile row {t["row"]} column {t["column"]}: {t["worst_per_second"]}/s (near {t["at_s"]} s, {t["total"]} in all); '
          f'limit {r["limit"]}/s; mean luminance {r["mean_luminance"]}')
    if r['isolated_black_frames_s']:
        print(f'     isolated black frame(s) at {r["isolated_black_frames_s"][:10]} s')


if __name__ == '__main__':
    args = sys.argv[1:]
    opts = {'--limit': 3, '--grid': 3, '--json': None}
    files = []
    n = 0
    while n < len(args):
        if args[n] in opts and n + 1 < len(args):
            opts[args[n]] = args[n + 1] if args[n] == '--json' else int(args[n + 1])
            n += 1
        else:
            files.append(args[n])
        n += 1
    if not files:
        sys.exit(__doc__)
    reports = [check(f, opts['--limit'], opts['--grid']) for f in files]
    for rep in reports:
        show(rep)
    if opts['--json']:
        with open(opts['--json'], 'w') as fh:
            json.dump(reports, fh, indent=1)
    sys.exit(1 if any(rep['verdict'] == 'FAIL' for rep in reports) else 0)
