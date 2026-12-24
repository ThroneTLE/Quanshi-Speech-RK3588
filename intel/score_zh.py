"""Micro CER for the local Chinese benchmark, no numeric equivalence."""
import json
from pathlib import Path
import re
import sys
import unicodedata

def clean(text):
    return ''.join(c for c in unicodedata.normalize("NFKC", text).casefold()
                   if not c.isspace() and not unicodedata.category(c).startswith("P"))

def distance(a, b):
    row = list(range(len(b)+1))
    for i, left in enumerate(a,1):
        nxt = [i]
        for j, right in enumerate(b,1):
            nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(left != right)))
        row = nxt
    return row[-1]

def score(path, refs):
    data = list(map(json.loads,Path(path).read_text().splitlines()))
    names = [r['file'] for r in data]
    split = Path(path).name.split('.')[0]
    if split == "short":
        expect = {key for key in refs if key.startswith("test") and key.endswith("ai.wav")}
    else:
        expect = {key for key in refs if key.startswith(split)}
    if set(names)!=expect or not names or len(names)!=len(expect):
        raise ValueError('unexpected, missing or duplicate samples')
    out = {}
    for row in data:
        if 'error' in row or row.get('silence'):
            raise ValueError(row['file'])
        name = row['file']
        ref = clean(refs[name]['text'])
        hyp = clean(row['text'])
        out[name] = (distance(ref,hyp), len(ref), hyp)
    for group in ('ai','fl',''):
        subset = [v for k,v in out.items() if k.endswith(group+'.wav')]
        if not subset:
            continue
        err = sum(v[0] for v in subset)
        total = sum(v[1] for v in subset)
        print(path,group or 'all', f'{err}/{total} CER={100*err/total:.2f}%', 'exact', sum(v[0]==0 for v in subset), '/', len(subset))
    # Sensitivity analysis only. Never substitute this for the primary CER.
    def no_alias(s):
        return clean(re.sub(r"[(（][a-zA-Z ]+[)）]", "", s))
    pairs = [(no_alias(refs[row["file"]]["text"]), no_alias(row["text"])) for row in data]
    print("without parenthetical Latin aliases:",
          sum(distance(a,b) for a,b in pairs), "/", sum(len(a) for a,b in pairs))
    return out

if __name__ == '__main__':
    refs = json.loads(Path('manifest.json').read_text())
    base = score(sys.argv[1],refs)
    for path in sys.argv[2:]:
        trial = score(path,refs)
        for key in base:
            if base[key]!=trial[key]:
                print(key,base[key][0],trial[key][0])
