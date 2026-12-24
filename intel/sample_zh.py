"""Run from .local/eval. Choose utterances before decoding."""
import duckdb
import hashlib
import json
from pathlib import Path

def rank(key):
    return hashlib.sha256(("quanshi-v1/" + key).encode()).digest()

con = duckdb.connect(config={"threads": 2})
manifest = {}
for source, field in [('ai','text'), ('fl','raw_transcription')]:
    rows = con.execute(f"select file_row_number,audio.path,{field} from read_parquet('{source}.parquet',file_row_number=true)").fetchall()
    rows.sort(key=lambda row: rank(str(row[0])))
    if source == "ai":
        groups = [[r for r in rows if r[1].startswith(f'BAC009S0{i}')] for i in range(764,771)]
        chosen = [g[0] for g in groups[:2]] + [g[k] for k in range(2) for g in groups[2:]]
    else:
        chosen = list({r[2]: r for r in rows}.values())[:12]
    for j,(idx,key,text) in enumerate(chosen):
        name = f'{"dev" if j<2 else "test"}{j:02d}{source}.wav'
        data = con.execute(f"select audio.bytes from read_parquet('{source}.parquet',file_row_number=true) where file_row_number=?", [idx]).fetchone()[0]
        Path(name).write_bytes(data)
        manifest[name] = dict(row=idx, key=key, text=text)
Path("manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2))

# Separate latency checks. Keep these outside the original CER manifest.
extra = {}
for idx, data, text, n in con.execute("""
    select file_row_number, audio.bytes, raw_transcription, num_samples
    from read_parquet('fl.parquet', file_row_number=true)
    where file_row_number in (2,3,5,6) order by file_row_number
""").fetchall():
    Path(f"extra{idx:04d}.wav").write_bytes(data)
    extra[idx] = dict(text=text, duration=n/16000)
Path("extra.json").write_text(json.dumps(extra,ensure_ascii=False))
