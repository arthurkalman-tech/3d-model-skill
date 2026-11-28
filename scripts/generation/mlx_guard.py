"""Run an MLX command-line tool under a memory cap enforced INSIDE the process.

    python mlx_guard.py <limit_gb> <console-script-name> [its arguments...]
    python mlx_guard.py 16 mlx-spatial-trellis2 generate-textured weights/ input.png --output out.glb ...
    python mlx_guard.py 16 mflux-generate-flux2 --model flux2-klein-4b -q 8 --prompt "..." --output concept.png

Why: MLX allocates unified (Metal) memory, which does not show in the process's resident set size, so a watchdog on
RSS sees nothing while the machine runs out of memory. In the project, a generation on a busy image filled a 48 GB
Mac and forced a restart, under exactly such a watchdog.

`mx.set_memory_limit` alone is NOT a cap: with a 2 GB limit, an image generation went on to a 7.4 GB peak (MLX
treats the limit as a guideline and only fails when the machine itself is out of memory). So this guard also runs a
watcher thread that reads MLX's active memory every 0.1 s and ends the process (exit code 3) as soon as it passes
the limit. Run it with `python` from the tool's own environment, and keep `system_guard.sh` around it: it watches
the whole machine, which this guard cannot.
"""
import os
import runpy
import sys
import threading
import time

import mlx.core as mx

if len(sys.argv) < 3:
    sys.exit(__doc__)
limit = float(sys.argv[1]) * 2 ** 30
mx.set_memory_limit(int(limit))
mx.set_cache_limit(int(min(limit / 8, 2 * 2 ** 30)))
script = os.path.join(os.path.dirname(sys.executable), sys.argv[2])
if not os.path.exists(script):
    sys.exit(f'{sys.argv[2]} not found next to {sys.executable}: run mlx_guard.py with the tool environment\'s python')


def watch():
    while True:
        active = mx.get_active_memory()
        if active > limit:
            print(f'MLX_GUARD stopped: {active / 2 ** 30:.1f} GB active > limit {limit / 2 ** 30:.0f} GB', flush=True)
            os._exit(3)
        time.sleep(0.1)


threading.Thread(target=watch, daemon=True).start()
sys.argv = [sys.argv[2]] + sys.argv[3:]
try:
    runpy.run_path(script, run_name='__main__')
finally:
    print(f'MLX_GUARD peak {mx.get_peak_memory() / 2 ** 30:.1f} GB (limit {limit / 2 ** 30:.0f} GB)', flush=True)
