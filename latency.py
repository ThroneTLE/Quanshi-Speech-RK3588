"""Time complete local submissions, with prepared FLEURS files from accuracy.py."""
import json
from pathlib import Path
import statistics
import subprocess
import time
from accuracy import clean, distance


def measure(command, files, refs):
    with subprocess.Popen([command], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as worker:
        assert json.loads(worker.stdout.readline())['ready']
        for label, group in [('mixed', files), ('15s', [Path('.lab/test15.wav')]*10)]:
            times = []
            errors = 0
            for path in group:
                start = time.perf_counter()
                worker.stdin.write(str(path)+'\n')
                worker.stdin.flush()
                result = json.loads(worker.stdout.readline())
                times.append((time.perf_counter()-start)*1000)
                if not result.get('text'):
                    raise RuntimeError('missing transcript')
                if label == 'mixed':
                    errors += distance(refs[path.name], clean(result['text']))
            print(command, label, 'errors', errors if label == 'mixed' else None,
                  'median/p95/max', round(statistics.median(times)),
                  round(sorted(times)[int(.95*len(times))]), round(max(times)),
                  'over', sum(t >= 1000 for t in times), flush=True)
        worker.stdin.close()


if __name__ == '__main__':
    refs = {}
    for row in Path('.lab/zh.tsv').read_text().splitlines():
        _, name, text, *_ = row.split('\t')
        refs[name] = clean(text)
    files = sorted(Path('.lab/accuracy').glob('*.wav'))
    assert len(files) == 30
    for command in ['./quality.sh','./single.sh','./fast.sh','./bf16.sh']:
        measure(command, files, refs)
