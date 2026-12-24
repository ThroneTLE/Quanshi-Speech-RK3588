"""Single recording per request. No splitting, batching or transcript cache."""
from pathlib import Path
import argparse
import json
import math
import statistics
import sys
import time
import wave

import numpy as np
import transcribe_cpp as tc


def recognize(session, path, baseline=False):
    start = time.perf_counter()
    with wave.open(path, 'rb') as wav:
        n = wav.getnframes()
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 16000) or not 0 < n <= 480000:
            raise ValueError("Expected mono 16 kHz PCM16 WAV up to 30 seconds")
        pcm = np.frombuffer(wav.readframes(n), '<i2').astype('f') / 32768
        if len(pcm) != n:
            raise ValueError("Truncated WAV")
    opts = dict(timestamps='segment', diarize='on') if baseline else dict(timestamps='none', diarize='off')
    result = session.run(pcm, **opts)
    text = result.text.strip()
    return text, round(1000 * (time.perf_counter() - start), 2), result.timings


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', default='.lab/BF16.gguf')
    p.add_argument('--threads', type=int, default=16)
    p.add_argument('--bench', type=int, default=0)
    p.add_argument('--baseline', action='store_true')
    p.add_argument('files', nargs='*')
    a = p.parse_args()
    if a.threads < 1 or a.bench < 0 or (a.bench and not a.files):
        p.error('Invalid threads, repetitions or missing benchmark inputs')
    start = time.perf_counter()
    with tc.Model(a.model, backend='cuda') as model, model.session(n_threads=a.threads) as s:
        if model.device.kind.lower() != 'cuda':
            raise RuntimeError('CUDA required')
        load = round(1000 * (time.perf_counter() - start), 2)
        if a.bench:
            ref = [recognize(s, f, a.baseline) for f in a.files]
            runs = [[recognize(s, f, a.baseline) for f in a.files] for _ in range(a.bench)]
            for i, (text, warm, _) in enumerate(ref):
                times = sorted(row[i][1] for row in runs)
                print(json.dumps(dict(index=i, load_ms=load, warm_ms=warm,
                    stage_medians_ms={key: round(statistics.median(getattr(row[i][2], key) for row in runs), 2)
                                      for key in ('mel_ms', 'encode_ms', 'decode_ms')},
                    median_ms=statistics.median(times), p95_ms=times[math.ceil(.95*a.bench)-1],
                    empty=sum(not row[i][0] for row in runs),
                    changed=sum(row[i][0]!=text for row in runs))))
            return
        if not a.files:
            fixture = Path(__file__).parent / ".lab/src/samples/fleurs-zh.wav"
            if fixture.is_file():
                recognize(s, str(fixture), a.baseline)
            print(json.dumps(dict(ready=True, load_ms=load)), flush=True)
        for f in a.files or (line.rstrip('\n') for line in sys.stdin):
            try:
                text, ms, _ = recognize(s, f, a.baseline)
                print(json.dumps(dict(text=text, ms=ms), ensure_ascii=False), flush=True)
            except (OSError, ValueError, EOFError, wave.Error) as e:
                print(json.dumps(dict(error=str(e))), flush=True)


if __name__ == '__main__':
    main()
