"""Compare CUDA settings on identical serial BF16 requests. No transcript logging."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from accuracy import clean, distance

OPTIONS = {
    'auto': {},
    'graph': {'GGML_CUDA_GRAPH_OPT':'1'},
    'bf16': {'GGML_CUDA_CUBLAS_COMPUTE_TYPE':'bf16'},
    'no_pdl': {'GGML_CUDA_PDL':'0'},
    'no_fusion': {'GGML_CUDA_DISABLE_FUSION':'1'},
    'both': {'GGML_CUDA_GRAPH_OPT':'1','GGML_CUDA_CUBLAS_COMPUTE_TYPE':'bf16'},
}


def run(mode, files, refs, baseline):
    env = os.environ.copy()
    for opts in OPTIONS.values():
        for key in opts:
            env.pop(key, None)
    env.update(OPTIONS[mode])
    rows, ms, fixed = [], [], []
    with subprocess.Popen(['./bf16.sh'], env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as worker:
        if not json.loads(worker.stdout.readline())['ready']:
            raise RuntimeError('Not ready')
        def request(path):
            start = time.perf_counter()
            print(path, file=worker.stdin, flush=True)
            answer = json.loads(worker.stdout.readline())
            elapsed = (time.perf_counter()-start)*1000
            if not answer.get('text'):
                raise RuntimeError('Missing text')
            return answer['text'], elapsed
        request('.lab/test15.wav')
        for path in files:
            text, elapsed = request(path)
            rows.append(text)
            ms.append(elapsed)
        for _ in range(6):
            fixed.append(request('.lab/test15.wav')[1])
        worker.stdin.close()
    errors = sum(distance(refs[f.name],clean(t)) for f,t in zip(files,rows))
    print(mode, 'errors', errors, 'changed', sum(a!=b for a,b in zip(rows,baseline)),
          'med/p95/max', round(statistics.median(ms)), round(sorted(ms)[28]),
          round(max(ms)), '15s', round(statistics.median(fixed)), flush=True)
    return rows


if __name__ == '__main__':
    files = sorted(Path('.lab/accuracy').glob('*.wav'))
    assert len(files) == 30
    refs = {r[1]:clean(r[2]) for r in (s.split('\t') for s in Path('.lab/zh.tsv').read_text().splitlines())}
    baseline = run('auto',files,refs,[])
    for mode in sys.argv[1:]:
        run(mode,files,refs,baseline)
