"""Measure local path submission through receipt of a complete JSON line."""
import argparse
import json
from pathlib import Path
import subprocess
import time

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('wav', type=Path)
p.add_argument('--fast', action='store_true')
args = p.parse_args()
script = Path(__file__).resolve().with_name('fast.sh' if args.fast else 'single.sh')
with subprocess.Popen([str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as worker:
    ready = json.loads(worker.stdout.readline())
    if not ready.get('ready'):
        raise RuntimeError('Worker not ready')
    print(ready, flush=True)
    path = str(args.wav.resolve())
    for delay in [0, 15, 15, 15]:
        time.sleep(delay)
        start = time.perf_counter()
        worker.stdin.write(path + '\n')
        worker.stdin.flush()
        result = json.loads(worker.stdout.readline())
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        if not result.get('text'):
            raise RuntimeError(result.get('error', 'Empty result'))
        print(dict(idle_s=delay, response_ms=elapsed), flush=True)
    worker.stdin.close()
