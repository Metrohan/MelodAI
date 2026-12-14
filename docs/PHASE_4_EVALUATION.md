# Phase 4 · Evaluation and optimization decisions

This checkpoint evaluates three questions. Do exported MIDI files honor the controls defined by the app? How does the original LSTM behave on comparable fixtures? Does learned ranking carry a known simulated preference to candidate sets that were not used for training?

## MIDI control adherence

The rule-based engine was run on the existing frozen set of 24 supported English prompts, three seeds and four variations per batch. All 288 exported MIDI files passed the six checks. The checks inspect the actual MIDI events for requested tempo, key, fixed meter, instrument programs, total duration and scale membership. Modal key checks use both the relative major key signature and the exported mode metadata. Tempo tolerance is 0.01 BPM. The fixture set stays within the documented prompt vocabulary.

For the matched comparison, the legacy CLI used the original `7a66dc1` source, the recovered environment, seed initialization and three different synthetic 96-note fixtures. It trained for 150 epochs per fixture and its scripted ratings selected the final melody. The modern engine used seed 42 and its first candidate for the same three intended briefs. The old CLI received a monophonic input conveying the key and melody material, with its native hardcoded arrangement. It had no interface for the remaining prompt controls. Listening quality cannot be inferred from this compatibility comparison.

| Export check | Legacy LSTM, matched cases | Rules, matched cases | Rules, full fixture set |
| --- | ---: | ---: | ---: |
| Tempo | 0/3 | 3/3 | 288/288 |
| Key | 3/3 | 3/3 | 288/288 |
| Meter | 3/3 | 3/3 | 288/288 |
| Instruments | 0/3 | 3/3 | 288/288 |
| Duration | 0/3 | 3/3 | 288/288 |
| Scale | 0/3 | 3/3 | 288/288 |
| All six | 0/3 | 3/3 | 288/288 |

| Descriptive mean, matched cases | Legacy LSTM | Rules |
| --- | ---: | ---: |
| Unique pitches | 12.67 | 10.67 |
| Pitched notes per beat | 2.36 | 1.27 |
| Peak polyphony | 4.00 | 3.00 |
| Scale membership | 93.4% | 100% |
| Offbeat onset share | 67.6% | 9.7% |
| Repeated melodic interval trigrams | 55.7% | 0.0% |
| Consonant simultaneous onset pairs | 84.9% | 91.7% |

Intervals and trigram counts are computed on raw note starts. Polyphony counts concurrently active MIDI notes, excluding channel 10 (zero-based channel 9). The legacy percussion part may use a pitched program and therefore affect that column. Simultaneous-onset consonance is a pitch-interval proxy. It does not score harmonic progression or creative quality.

## Frozen-pool personalization

The original modern generation engine was held fixed. B used neutral candidate order, C used an explicit ranking prior favoring density, and D learned from comparisons regularized toward the same prior. C's profile was a ranking prior. The current app does not use it to change the generator or prompt. The simulated listener favors density and offbeats and penalizes large leaps. The ranker saw 44 decisive training comparisons from eight prompts. Eight disjoint prompts supplied 40 decisive held-out judgments and eight held-out ties. The harness excluded ties from accuracy, randomized A/B sides and reused the same MIDI candidates across policies.

| Policy | Correct decisive comparisons | Accuracy |
| --- | ---: | ---: |
| B · Neutral | 17/40 | 42.5% |
| C · Explicit prior | 21/40 | 52.5% |
| D · Explicit prior plus learned ranking | 36/40 | 90.0% |

| Contrast | Difference | 95% prompt-cluster bootstrap interval |
| --- | ---: | ---: |
| C vs B | +10.0 pp | −18.42 to +40.48 pp |
| D vs B | +47.5 pp | +27.5 to +64.1 pp |
| D vs C | +37.5 pp | +15.91 to +55.0 pp |

Intervals summarize sensitivity to resampling eight synthetic holdout prompts with 2,000 fixed-seed draws. Pairs within each prompt stay together. The sample has one simulated listener whose preference function uses ranker-known features. This supports a mechanical learning check. Human preference, effect size and musical quality require a blinded listening pilot with actual listeners. See the [pilot protocol](PHASE_2_PERSONALIZATION.md#proposed-listening-pilot).

## Resource decision

On the local i5-12450H, phase1_cpu.py measured **3.067 ms p95** for four rule candidates including in-process MIDI encoding and excluding disk and CLI startup. Process peak RSS was **20,708 KiB**. The legacy CPU pipeline spent **23.272–24.728 s per fixture** including process startup, fresh training, generation, ratings and export. Peak RSS was **623,824–626,036 KiB** with two logical CPUs assigned. These are different workload boundaries.

Keep the current CPU path. These measurements leave no latency or memory reason to add ONNX or quantization to the shipped generator. The optional neural path still lacks an admitted model, so comparison of neural runtimes and the GTX 1650 trial remain future validation. [Phase 1 model results](PHASE_1_GENERATION.md).

## Reproduce

```sh
uv run --locked python benchmarks/phase4_evaluate.py
uv run --locked python benchmarks/phase1_cpu.py
```

To include the legacy comparison, run the replay using the isolated interpreter described in the [legacy recovery procedure](../tasks/phase-0/TESTS.md). Choose a new scratch path:

```sh
legacy_results="$(mktemp -d)/legacy"
"$legacy_python" benchmarks/phase4_legacy.py "$PWD" "$legacy_results"
uv run --locked python benchmarks/phase4_evaluate.py --legacy-results "$legacy_results"
```

`legacy_python` is the absolute path to the interpreter with the legacy dependencies. The runner is for Linux x86-64 and uses `taskset` and GNU `time`. It checks that the tracked legacy source matches the pinned tree. It initializes Python/NumPy/TensorFlow seeds, disables oneDNN optimization in the replay and caps CPU affinity. It does not claim deterministic bytes across hardware or dependency revisions. MIDI files and raw replay logs stay outside the repository.
