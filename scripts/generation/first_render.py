#!/usr/bin/env python3
"""From a written brief to a first render, one command per stage, stopping at the two gates where the user decides.

    python3 first_render.py new      WORK --brief brief.json           # concepts, then gate A (stops)
    python3 first_render.py choose   WORK B-s7 [--edit "the slit in cyan"] [--holes 3,4] [--seed 42]
                                                                        # cut, image to 3D, clay, then gate B (stops)
    python3 first_render.py material WORK [--plan plan.json] [--exposure -1.2] [--no-projection]
                                                                        # zones, eyes, painted zones, board, hero stills
    python3 first_render.py export   WORK --to ENGINE_DIR [--flex flex.json]   # what the three.js side loads
    python3 first_render.py status   WORK

The method stays in SKILL.md and `references/generation.md`; this program runs it, so that a request does not depend
on an agent reading thirteen files and chaining a dozen commands (fresh agents skipped steps). Each stage writes in
its own sub-folder of WORK, records what it did in `WORK/state.json` (dates, seeds, durations, choices) and can be
rerun alone. Nothing is downloaded: a missing tool stops the run and says what is missing.

Tools are found in `--tools tools.json` (default `~/.config/3d-model-skill/tools.json`):

    {"flux": "/path/flux2",            (folder with .venv and hf/, see generation.md)
     "trellis": "/path/trellis2",      (folder with .venv and weights/trellis2-mlx-8bit)
     "blender": "/Applications/Blender.app/Contents/MacOS/Blender",
     "mlx_limit_gb": 16, "min_free_gb": 6, "start_free_gb": 20}

Memory: every heavy run (image generation, image to 3D) goes through both guards, one at a time on the machine (a
lock folder `~/.cache/3d-model-skill/heavy.lock` names its owner), and only starts when `start_free_gb` is available.
Image to 3D retries with another seed when the export fails ("chart_ids must be non-negative", 2 runs in about 9).

brief.json is concept_sheet.py's (name, title, seeds, directions), plus optionally:
    "kind": "hard" | "organic"   (informative only)
    "plan": {...}                (the material plan, see material_zones.py), or give --plan at the material stage
"""
import argparse
import datetime
import json
import math
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
LOCK = os.path.expanduser('~/.cache/3d-model-skill/heavy.lock')


def now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def load_state(work):
    p = os.path.join(work, 'state.json')
    return json.load(open(p)) if os.path.exists(p) else {'log': []}


def save_state(work, st):
    json.dump(st, open(os.path.join(work, 'state.json'), 'w'), indent=1, ensure_ascii=False)


def note(st, stage, **kw):
    st['stage'] = stage
    st['log'].append(dict(stage=stage, at=now(), **kw))


def tools(path):
    t = json.load(open(os.path.expanduser(path)))
    for k in ('flux', 'trellis', 'blender'):
        if not os.path.exists(os.path.expanduser(t[k])):
            sys.exit(f'STOP: tool "{k}" not found at {t[k]} (install it as in references/generation.md; nothing is '
                     'downloaded by this program)')
    return t


def free_gb():
    out = subprocess.run(['vm_stat'], capture_output=True, text=True).stdout
    page = int(subprocess.run(['sysctl', '-n', 'hw.pagesize'], capture_output=True, text=True).stdout)
    tot = 0
    for line in out.splitlines():
        if line.startswith(('Pages free', 'Pages inactive', 'Pages speculative')):
            tot += int(line.split()[-1].strip('.'))
    return tot * page / 2 ** 30


class Heavy:
    """One heavy run at a time on the machine, and only with enough memory available."""

    def __init__(self, what, t):
        self.what, self.t = what, t

    def __enter__(self):
        os.makedirs(os.path.dirname(LOCK), exist_ok=True)
        try:
            os.mkdir(LOCK)
        except FileExistsError:
            owner = open(os.path.join(LOCK, 'owner')).read() if os.path.exists(os.path.join(LOCK, 'owner')) else '?'
            sys.exit(f'STOP: another heavy run holds {LOCK} ({owner}). Wait for it; remove the folder only if you '
                     'are sure no generation is running.')
        open(os.path.join(LOCK, 'owner'), 'w').write(f'{self.what}, pid {os.getpid()}, since {now()}')
        f = free_gb()
        if f < self.t.get('start_free_gb', 20):
            self.__exit__()
            sys.exit(f'STOP: {f:.0f} GB available, {self.t.get("start_free_gb", 20)} needed to start {self.what}. '
                     'Close heavy applications (browser, Blender) and rerun.')
        return self

    def __exit__(self, *a):
        shutil.rmtree(LOCK, ignore_errors=True)


def guarded(t, log, py, script_name, args, env=None):
    cmd = [os.path.join(HERE, 'system_guard.sh'), str(t.get('min_free_gb', 6)), log, '--', py,
           os.path.join(HERE, 'mlx_guard.py'), str(t.get('mlx_limit_gb', 16)), script_name] + args
    t0 = time.time()
    r = subprocess.run(cmd, env=env)
    return r.returncode, round(time.time() - t0, 1)


def blender(t, args, log=None):
    r = subprocess.run([os.path.expanduser(t['blender']), '-b', '--factory-startup'] + args, capture_output=True,
                       text=True)
    if log:
        open(log, 'w').write(r.stdout + r.stderr)
    if r.returncode != 0 or 'Traceback' in r.stderr:
        sys.exit(f'STOP: Blender failed ({args[1] if len(args) > 1 else args}); see {log or "its output"}')
    return r.stdout


def blender_file(t, blend, args, log=None):
    r = subprocess.run([os.path.expanduser(t['blender']), '-b', blend] + args, capture_output=True, text=True)
    if log:
        open(log, 'w').write(r.stdout + r.stderr)
    if 'Traceback' in r.stderr or 'Traceback' in r.stdout:
        sys.exit(f'STOP: Blender failed on {blend}; see {log or "its output"}')
    return r.stdout


def side_by_side(t, images, out, height=720):
    """A board of images side by side, through Blender's image API (no other dependency)."""
    code = f'''
import bpy, numpy as np
ims = {json.dumps(images)}
H = {height}
tiles = []
for p in ims:
    im = bpy.data.images.load(p)
    w = int(im.size[0] * H / im.size[1])
    im.scale(w, H)
    tiles.append(np.array(im.pixels[:], np.float32).reshape(H, w, 4))
W = sum(x.shape[1] for x in tiles)
board = np.concatenate(tiles, 1)
o = bpy.data.images.new('b', W, H)
o.pixels[:] = board.ravel()
o.filepath_raw = {json.dumps(os.path.abspath(out))}
o.file_format = 'PNG'
o.save()
'''
    blender(t, ['--python-expr', code])


def stage_new(a, t):
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    st = load_state(work)
    shutil.copy(a.brief, os.path.join(work, 'brief.json'))
    out = os.path.join(work, 'concepts')
    with Heavy('concept images', t):
        t0 = time.time()
        r = subprocess.run([os.path.join(os.path.expanduser(t['trellis']), '.venv', 'bin', 'python'),
                            os.path.join(HERE, 'concept_sheet.py'), os.path.join(work, 'brief.json'), out,
                            '--flux', os.path.expanduser(t['flux']), '--trellis-python',
                            os.path.join(os.path.expanduser(t['trellis']), '.venv', 'bin', 'python'),
                            '--mlx-limit', str(t.get('mlx_limit_gb', 16)), '--min-free', str(t.get('min_free_gb', 6))])
    if r.returncode != 0:
        sys.exit('STOP: concept generation failed; see the logs in ' + out)
    rep = json.load(open(os.path.join(out, 'concepts.json')))
    ok = [f"{i['key']}-s{i['seed']}" for i in rep['images'] if i['ok']]
    note(st, 'gate-A', seconds=round(time.time() - t0), sheet=os.path.join(out, 'sheet.png'), usable=ok)
    save_state(work, st)
    print(f'GATE A: show {os.path.join(out, "sheet.png")} to the user. Usable for 3D: {", ".join(ok)}.\n'
          f'Then: first_render.py choose {a.work} <key-seed> [--edit "<one change>"]')


def stage_choose(a, t):
    work = os.path.abspath(a.work)
    st = load_state(work)
    brief = json.load(open(os.path.join(work, 'brief.json')))
    cdir = os.path.join(work, 'concepts')
    src = os.path.join(cdir, f'{a.pick}.png')
    if not os.path.exists(src):
        sys.exit(f'STOP: no concept {a.pick} in {cdir}')
    tpy = os.path.join(os.path.expanduser(t['trellis']), '.venv', 'bin', 'python')
    if a.edit:
        n = 1 + sum(1 for f in os.listdir(cdir) if f.startswith(a.pick + '-e') and f.endswith('.png') and 'rgba' not in f and 'alpha' not in f)
        dst = os.path.join(cdir, f'{a.pick}-e{n}.png')
        env = dict(os.environ, HF_HOME=os.path.join(os.path.expanduser(t['flux']), 'hf'), HF_HUB_OFFLINE='1')
        fpy = os.path.join(os.path.expanduser(t['flux']), '.venv', 'bin', 'python')
        prompt = (f'the same object, but {a.edit}; keep everything else identical, same view, '
                  'plain pure black background')
        with Heavy('concept edit', t):
            code, sec = guarded(t, dst[:-4] + '.log', fpy, 'mflux-generate-flux2-edit',
                                ['--model', 'flux2-klein-4b', '-q', '8', '--image-paths', src, '--prompt', prompt,
                                 '--width', '1024', '--height', '1024', '--seed', str(a.seed or 7), '--output', dst], env)
        if code != 0:
            sys.exit(f'STOP: the edit failed (exit {code}); see {dst[:-4]}.log')
        note(st, 'gate-A', edit=a.edit, of=a.pick, image=dst, seconds=sec)
        save_state(work, st)
        print(f'GATE A (edit): show {dst} next to {src}. Then: choose {a.work} {a.pick}-e{n}')
        return

    # 3. the cut and its checks
    gdir = os.path.join(work, '3d')
    os.makedirs(gdir, exist_ok=True)
    rgba = os.path.join(gdir, 'concept-rgba.png')
    r = subprocess.run([tpy, os.path.join(HERE, 'concept_alpha.py'), src, rgba, '--sheet',
                        os.path.join(gdir, 'alpha-check.png'), '--holes', a.holes or 'none'], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        sys.exit(f'STOP at the cut: {r.stdout.strip()}\nLook at {gdir}/alpha-check.png; pick another concept or '
                 'regenerate with more margin.')
    # 4. image to 3D, with a retry on the known export failure
    kind = brief.get('kind', 'hard')
    # (measured: a smooth salamander 2 min, a bell 3.5 min, a helmet with grilles, bolts and straps 10.6 min: the time
    # grows with fine detail, in the export's UV unwrap, more than with the kind of subject)
    print('3D: 2 to 11 minutes (longest for fine detail: grilles, bolts, straps), 16 to 23 for a furry creature; most of '
          'it in the export', flush=True)
    w = os.path.join(os.path.expanduser(t['trellis']), 'weights', 'trellis2-mlx-8bit')
    glb = os.path.join(gdir, 'model.glb')
    tries = []
    for seed in [a.seed or 42, 7, 21][:3]:
        log = os.path.join(gdir, f'trellis-s{seed}.log')
        with Heavy('image to 3D', t):
            code, sec = guarded(t, log, tpy, 'mlx-spatial-trellis2',
                                ['generate-textured', w, rgba, '--output', glb, '--dino-root', os.path.join(w, 'dinov3'),
                                 '--pipeline-type', '512', '--seed', str(seed), '--texture-size', '1024',
                                 '--max-num-tokens', '32768'])
        txt = open(log).read() if os.path.exists(log) else ''
        tries.append({'seed': seed, 'exit': code, 'seconds': sec})
        if code == 0 and os.path.exists(glb):
            break
        if 'chart_ids' in txt:
            print(f'export failed with seed {seed} (chart_ids): retrying with another seed', flush=True)
            continue
        sys.exit(f'STOP: image to 3D failed (exit {code}); see {log}')
    if not os.path.exists(glb):
        sys.exit('STOP: image to 3D failed on three seeds')
    # 5. clay views next to the concept
    blend = os.path.join(gdir, 'model.blend')
    blender(t, ['--python', os.path.join(HERE, 'blender_import_glb.py'), '--', glb, blend], os.path.join(gdir, 'import.log'))
    clay = os.path.join(gdir, 'clay')
    blender_file(t, blend, ['--python', os.path.join(SCRIPTS, 'blender_clay_views.py'), '--', '--out', clay,
                            '--size', '900x900', '--lens', '85'], os.path.join(gdir, 'clay.log'))
    board = os.path.join(work, 'gate-B.png')
    side_by_side(t, [src] + [os.path.join(clay, f'clay-{v}.png') for v in ('front', 'three_quarter', 'side')], board)
    note(st, 'gate-B', concept=a.pick, glb=glb, tries=tries, board=board)
    save_state(work, st)
    print(f'GATE B: show {board} (concept, then the clay from three views). If a part came out wrong, try another '
          f'seed: choose {a.work} {a.pick} --seed 11. Then: material {a.work} --plan plan.json')


def stage_material(a, t):
    work = os.path.abspath(a.work)
    st = load_state(work)
    brief = json.load(open(os.path.join(work, 'brief.json')))
    gdir, mdir = os.path.join(work, '3d'), os.path.join(work, 'material')
    zdir = os.path.join(mdir, 'zones')
    os.makedirs(zdir, exist_ok=True)
    plan = os.path.join(mdir, 'plan.json')
    if a.plan:
        shutil.copy(a.plan, plan)
    elif 'plan' in brief:
        json.dump(brief['plan'], open(plan, 'w'), indent=1)
    else:
        sys.exit('STOP: no material plan (--plan plan.json, or "plan" in the brief); see material_zones.py')
    # the chosen concept, for the zones' "pick" (colours read on it) and the eyes' crops
    _cid = next((e['concept'] for e in reversed(st['log']) if 'concept' in e), None)
    if _cid:
        _p = json.load(open(plan))
        _p['concept'] = os.path.join(work, 'concepts', f'{_cid}.png')
        json.dump(_p, open(plan, 'w'), indent=1)
    glb = os.path.join(gdir, 'model.glb')
    tpy = os.path.join(os.path.expanduser(t['trellis']), '.venv', 'bin', 'python')
    blender(t, ['--python', os.path.join(HERE, 'blender_bake_surface.py'), '--', glb, zdir], os.path.join(mdir, 'bake.log'))
    # the concept projected onto the model, on the faces it saw (sharper and truer than the generated texture)
    rgba = os.path.join(gdir, 'concept-rgba.png')
    if a.no_projection:
        # (openwork thinner than the projection's alignment error, a lantern's lattice, got streaks: keep the
        # generated texture there)
        for f in ('albedo-proj.png', 'camera.json', 'camera-check.png'):
            if os.path.exists(os.path.join(zdir, f)):
                os.remove(os.path.join(zdir, f))
    if os.path.exists(rgba) and not a.no_projection:
        extra = []
        if json.load(open(plan)).get('eyes'):
            ep0 = os.path.join(mdir, 'eyes-plan.json')
            json.dump(json.load(open(plan))['eyes'], open(ep0, 'w'), indent=1)
            extra = ['--exclude-eyes', ep0]
        if json.load(open(plan)).get('no_projection'):
            # parts the model rebuilt elsewhere than the concept (portholes doubled when projected): its own texture
            nb = os.path.join(mdir, 'no-projection.json')
            json.dump(json.load(open(plan))['no_projection'], open(nb, 'w'))
            extra += ['--exclude-boxes', nb]
        o = blender(t, ['--python', os.path.join(HERE, 'blender_concept_camera.py'), '--', glb, rgba, zdir, '--project', '2048']
                    + extra, os.path.join(mdir, 'projection.log'))
        print('\n'.join(l for l in o.splitlines() if l.startswith(('CAMERA', 'TEXTURE', 'WARP'))) or 'CAMERA ?', flush=True)
    r = subprocess.run([tpy, os.path.join(HERE, 'material_zones.py'), glb, plan, zdir], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        sys.exit('STOP: material zones failed:\n' + r.stderr[-800:])
    # real eyes ("eyes" in the plan, see blender_eyes.py): placed on the model, the concept's own eye under a cornea
    eplan = json.load(open(plan)).get('eyes')
    if eplan and eplan.get('sharpen'):
        # a sharp texture per eye (eye_sharpen.py: an edit of a crop of the concept's eye, its colours put back);
        # "sharp_from": k reuses eye k's, mirrored (the far eye of a three-quarter concept is barely seen)
        src = os.path.join(work, 'concepts', f"{next((e['concept'] for e in reversed(st['log']) if 'concept' in e), '')}.png")
        with Heavy('eye edits', t):
            for e in eplan['eyes']:
                if e.get('sharp') or 'sharp_from' in e:
                    continue
                half = float(e.get('half', round(1.6 * max(float(e.get('rx', 10)), float(e.get('ry', e.get('rx', 10)))))))
                r = subprocess.run([tpy, os.path.join(HERE, 'eye_sharpen.py'), src, os.path.join(mdir, 'eyes'),
                                    '--centre', str(e['px'][0]), str(e['px'][1]), '--half', str(half),
                                    '--describe', e.get('sharpen', eplan['sharpen']), '--flux', os.path.expanduser(t['flux']),
                                    '--mlx-limit', str(t.get('mlx_limit_gb', 16)), '--min-free', str(t.get('min_free_gb', 6))],
                                   capture_output=True, text=True)
                line = next((l for l in r.stdout.splitlines() if l.startswith('SHARP')), None)
                if r.returncode != 0 or not line:
                    sys.exit('STOP: eye edit failed:\n' + (r.stdout + r.stderr)[-800:])
                e['sharp'] = {'image': line.split(' ', 1)[1], 'centre': e['px'], 'half': half}
        for e in eplan['eyes']:
            if 'sharp_from' in e and not e.get('sharp'):
                e['sharp'] = dict(eplan['eyes'][int(e['sharp_from'])]['sharp'], flip=True)
        print(f"EYES SHARPENED: {sum(1 for e in eplan['eyes'] if e.get('sharp'))}", flush=True)
    if eplan and os.path.exists(os.path.join(zdir, 'camera.json')):
        ep = os.path.join(mdir, 'eyes-plan.json')
        json.dump(eplan, open(ep, 'w'), indent=1)
        o = blender(t, ['--python', os.path.join(HERE, 'blender_eyes.py'), '--', glb, rgba, zdir, ep],
                    os.path.join(mdir, 'eyes.log'))
        print(next((l for l in o.splitlines() if l.startswith('EYES')), 'EYES ?'), flush=True)
    elif os.path.exists(os.path.join(zdir, 'eyes.json')):
        os.remove(os.path.join(zdir, 'eyes.json'))
    if any(z.get('paint') for z in json.load(open(plan))['zones']):
        blender(t, ['--python', os.path.join(HERE, 'blender_paint_zone.py'), '--', glb, plan, zdir],
                os.path.join(mdir, 'paint.log'))
    concept = next((e['concept'] for e in reversed(st['log']) if 'concept' in e), None)
    cpath = os.path.join(work, 'concepts', f'{concept}.png') if concept else None
    blender(t, ['--python', os.path.join(HERE, 'blender_zone_board.py'), '--', glb, zdir, os.path.join(mdir, 'zone-board.png')]
            + (['--concept', cpath] if cpath else []), os.path.join(mdir, 'board.log'))
    blend = os.path.join(gdir, 'model.blend')
    # the first view matches its exposure to the chosen concept (blender_hero_lookdev.py --match); the second view
    # reuses it, and the engine reads it from exposure.json
    heroes, exp = [], a.exposure
    rgba = os.path.join(gdir, 'concept-rgba.png')
    # chrome, silver and polished metal need a light studio to reflect (in the black world they came out dark)
    MIRRORS = {'chrome', 'silver', 'steel', 'pearl-metal', 'nacre'}
    renv = 0.15 if any(z.get('look') in MIRRORS for z in json.load(open(plan))['zones']) else 0.0
    # (a pale, mostly reflective surface such as nacre needs more: at 0.15 a nacre fish stayed dark grey, its look
    # driven by the rim's highlights; the plan can set it, "reflect_env": 0.8)
    renv = float(json.load(open(plan)).get('reflect_env', renv))
    # a light inside the subject (a lantern's flame, a glowing cavity): "inner": [r, g, b, energy] in the plan
    inner = json.load(open(plan)).get('inner')
    inner_args = ['--inner', ','.join(str(x) for x in inner)] if inner else []
    accent = json.load(open(plan)).get('accent')        # the rim light's colour (default warm orange)
    if accent:
        inner_args += ['--accent', ','.join(str(x) for x in accent)]
    # the light rig: the default one was set on a near-black glossy mask (a narrow high key, strips, a strong rim);
    # a subject mostly of diffuse matter (skin, cloth, stone) gets a broad soft key instead (under the glossy rig, an
    # old man's face in a hood read as grey metal). "rig": "soft" | "glossy" in the plan overrides it.
    DIFFUSE = {'skin', 'cloth', 'leather'}     # (stone, wood, bone, moss: the glossy rig held on the bench)
    _zs = json.load(open(os.path.join(zdir, 'zones.json')))['zones']
    _diff = sum(float(z.get('share', 0)) for z in _zs if z.get('look') in DIFFUSE)
    rig = json.load(open(plan)).get('rig') or ('soft' if _diff >= 0.5 else 'glossy')
    print(f'RIG {rig} (diffuse looks on {_diff:.0%} of the texture)', flush=True)
    if rig == 'soft':
        inner_args += ['--rig', 'soft']
    # the first view is the concept's own (camera.json, when the concept was projected): the first render compares
    # with it at the same angle, and the exposure is matched there
    views = ('concept', 'front') if os.path.exists(os.path.join(zdir, 'camera.json')) else ('three_quarter', 'front')
    for v in views:
        out = os.path.join(mdir, f'hero-{v}.png')
        extra = ['--exposure', str(exp)] if exp is not None else (['--match', rgba] if os.path.exists(rgba) else [])
        o = blender_file(t, blend, ['--python', os.path.join(SCRIPTS, 'blender_hero_lookdev.py'), '--', '--out', out,
                                    '--plan', zdir, '--view', v, '--size', '1280x1280', '--samples', '128',
                                    '--frame', '0.8', '--reflect_env', str(renv)] + inner_args + extra,
                         os.path.join(mdir, f'hero-{v}.log'))
        if exp is None:
            exp = float(next(l.split()[-1] for l in o.splitlines() if l.startswith('EXPOSURE')))
            print(f'EXPOSURE matched to the concept: {exp:+.2f} stops', flush=True)
        heroes.append(out)
    if views[0] == 'three_quarter':
        heroes.reverse()
    json.dump({'stops': exp, 'reflect_env': renv, 'inner': inner, 'accent': accent, 'rig': rig},
              open(os.path.join(zdir, 'exposure.json'), 'w'))
    board = os.path.join(work, 'first-render.png')
    side_by_side(t, ([cpath] if cpath else []) + heroes, board, 900)
    note(st, 'material', plan=plan, zones=zdir, heroes=heroes, exposure=exp, board=board)
    save_state(work, st)
    print(f'FIRST RENDER: {board} (concept, then the hero stills: {", ".join(views)}). Zones on the model: '
          f'{os.path.join(mdir, "zone-board.png")}. A material wrong: fix the plan (hint, look, where, paint) and rerun.')


def stage_export(a, t):
    work = os.path.abspath(a.work)
    st = load_state(work)
    os.makedirs(a.to, exist_ok=True)
    zdir = os.path.join(work, 'material', 'zones')
    shutil.copy(os.path.join(work, '3d', 'model.glb'), os.path.join(a.to, 'model.glb'))
    for f in os.listdir(zdir):
        if f.endswith(('.png', '.json')) and not f.startswith(('position', 'bbox', 'camera-check', 'albedo.png', '_')):
            shutil.copy(os.path.join(zdir, f), os.path.join(a.to, f))
    shutil.copy(os.path.join(HERE, 'looks.json'), os.path.join(a.to, 'looks.json'))
    if a.flex:
        shutil.copy(a.flex, os.path.join(a.to, 'flex.json'))
    note(st, 'exported', to=os.path.abspath(a.to))
    save_state(work, st)
    print(f'EXPORTED to {a.to}: load it with scripts/three/zone-material.js (and flex.js for moving regions); '
          'compare the engine still with the hero still at the same framing.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tools', default='~/.config/3d-model-skill/tools.json')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('new'); p.add_argument('work'); p.add_argument('--brief', required=True)
    p = sub.add_parser('choose'); p.add_argument('work'); p.add_argument('pick'); p.add_argument('--edit')
    p.add_argument('--holes'); p.add_argument('--seed', type=int)
    p = sub.add_parser('material'); p.add_argument('work'); p.add_argument('--plan')
    p.add_argument('--exposure', type=float, help='stops; default: matched to the concept')
    p.add_argument('--no-projection', action='store_true', help='keep the generated texture only')
    p = sub.add_parser('export'); p.add_argument('work'); p.add_argument('--to', required=True); p.add_argument('--flex')
    p = sub.add_parser('status'); p.add_argument('work')
    a = ap.parse_args()
    if a.cmd == 'status':
        st = load_state(os.path.abspath(a.work))
        print(json.dumps(st, indent=1, ensure_ascii=False))
        return
    t = tools(a.tools)
    {'new': stage_new, 'choose': stage_choose, 'material': stage_material, 'export': stage_export}[a.cmd](a, t)


if __name__ == '__main__':
    main()
