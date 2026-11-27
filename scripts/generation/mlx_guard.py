"""Run an MLX command-line tool with a hard memory limit set INSIDE the process.

    python mlx_guard.py <limit_gb> <console-script-name> [its arguments...]
    python mlx_guard.py 16 mlx-spatial-trellis2 generate-textured weights/ input.png --output out.glb ...
    python mlx_guard.py 16 mflux-generate-flux2 --model flux2-klein-4b -q 8 --prompt "..." --output concept.png

Why: MLX allocates unified (Metal) memory, which does not show in the process's resident set size, so a watchdog on
RSS sees nothing while the machine runs out of memory. In the project, a generation on a busy image filled a 48 GB
Mac and forced a restart, under exactly such a watchdog. `mx.set_memory_limit` makes allocations beyond the limit
wait or fail inside the process instead. Run it with `python` from the tool's own environment, and add
`system_guard.sh` around it as a second guard.
"""
import os
import runpy
import sys

import mlx.core as mx

if len(sys.argv) < 3:
    sys.exit(__doc__)
limit = float(sys.argv[1]) * 2 ** 30
mx.set_memory_limit(int(limit))
mx.set_cache_limit(int(min(limit / 8, 2 * 2 ** 30)))
script = os.path.join(os.path.dirname(sys.executable), sys.argv[2])
if not os.path.exists(script):
    sys.exit(f'{sys.argv[2]} not found next to {sys.executable}: run mlx_guard.py with the tool environment\'s python')
sys.argv = [sys.argv[2]] + sys.argv[3:]
try:
    runpy.run_path(script, run_name='__main__')
finally:
    print(f'MLX_GUARD peak {mx.get_peak_memory() / 2 ** 30:.1f} GB (limit {limit / 2 ** 30:.0f} GB)', flush=True)
