"""Compare complete BF16 requests. Store only aggregate scores."""
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time
from accuracy import clean, distance

MODES = {'wheel': (0,0), 'native': (0,0), 'warp': (1,0), 'head': (2,0),
         'body': (3,0), 'compact': (0,1), 'combined': (1,1), 'body_kv': (3,1)}


def measure(mode, files, refs, reference):
    gemv, compact = MODES[mode]
    env = dict(os.environ, MOSS_SM120_GEMV=str(gemv), MOSS_COMPACT_KV=str(compact))
    command = './single.sh' if mode == 'wheel' else './native.sh'
    with subprocess.Popen([command], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as worker:
        if not json.loads(worker.stdout.readline())['ready']:
            raise RuntimeError('Not ready')

        def request(path):
            start = time.perf_counter()
            print(path, file=worker.stdin, flush=True)
            response = json.loads(worker.stdout.readline())
            elapsed = 1000 * (time.perf_counter() - start)
            if not response.get('text'):
                raise RuntimeError('Empty transcript')
            return response['text'], elapsed

        test = Path('.lab/test15.wav')
        request(test)
        results = [request(test) for _ in range(12)]
        mixed = [request(path) for path in files]
        worker.stdin.close()
    texts = [t for t,_ in results + mixed]
    times = sorted(ms for _,ms in results)
    errors = sum(distance(refs[path.name],clean(t)) for path,(t,_) in zip(files,mixed))
    print(json.dumps(dict(mode=mode, p50=round(median(times),2), min=round(times[0],2),
        p95=round(times[math.ceil(len(times)*.95)-1],2), under200=sum(ms<200 for ms in times),
        errors=errors, mixed_ms=round(median(ms for _,ms in mixed),2),
        worst_ms=round(max(ms for _,ms in mixed),2),
        changed=None if reference is None else sum(t!=r for t,r in zip(texts,reference)),
        unstable=sum(t!=texts[0] for t,_ in results))), flush=True)
    return texts


if __name__ == '__main__':
    files = sorted(Path('.lab/accuracy').glob('*.wav'))
    if len(files)!=30:
        raise RuntimeError('Prepare FLEURS via accuracy.py first')
    refs = {r[1]:clean(r[2]) for r in (s.split('\t') for s in Path('.lab/zh.tsv').read_text().splitlines())}
    baseline = measure('wheel',files,refs,None)
    for mode in sys.argv[1:] or ('native','warp','compact','combined','body','body_kv','wheel'):
        measure(mode,files,refs,baseline)
