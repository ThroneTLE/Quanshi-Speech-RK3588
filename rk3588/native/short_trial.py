"""Isolated short-turn timing. No database writes. Never logs text or token IDs."""
import argparse
import json
import os
import socket
import struct
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def restore_affinity():
    # RKLLM can leave its calling thread pinned to one host core.
    allowed = os.sched_getaffinity(0)
    try:
        yield
    finally:
        if os.sched_getaffinity(0) != allowed:
            os.sched_setaffinity(0, allowed)


@contextmanager
def feature_mode(tail, output=None):
    # One encoder session per process. Environment variables affect the entire process.
    keys = ("MOSS_TAIL_FRAMES", "READ_FEAT", "WRITE_FEAT")
    old = {k: os.environ.get(k) for k in keys}
    try:
        for k in keys:
            os.environ.pop(k, None)
        if output is not None:
            os.environ["WRITE_FEAT"] = str(output)
            os.environ["MOSS_TAIL_FRAMES"] = str(tail)
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def full_pass(session, x):
    with feature_mode(None):
        r = session.run(x, timestamps="segment", diarize="on", vocabulary=None)
        if not any(t.text.strip() for t in r.segments):
            raise ValueError("empty full-window result")
        return "".join(t.text for t in r.segments)


def read_draft(path, x):
    import numpy as np
    t = time.perf_counter()
    b = np.clip(x*32768, -32768, 32767).astype("<i2").tobytes()
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(20)
        sock.connect(path)
        sock.sendall(struct.pack("<I", len(x)) + b)
        with sock.makefile("rb") as f:
            size, = struct.unpack("<I", f.read(4))
            if size > 1048576:
                raise ValueError("oversize draft")
            text = f.read(size)
            if len(text) != size:
                raise EOFError("incomplete draft")
            return text.decode(), time.perf_counter()-t


def measure(encoder, decoder, tokenizer, pool, x, args):
    from eco_draft2 import prompt
    from eco_verify5 import generate, rejection
    from short_guard import veto, TURN
    import transcribe_cpp as tc

    clock = time.perf_counter
    t = clock()
    task = pool.submit(read_draft, args.socket, x)
    fd = os.memfd_create("short-trial")
    path = Path("/proc/self/fd") / str(fd)
    reason, candidate, draft_s, enc_s, dec_s = "", None, None, None, None
    try:
        with feature_mode(args.tail, path):
            try:
                encoder.run(x, timestamps="segment", diarize="on", vocabulary=None)
            except tc.Aborted:
                pass
            else:
                raise ValueError("expected encoder-only build")
        if os.fstat(fd).st_size != 4096*((len(x)+1279)//1280):
            raise ValueError("wrong feature length")
        z = prompt(path)
        enc_s = clock()-t
        draft, draft_s = task.result(timeout=25)
        ids = tokenizer.encode(draft, add_special_tokens=False).ids
        if len(ids)<len(x)/16000*0.75 or any(i<0 or i>=151645 for i in ids):
            reason = "weak_draft"
        else:
            begin = clock()
            with restore_affinity():
                a = generate(decoder, z, ids, span=args.span, adaptive=not args.fixed)
            dec_s = clock()-begin
            decoded = tokenizer.decode(a["ids"], skip_special_tokens=True)
            reason = rejection(a) or veto(draft, decoded, len(x)*1000//16000)
            if not reason:
                candidate = "".join(m.group(4) for m in TURN.finditer(decoded))
    except (ArithmeticError, AssertionError, ValueError, OSError, EOFError, struct.error) as e:
        reason = type(e).__name__
    finally:
        os.close(fd)
    fast = clock()-t
    if reason:
        full_pass(encoder, x)
    total = clock()-t
    agree = None
    if not reason and args.audit:
        agree = candidate == full_pass(encoder, x)
    return dict(audio_s=len(x)/16000, tail=args.tail, span=args.span,
                adaptive=not args.fixed, encode_s=enc_s, draft_s=draft_s, decode_s=dec_s,
                candidate_s=fast, total_s=total, fallback=reason, audit_exact=agree)


def main():
    import numpy as np
    import transcribe_cpp as tc
    from tokenizers import Tokenizer
    from eco_draft2 import Draft
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--socket", required=True, help="trusted local CPU draft server")
    p.add_argument("--tail", type=int, default=250)
    p.add_argument("--span", type=int, default=4)
    p.add_argument("--fixed", action="store_true")
    p.add_argument("--audit", action="store_true")
    p.add_argument("wav", nargs="+")
    args = p.parse_args()
    if not __debug__ or os.getenv("NPU_ISOLATED")!="1":
        p.error("Use a dedicated board, set NPU_ISOLATED=1, do not use python -O")
    if not 0<=args.tail<=3000 or not 1<=args.span<=32:
        p.error("invalid span or extra context")
    tok = Tokenizer.from_file("tokenizer.json")
    model = Path(os.environ["MOSS_HOME"])/"MOSS-Transcribe-Diarize-Q8_0.gguf"
    decoder = Draft("moss-native.rkllm",64)
    try:
        os.sched_setaffinity(0,{4,5,6,7})
        with tc.Model(model, backend="cpu") as m, m.session(n_threads=4) as session, ThreadPoolExecutor(1) as pool:
            for i, path in enumerate(args.wav):
                with wave.open(path) as w:
                    n = w.getnframes()
                    if (w.getnchannels(), w.getsampwidth(), w.getframerate())!=(1,2,16000) or not 0<n<=480000:
                        p.error("require mono PCM16 at 16 kHz, up to 30 seconds")
                    x = np.frombuffer(w.readframes(n),"<i2").astype("f")/32768
                    if len(x)!=n:
                        p.error("truncated WAV")
                print(json.dumps(dict(index=i,**measure(session,decoder,tok,pool,x,args))),flush=True)
    finally:
        decoder.close()


if __name__=="__main__":
    main()

