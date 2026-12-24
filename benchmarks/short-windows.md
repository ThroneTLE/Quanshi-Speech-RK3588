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

## Candidate screening

Same three clips, one pass per pair. Elapsed seconds include draft generation in parallel with encoding. Rejected candidates are not committed or rechecked in this offline parameter sweep. Only B survived the guard, with matching full-window text, for the first three rows.

| Tail frames / span | A | B | C | Text equal to Q8 before filtering | Direct passes |
|---|---:|---:|---:|---:|---:|
| 250 / 4 | 4.470 | 4.319 | 4.235 | 2/3 | 1/3 |
| 450 / 4 | 5.323 | 5.454 | 6.556 | 2/3 | 1/3 |
| 550 / 6 | 5.916 | 5.693 | 6.257 | 1/3, C aborted | 1/3 |
| 100 / 3 | 3.785 | 3.580 | 5.062 | 1/3 | 0/3 |

C was sometimes correct despite low acceptance. A had an incorrect candidate with 70% acceptance. Lowering the threshold to chase latency risks letting wrong outputs through. These are parameter selection clips, not a held-out estimate.

## Separate short-clip check

The 250-frame tail and span 4 were selected on A/B/C, then evaluated once on 12 pre-existing synthetic Mandarin clips (44.088 s). These clips have previously been used for general engine work. Parallel CPU draft generation and CPU acoustic encoding feed the three-core RKLLM decoder. 11 of 12 passed the guard. All 11 accepted strings exactly matched the respective full-window Q8 transcripts. The rejected string differed only in final punctuation. This does not validate human-level semantics or difficult meeting audio.

Median time for direct passes was 4.524 s (range 3.041–5.344 s). The rejected candidate took 4.607 s before any recheck. No rejected output was saved as final. These times exclude endpointing, queueing, database writes, display and rejected-clip rescue.


## Far-field stress check

Nine previously examined hard single-microphone clips, 3.24–12.06 s. Same 250/4 policy. Two passed (6.965 and 9.885 s), both exact text matches to the per-clip Q8 baseline. Six candidates were low acceptance, one was rejected early. Four of the six completed low-acceptance texts also matched Q8 exactly. Median candidate-stage time across the nine attempts was 6.590 s, excluding rechecks. No private samples or text are included. Do not use these data to estimate overall meeting accuracy.


## Adaptive span pilot

ADAPTIVE_SPAN=1 limits a proposal to the matching suffix length plus one, capped by SPAN. Default off. The goal is to avoid speculative work far beyond a weak alignment point. This changes the acceptance denominator, so a higher pass count cannot by itself establish better accuracy.

With tail 250, span cap 4, unchanged 75% threshold and one replay each, the three selection clips went from 1 direct pass to 2. Both matched Q8 at 4.505 and 6.098 seconds. The difficult nine went from 2 to 4 direct passes (4.680, 6.612, 7.350, 9.937 s). Two were exact text matches. One omitted a repeated syllable and another differed on an uncertain acronym. The short question that inverted polarity at tail 100 was preserved here. These are previously seen clips. Do not auto-commit these candidates without separate semantic testing and fallback.

## Short boost comparison

The same six previously passing clips using tail 250, adaptive span cap 4 and the additional guard took 38.230 s under automatic clocks and 32.253 s on the first boosted pass (15.6% less summed candidate time). Two recent clips took 2.988 and 4.616 s boosted; repeats took 3.912 and 4.861 s. A third hard clip failed the acceptance check at 3.977 s before fallback. Boost temporarily selected performance governors on both big CPU clusters, DMC and NPU together. Automatic settings were restored after testing. No individual governor contribution, energy gain, general accuracy improvement or display latency can be inferred from this small selected comparison.


## Full-context CPU control

One real 4.50 s clip (R) and a 3.12 s synthetic clip (S). Repeated the real clip, alternating thread order. All six results within each clock setting had identical text, speaker sequence and timestamps to the first result on the same clip. Three threads used CPUs 5–7; four used 4–7. Time excludes load and UI. This only measures two distinct inputs.

| Governors | 3 threads R/S/R (s) | 4 threads R/S/R (s) | Reduction in summed time |
|---|---|---|---|
| automatic | 19.656 / 16.872 / 14.280 | 16.611 / 15.237 / 13.309 | 11.1% |
| short performance boost | 12.754 / 12.287 / 12.751 | 10.082 / 9.612 / 10.046 | 21.3% |

The boost settings cover CPU, DMC and NPU governors; no NPU inference ran inside the CPU benchmark. No claim about board-level power.

### DMC-only check

With only the DRAM controller temporarily set to performance, 3-thread R/S/R took 17.056 / 12.422 / 12.984 s. Four threads took 11.808 / 9.972 / 10.413 s (32.193 s combined, compared with 45.157 s automatic or 29.740 s under the broader boost). Outputs matched within the trial. System load and run order varied. Restore automatic governors after measurement. Do not assume an energy saving from latency alone.

## Three-order replay with mandatory full CPU re-encoding

Three previously seen clips, three permutations, 250-frame tail, adaptive span cap 4, threshold 0.75, additional short-turn veto enabled. Temporary performance clocks. All nine outputs after fallback were byte-equal in text to the corresponding archived Q8 results. This is a consistency check on three development samples. Full Q8 itself made a technical-term error on A.

| Clip | First result (s) | Second (s) | Third (s) | Path |
|---|---:|---:|---:|---|
| A | 20.653 | 20.974 | 20.647 | All rejected at 6/10. Complete CPU rechecks took 16.737, 16.973 and 16.856 s. |
| B | 2.931 | 3.813 | 3.880 | All accepted at 9/11 |
| C | 4.759 | 4.782 | 4.905 | All accepted at 10/13 |

Median across attempts 4.782 s. The second-phase rechecks on A dominate tail latency. No speech endpoint, queue, browser or durable-write time is included. No private text is published.


## RKLLM affinity regression

RKLLM on this board left the caller bound to CPU 5 after decoding. In a single-process pipeline this affected the CPU fallback and the next clip. Forced full rechecks under identical boost on two clips took 17.125 and 16.676 s with this mask, versus 9.696 and 10.056 s after allowing CPUs 4–7 again. Average busy CPU cores during recheck rose from 2.15/2.27 to 3.83/3.83. The rechecks reproduced the archived texts. The isolated runner now restores the caller mask on both success and failure. Separate encoder and decoder processes do not share thread affinity.

### Matched replay after restoring the CPU mask

Same three clips and order as the previous three-order replay, temporary performance governors, 250-frame tail and adaptive span 4. All 9 final texts again matched the archived Q8 strings.

| Clip | Round 1 s | Round 2 s | Round 3 s | Route |
|---|---:|---:|---:|---|
| A | 12.270 | 12.208 | 12.303 | full fresh Q8 fallback |
| B | 3.358 | 2.563 | 2.576 | passed |
| C | 3.331 | 3.451 | 3.365 | passed |

Summed per-clip compute times 87.344 to 55.425 seconds (36.5% reduction); median 4.782 to 3.365 s. Excludes endpoint detection, queue wait, model load, writes, UI and human review. These three repeated development clips cannot validate a general latency guarantee.

## Retest with all safeguards and CPU mask restoration

The same 12 synthetic clips, tail 250, adaptive cap 4, boost, mandatory full-window rescue, and short-turn checks. Nine direct accepts (2.395–3.016 s), two low-acceptance rechecks and one timing veto. The rechecked totals were 12.354, 12.381 and 13.456 s. All 12 final texts matched Q8, including three computed by Q8 fallback. Earlier 11/12 direct-pass screening used different guards. This measures inference only, not capture, queueing or the UI.
