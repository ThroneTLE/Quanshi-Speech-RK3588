"""Evaluate the first 30 distinct Mandarin FLEURS test sentences of 12–18 seconds."""
import sys
from pathlib import Path
import subprocess
import tarfile
import json
import statistics


def distance(a, b):
    d = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1]+1, d[j]+1, d[j-1]+(x != y)))
        d = row
    return d[-1]


def clean(text):
    return ''.join(c for c in text.lower() if c.isalnum())


def main():
    refs = {}
    ids = set()
    for line in Path('.lab/zh.tsv').read_text().splitlines():
        key, name, raw, _, _, n, *_ = line.split('\t')
        if 12*16000 <= int(n) <= 18*16000 and key not in ids:
            refs[name] = clean(raw)
            ids.add(key)
        if len(refs) == 30:
            break
    assert len(refs) == 30
    root = Path('.lab/accuracy')
    root.mkdir(exist_ok=True)
    with tarfile.open('.lab/test.tar.gz', 'r|gz') as archive:
        for member in archive:
            name = Path(member.name).name
            if member.isfile() and name in refs:
                subprocess.run(['ffmpeg','-loglevel','error','-y','-i','pipe:0','-ar','16000','-ac','1','-c:a','pcm_s16le',str(root/name)],input=archive.extractfile(member).read(),check=True)
    for script in (['./single.sh --model .lab/F16.gguf'] if '--fp16' in sys.argv else ['./single.sh','./fast.sh']):
        with subprocess.Popen(script.split(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as p:
            assert json.loads(p.stdout.readline())['ready']
            errors, times = [], []
            for name, ref in refs.items():
                p.stdin.write(str(root/name)+'\n')
                p.stdin.flush()
                r = json.loads(p.stdout.readline())
                errors.append(distance(ref, clean(r['text'])))
                times.append(r['ms'])
            p.stdin.close()
            n = sum(map(len,refs.values()))
            print(script,n,sum(errors),sum(errors)/n,errors.count(0),statistics.median(times),sorted(times)[28],flush=True)


if __name__ == '__main__':
    main()
