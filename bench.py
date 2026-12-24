"""Measure a local CLI in fresh-process mode. Never stores audio or output text."""
import argparse
import json
import statistics
import subprocess
import time
import wave


def measure(files, command, repeats=3, timeout=600):
    if repeats < 1 or timeout <= 0 or not command or not any("{wav}" in x for x in command):
        raise ValueError("need positive repeats, timeout and command containing {wav}")
    seconds = []
    for path in files:
        with wave.open(str(path), "rb") as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
                raise ValueError("require mono 16 kHz PCM16")
            n = w.getnframes()
            if not 0 < n <= 16000*600 or len(w.readframes(n)) != 2*n:
                raise ValueError("invalid duration or truncated WAV")
            seconds.append(n/16000)
    if not seconds:
        raise ValueError("empty input")
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        for path in files:
            result = subprocess.run([x.replace("{wav}", str(path)) for x in command],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    stdin=subprocess.DEVNULL, timeout=timeout)
            if result.returncode:
                raise RuntimeError(f"backend exited {result.returncode}")
        times.append(time.perf_counter()-start)
    total = sum(seconds)
    return dict(mode="fresh_process_per_clip", clips=len(seconds), audio_s_per_round=total,
                wall_s=times, median_speed=total/statistics.median(times),
                aggregate_speed=total*repeats/sum(times), slowest_round_speed=total/max(times))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wav", action="append", required=True)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    cmd = args.command[1:] if args.command[:1] == ["--"] else args.command
    print(json.dumps(measure(args.wav, cmd, args.repeat, args.timeout), indent=2))

