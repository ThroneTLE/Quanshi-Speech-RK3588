# Short utterance latency on RK3588

Three local clips (2.88, 3.36 and 4.50 seconds). Source audio, reference text and token IDs are excluded. A resident CPU encoder and V2b + CPU draft run in parallel. RKLLM W8A8 uses a model built for three NPU cores. Draft span 12, MIN_ACCEPT 0.75. The decoder rejects sustained low acceptance early. On rejection the CPU runs a fresh full-window Q8 pass from source audio. Recording stays on. Normal MOSS jobs are held for this isolated run.

| Clip | Extra Mel frames | Candidate stage (s) | Decision | Recheck (s) | Total (s) |
|---|---:|---:|---|---:|---:|
| A | 100 | 3.673 | early reject | 18.661 | 22.334 |
| B | 100 | 3.729 | 9/16, reject | 18.547 | 22.275 |
| C | 100 | 4.225 | early reject | 18.933 | 23.158 |
| A | 800 | 7.119 | early reject | 18.385 | 25.503 |
| B | 800 | 6.683 | 11/13, accept | 0 | 6.683 |
| C | 800 | 7.746 | early reject | 19.503 | 27.249 |

All six final text strings matched archived full-window Q8 outputs after rechecking five. A rejected question had turned into a negative statement. Agreement with Q8 does not establish agreement with human speech. Timings start with decoded PCM and exclude speech endpoint detection, queueing, model load, durable writes and browser refresh. Early rejection times are not complete transcripts. Small targeted sample, one pass per configuration.

The isolated runner always re-encodes full context on fallback. Do not enable shortened-feature reuse in the generic queue.
