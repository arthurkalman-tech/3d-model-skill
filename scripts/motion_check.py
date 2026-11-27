#!/usr/bin/env python3
"""Motion checks on a rendered or captured clip: jitter, calm frames, frozen spans.

    python3 scripts/motion_check.py clip.mov [more clips] [--whole] [--start S] [--duration D] [--json out.json]

Needs ffmpeg and ffprobe on the PATH; standard library only (Python 3.8+).

1. Back-and-forth ratio (jitter). On a central 320x180 crop at full resolution (the picture is
   first brought to 1920 px wide), in grey: d[n] is the mean absolute difference between frames
   n and n+1, d2[n] between n and n+2, and ratio[n] = (d[n] + d[n+1]) / 2 / d2[n]. Smooth motion
   gives about 0.5; above 0.9 the picture comes back on itself from one frame to the next, which
   the eye reads as a bug, not as life. `--whole` measures the whole picture scaled down to 320 px
   instead (overall movement, without the shimmer of fine detail).
   Verdict: JITTER when 5 % or more of the moving frames are above 0.9, or 30 in a row are.
   The median is printed too (0.65 or less on clean footage), but film grain and fields of
   points push it up on their own: it informs, it does not decide.
2. Calm frames. On the central 60 % of the width, scaled to 480 px: the share of frames whose
   change is under 0.4 x the median change. A subject that never stops has a few percent; a
   blocking pass with held poses has most of its frames there. Compare with a reference measured
   by this same script. A good figure does not prove good acting.
3. Frozen spans: one second or more where almost nothing changes and the picture is not black.

Numbers find the place to look; then look at 30 consecutive frames there, at full rate.
"""
import json
import subprocess
import sys

CROP_W, CROP_H = 320, 180
STILL = 0.5          # grey levels: below this the crop is considered immobile
FROZEN = 0.12        # grey levels on the 480 px view
BLACK = 6.0          # mean grey level under which a frozen picture is simply black


def run(cmd):
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.decode('utf-8', 'replace').strip() or cmd[0] + ' failed')
    return proc.stdout


def probe(path):
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,avg_frame_rate,r_frame_rate',
               '-of', 'json', path])
    st = json.loads(out)['streams'][0]
    rate = st.get('avg_frame_rate') or st.get('r_frame_rate') or '30/1'
    if rate in ('0/0', '0'):
        rate = st.get('r_frame_rate', '30/1')
    num, _, den = rate.partition('/')
    return int(st['width']), int(st['height']), float(num) / float(den or 1)


def window(start, duration):
    args = []
    if start is not None:
        args += ['-ss', str(start)]
    if duration is not None:
        args += ['-t', str(duration)]
    return args


def stream(path, graph, start, duration, frame_bytes):
    """Yields the frames of a grey rawvideo stream one at a time (a long clip never sits in memory)."""
    cmd = ['ffmpeg', '-v', 'error', *window(start, duration), '-i', path, '-filter_complex', graph,
           '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    while True:
        frame = proc.stdout.read(frame_bytes)
        if len(frame) < frame_bytes:
            break
        yield frame
    err = proc.stderr.read().decode('utf-8', 'replace').strip()
    if proc.wait() != 0:
        raise SystemExit(err or 'ffmpeg failed')


def differences(path, prep, size, lag2, start, duration):
    """Per-frame mean |f[n] - f[n+1]| and, when lag2, mean |f[n] - f[n+2]| (ffmpeg does the pixel work)."""
    if lag2:
        graph = (f'[0:v]{prep},setpts=N,split=4[a1][a2][b][c];'
                 '[b]trim=start_frame=1,setpts=PTS-STARTPTS[b1];[c]trim=start_frame=2,setpts=PTS-STARTPTS[c2];'
                 '[a1][b1]blend=all_mode=difference:shortest=1[d1];[a2][c2]blend=all_mode=difference:shortest=1[d2];'
                 '[d1][d2]vstack=shortest=1')
    else:
        graph = (f'[0:v]{prep},setpts=N,split[a][b];[b]trim=start_frame=1,setpts=PTS-STARTPTS[b1];'
                 '[a][b1]blend=all_mode=difference:shortest=1')
    n = size[0] * size[1]
    d1, d2 = [], []
    for frame in stream(path, graph, start, duration, 2 * n if lag2 else n):
        d1.append(sum(frame[:n]) / n)
        if lag2:
            d2.append(sum(frame[n:]) / n)
    return d1, d2


def median(values):
    s = sorted(values)
    return s[len(s) // 2] if s else 0.0


def measure(path, whole=False, start=None, duration=None):
    width, height, fps = probe(path)
    if whole:
        h = max(2, round(CROP_W * height / width / 2) * 2)
        prep, size = f'scale={CROP_W}:{h}:flags=area:out_range=pc,format=gray', (CROP_W, h)
    else:
        prep, size = f'scale=1920:-2:flags=area:out_range=pc,crop={CROP_W}:{CROP_H},format=gray', (CROP_W, CROP_H)
    d, d2 = differences(path, prep, size, True, start, duration)
    result = {'file': path, 'fps': round(fps, 3), 'frames': len(d) + 2 if d else 0, 'view': 'whole' if whole else 'centre crop'}

    ratios, flagged, run_len, longest = [], [], 0, 0
    for i in range(len(d) - 1):
        move = (d[i] + d[i + 1]) / 2
        if d2[i] < STILL:
            if move < 2 * STILL:          # nothing moves: not counted
                run_len = 0
                continue
            x = 9.99                       # moves and returns exactly: the purest jitter
        else:
            x = move / d2[i]
        ratios.append(x)
        if x > 0.9:
            flagged.append(i)
            run_len += 1
            longest = max(longest, run_len)
        else:
            run_len = 0
    if ratios:
        share = 100.0 * len(flagged) / len(ratios)
        per_second = {}
        for i in flagged:
            per_second[int(i / fps)] = per_second.get(int(i / fps), 0) + 1
        worst = sorted(per_second.items(), key=lambda kv: -kv[1])[:5]
        offset = float(start or 0)
        result['jitter'] = {
            'moving_frames': len(ratios), 'median_ratio': round(median(ratios), 3), 'percent_above_0_9': round(share, 1),
            'longest_run': longest, 'verdict': 'JITTER' if share >= 5 or longest >= 30 else 'ok',
            'median_note': 'above 0.65: grain or real shimmer, look closer' if median(ratios) > 0.65 else 'ok',
            'worst_seconds': [{'t': round(sec + offset, 1), 'frames': cnt} for sec, cnt in worst if cnt >= max(2, fps * 0.2)],
        }
    else:
        result['jitter'] = {'moving_frames': 0, 'verdict': 'no moving frame in the measured view'}

    view_h = max(2, round(480 * height / (width * 0.6) / 2) * 2)
    overall, _ = differences(path, f'crop=iw*0.6:ih:iw*0.2:0,scale=480:{view_h}:flags=area:out_range=pc,format=gray',
                             (480, view_h), False, start, duration)
    luma = [f[0] for f in stream(path, '[0:v]scale=1:1:flags=area:out_range=pc,format=gray', start, duration, 1)]
    if overall:
        med = median(overall)
        mean = sum(overall) / len(overall)
        spread = (sum((v - mean) ** 2 for v in overall) / len(overall)) ** 0.5
        p95 = sorted(overall)[min(len(overall) - 1, int(0.95 * len(overall)))]
        result['calm'] = ({'note': 'static clip: the median change is almost zero'} if med < 0.02 else
                          {'percent_calm_frames': round(100.0 * sum(v < 0.4 * med for v in overall) / len(overall), 1),
                           'p95_over_median': round(p95 / med, 2), 'variation': round(spread / mean, 2)})
        need = max(2, int(round(fps)) - 1)      # one second of frames has fps - 1 differences
        spans, begin = [], None
        for i, v in enumerate(overall + [1e9]):
            quiet = v < FROZEN and (luma[i] if i < len(luma) else 0) > BLACK
            if quiet and begin is None:
                begin = i
            elif not quiet and begin is not None:
                if i - begin >= need:
                    spans.append([round(begin / fps + float(start or 0), 2), round(i / fps + float(start or 0), 2)])
                begin = None
        result['frozen_spans_s'] = spans
    return result


def show(r):
    print(f'{r["file"]}: {r["frames"]} frames at {r["fps"]} fps, {r["view"]}')
    j = r['jitter']
    if j.get('moving_frames'):
        print(f'  jitter: {j["verdict"]} - {j["percent_above_0_9"]} % of {j["moving_frames"]} moving frames above 0.9, '
              f'longest run {j["longest_run"]}, median ratio {j["median_ratio"]} ({j["median_note"]})')
        for w in j['worst_seconds']:
            print(f'    look at {w["t"]} s: {w["frames"]} frames above 0.9 in that second')
    else:
        print(f'  jitter: {j["verdict"]}')
    c = r.get('calm')
    if c and 'note' in c:
        print('  calm: ' + c['note'])
    elif c:
        print(f'  calm frames: {c["percent_calm_frames"]} % (change under 0.4 x median); p95/median {c["p95_over_median"]}, '
              f'variation {c["variation"]}')
    spans = r.get('frozen_spans_s') or []
    print('  frozen: ' + (', '.join(f'{a}-{b} s' for a, b in spans[:8]) if spans else 'nothing frozen'))


if __name__ == '__main__':
    args = sys.argv[1:]
    opts = {'--start': None, '--duration': None, '--json': None}
    files, whole_view = [], False
    k = 0
    while k < len(args):
        if args[k] == '--whole':
            whole_view = True
        elif args[k] in opts and k + 1 < len(args):
            opts[args[k]] = args[k + 1]
            k += 1
        else:
            files.append(args[k])
        k += 1
    if not files:
        sys.exit(__doc__)
    reports = [measure(f, whole_view, opts['--start'], opts['--duration']) for f in files]
    for rep in reports:
        show(rep)
    if opts['--json']:
        with open(opts['--json'], 'w') as fh:
            json.dump(reports, fh, indent=1)
