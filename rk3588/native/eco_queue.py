"""Staged MOSS benchmark, use authorized test clips only. Run from native/.
  Uses a 2-slot RAM pipeline; fallback reuses the same encoded frames.
  cpu-native: resident CPU encoder, native RKLLM decoder
  Not an auto-deploy script. Results may include text and token IDs. Keep them local.
"""

import resource, os, sys, time, json, wave, hashlib, multiprocessing as mp, traceback
from pathlib import Path as P
import numpy as np

here = P.cwd()
base = here.parent
root = P(os.environ["MOSS_HOME"]).resolve()
sys.path.insert(0, str(base / "tbind"))
if os.getenv("NPU_ISOLATED") != "1":
    raise SystemExit("Reserve a dedicated test board before setting NPU_ISOLATED=1")
if not __debug__:
    raise RuntimeError("Use Python without -O")
if os.environ.get("MOSS_TAIL_FRAMES") is not None:
    raise SystemExit("Use full-length features for NPU verification and CPU rescue")
mode = sys.argv[1]
rounds = int(sys.argv[2])
if mode != "cpu-native" or rounds < 1:
    raise ValueError("cpu-native and positive rounds required")
lane = base / os.getenv("BACKEND", "ecoG")
os.environ["TRANSCRIBE_LIBRARY"] = str(lane / "libtranscribe.so")
schedule = sys.argv[3:]
if not schedule:
    raise SystemExit("pass one or more WAV filenames after the round count")
audio = {}
known = {}
for key in dict.fromkeys(schedule):
    with wave.open(key, "rb") as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate()) != (1,2,16000):
            raise ValueError("need mono PCM16 at 16 kHz")
        if not 0 < w.getnframes() <= 480000:
            raise ValueError("clip must be in (0,30] seconds")
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2")
        if len(x) != w.getnframes():
            raise ValueError("truncated WAV")
        audio[key] = x.astype("f")/32768
    ids = json.loads(P(key+".tokens.json").read_text(encoding="utf8"))
    if not isinstance(ids,list) or any(type(t) is not int or not 0<=t<151645 for t in ids):
        raise ValueError("expected a JSON array of text token IDs")
    known[key] = ids


def signal(kind, **kw):
    print(
        json.dumps(dict(at=time.monotonic(), kind=kind, **kw), ensure_ascii=False),
        flush=True,
    )


def work(enc, q, ready, go, fds, reply, fences):
    nth = int(os.getenv("ENC_THREADS", "4"))
    assert 1 <= nth <= 4
    import contextlib

    with contextlib.ExitStack() as stack:
        if not enc and mode == "cpu-native":
            from eco_native import prompt
            from eco_verify5 import generate, rejection
            from eco_draft2 import Draft
            short_check = os.getenv("SHORT_GUARD") == "1"
            if short_check:
                from tokenizers import Tokenizer
                from short_guard import veto
                tokenizer = Tokenizer.from_file("tokenizer.json")

            os.sched_setaffinity(0, list(range(8)))
            n = Draft("moss-native.rkllm", 64)
            stack.callback(n.close)
        else:
            os.sched_setaffinity(0, list(range(4, 4 + nth)))
            import transcribe_cpp as tc

            m = stack.enter_context(
                tc.Model(root / "MOSS-Transcribe-Diarize-Q8_0.gguf", backend="cpu")
            )
            ss = stack.enter_context(m.session(n_threads=nth))
        ready.put(1)
        assert go.wait(80)

        def completed(pos):
            h, reason = reply.get(timeout=160)
            if h != pos:
                raise RuntimeError("out of sequence")
            if not reason:
                return
            first = time.monotonic()
            ct = time.process_time()
            os.environ.pop("WRITE_FEAT", None)
            os.environ["READ_FEAT"] = "/proc/self/fd/%d" % fds[pos % 2]
            name = (schedule * rounds)[pos]
            r = ss.run(audio[name], timestamps="segment", diarize="on")
            turns = [[v.t0_ms, v.t1_ms, v.speaker_id, v.text] for v in r.segments]
            signal(
                "rescue",
                i=pos,
                key=name,
                reason=reason,
                start=first,
                wall=time.monotonic() - first,
                turns=turns,
                cpu=time.process_time() - ct,
                rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
            del os.environ["READ_FEAT"]

        for i, key in enumerate(schedule * rounds):
            x = audio[key]
            f = P("/proc/self/fd/%d" % fds[i % 2])
            if enc:
                if i >= 2:
                    completed(i - 2)
                os.environ["WRITE_FEAT"] = str(f)
                if i and os.getenv("LAG"):
                    time.sleep(float(os.getenv("LAG")))
                os.ftruncate(fds[i % 2], 0)
                ct = time.process_time()
                t = time.monotonic()
                try:
                    ss.run(x, timestamps="segment", diarize="on")
                except tc.Aborted:
                    pass
                if f.stat().st_size != 4096 * ((len(x) + 1279) // 1280):
                    raise RuntimeError("bad feature length")
                signal(
                    "enc",
                    cpu=time.process_time() - ct,
                    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    i=i,
                    key=key,
                    start=t,
                    wall=time.monotonic() - t,
                    sha=hashlib.sha256(f.read_bytes()).hexdigest()[:12],
                )
                gate = fences[i % 2]
                gate.clear()
                q.put(i)
                # Let high-bandwidth prefill finish before the next encoder starts.
                if os.getenv("FENCE_PREFILL") == "1" and not gate.wait(160):
                    raise RuntimeError("prefill timeout")
            else:
                if q.get(timeout=160) != i:
                    raise RuntimeError("bad job")
                ct = time.process_time()
                t = time.monotonic()
                reason = ""
                a = dict(prefill=0, ids=[], time=0.0, accepted=0, steps=0, guesses=0)
                if len(known[key]) < len(x) / 16000 * 0.75:
                    reason = "weak_draft"
                if not reason:
                    try:
                        a = generate(
                            n, prompt(f), known[key], span=int(os.getenv("SPAN", 12)),
                            prefilled=fences[i % 2], adaptive=os.getenv("ADAPTIVE_SPAN")=="1"
                        )
                        reason = rejection(a, float(os.getenv("MIN_ACCEPT", ".75")))
                        if not reason and short_check:
                            reason = veto(tokenizer.decode(known[key], skip_special_tokens=True),
                                          tokenizer.decode(a["ids"], skip_special_tokens=True),
                                          len(x) * 1000 // 16000)
                    except (AssertionError, ArithmeticError) as err:
                        reason = "fallback: " + str(err)
                        n.runtime.clear_kv_cache(False)
                fences[i % 2].set()  # weak or failed drafts must release the encoder too
                signal(
                    "native",
                    cpu=time.process_time() - ct,
                    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    i=i,
                    key=key,
                    start=t,
                    wall=time.monotonic() - t,
                    fallback=bool(reason),
                    why=reason,
                    prefill=a["prefill"],
                    name=key,
                    ids=a["ids"],
                    time=a["time"],
                    accepted=a["accepted"],
                    steps=a["steps"],
                    guesses=a["guesses"],
                )
                reply.put((i, reason))
        if enc:
            length = len(schedule) * rounds
            for j in range(max(0, length - 2), length):
                completed(j)


if __name__ == "__main__":
    mp.set_start_method("fork")
    q = mp.Queue(maxsize=2)
    ready = mp.Queue()
    go = mp.Event()
    fds = [os.memfd_create("moss-stage") for _ in range(2)]
    reply = mp.Queue(maxsize=2)
    fences = [mp.Event(), mp.Event()]
    ps = [
        mp.Process(target=work, args=(e, q, ready, go, fds, reply, fences))
        for e in [False, True]
    ]
    for p in ps:
        p.start()
    try:
        for p in ps:
            for t in range(60):
                if any(worker.exitcode is not None for worker in ps):
                    raise RuntimeError("initialization")
                try:
                    ready.get(timeout=1)
                    break
                except __import__("queue").Empty:
                    pass
            else:
                raise RuntimeError("timeout")
        signal(
            "start",
            opts={
                k: os.getenv(k, "")
                for k in [
                    "ENC_THREADS",
                    "BACKEND",
                    "NMASK",
                    "MQ_SPIN",
                    "SPAN",
                    "LAG",
                    "FENCE_PREFILL",
                    "ADAPTIVE_SPAN",
                    "FAST_PREFILL",
                    "FAST_STEP",
                    "TILE_STYLE",
                    "TILE_ROWS",
                    "TILE_COLS",
                ]
            },
            mode=mode,
            rounds=rounds,
            audio=sum(len(audio[k]) / 16000 for k in schedule) * rounds,
        )
        go.set()
        while any(p.is_alive() for p in ps):
            if any(p.exitcode not in (0, None) for p in ps):
                raise RuntimeError([p.exitcode for p in ps])
            time.sleep(0.4)
        assert all(p.exitcode == 0 for p in ps)
    finally:
        for p in ps:
            if p.is_alive():
                p.terminate()
            p.join()
