# Phase 1 · Generation engine

## Working path

The `melodai` console command and `python -m melodai` are the packaged entry points. The CLI normalizes prompt controls, validates a generation request, runs up to eight seeded candidates, and writes MIDI and a versioned manifest. The generator interface accepts a request and candidate seed, and yields a typed score. Candidate validation checks request metadata, scale membership, duration and legal events. The default engine `rules-v1` uses two to four musical roles: melody, sustained harmony and optional supporting voices. A single selected instrument yields a melody track.

Supported controls are 40–240 integer BPM, 4–8 bars in fixed 4/4, major, natural minor, Dorian and Mixolydian, and up to four of piano, electric piano, guitar, bass, violin, cello and flute. Mood words select rhythmic pattern families. Command-line controls override the corresponding parsed fields. Unknown wording outside this vocabulary is ignored, so inspect the resolved request in the manifest. For modal scores, MIDI uses the relative major signature and records the requested tonic/mode in a text event and in the manifest.

Canonical note times are integer ticks at 480 PPQ. MIDI track channels are distinct and melodic. MIDI Note Off is ordered before repeated-pitch Note On at the same tick. Bytes are identical for repeated requests with the locked environment and same engine version. Request controls, seed, score events and MIDI digests make exports auditable. No file is loaded from the network during generation. Only Mido and its packaging dependency accompany the built application.

## CPU and tokenization results

On the i5-12450H local development machine, Python 3.12.15, the in-process benchmark generated and serialized **288 MIDI candidates** in 72 four-candidate batches. All 72 batches produced four distinct byte sequences. Measured p50/p95/max were **1.891 / 3.850 / 4.657 ms per batch**, median file size 454 bytes and process peak RSS 20,232 KiB. This measures generation and serialization without disk I/O or CLI startup. It does not measure audible quality or user preference.

MidiTok 3.1.1/Symusic 0.6.0 was evaluated on one seeded candidate per 24 prompts. The test includes simple monophonic pieces and polyphonic multitrack arrangements. All three codecs reconstructed pitch, program, note count, onset and duration on this grid, with a maximum velocity quantization error of 2. Each matched 4/4 in all 24 fixtures. None supplies canonical application tempo as a guaranteed exact control.

| Codec | Vocabulary | Median / max tokens per bar | Max onset/duration error | Max tempo error |
| --- | ---: | ---: | ---: | ---: |
| REMI+ | 518 | 31.65 / 57.00 | 0 ticks | 3.23 BPM |
| TSD | 485 | 29.65 / 55.00 | 0 ticks | 3.23 BPM |
| Structured | 445 | 32.50 / 61.88 | 0 ticks | 120.00 BPM |

Keep the exact tempo and score metadata in canonical events. Keep REMI+ for the first model-owned bar-aware tokenizer comparison and retain TSD as a shorter-stream candidate. These results concern generated grid fixtures. Expressive timing, mixed meter, long rests, same-program track separation and held-out corpus BPE remain unmeasured. Upstream adapters use their own exact tokenizers. [MidiTok documentation](https://miditok.readthedocs.io/en/latest/tokenizations.html).

## Pretrained candidate screening

- **Text2MIDI.** Main artifacts include a 902 MB Torch checkpoint and a pickle containing MidiTok and NumPy objects. A separate automated Safetensors conversion branch addresses the tensor file while retaining the serialized vocabulary. Pin a trusted, data-only representation of the matching vocabulary and verify token ID parity before integration. Model-card Apache-2.0 and corpus provenance are separate review items. Inference was not run locally. [Main artifacts](https://huggingface.co/amaai-lab/text2midi/tree/main), [conversion branch](https://huggingface.co/amaai-lab/text2midi/tree/refs%2Fpr%2F1), [model card](https://huggingface.co/amaai-lab/text2midi).
- **NotaGen-small.** Official upstream lists a 1.32 GB .pth for the small variant. Research input/output uses ABC, with different conditioning from the requested app contract. No inference benchmark in this phase. [Weights](https://huggingface.co/ElectricAlexis/NotaGen/tree/main).
- **MIDI-RWKV.** The base is packaged as a .pth with a native research workflow and separate source provenance concerns. No inference benchmark in this phase. [Official repository](https://github.com/christianazinn/MIDI-RWKV).
- **Metacreation MIDI-GPT.** Code MIT, official gated weights subject to non-commercial research terms. No gated weights requested or downloaded. [Upstream releases](https://github.com/Metacreation-Lab/MIDI-GPT/releases).
- **Stavion Colquitt MIDI GPT LM3.** Distinct from the Metacreation model. Publisher declares MIT code/weights and Lakh MIDI training. CPU research trial uses the official [pinned snapshot](https://huggingface.co/Stavion-Colquitt/MIDI-GPT-LM3/tree/127cc7267b0857119121b13cf51a9d0581a34b77), 18.2M parameters, Safetensors and a JSON tokenizer. Source composition rights remain unverified for redistribution. The trial does not select a shipping adapter.

### LM3 CPU trial and disposition

The reference application produced **12 parseable MIDI candidates** across three baseline prompts. Each request used four seeds (3–6), a 192-token cap per candidate, top-k 50, temperature 0.9, PyTorch 2.15.0 CPU and Safetensors 0.8.0. LM3 receives tempo bins, key and instrument families. It has no requested-bar token. The benchmark assesses the untouched output against application controls to identify required adapter work. It checks for the onset of the final requested bar and rejects notes extending beyond the requested bar count. It includes runtime and model load in each wall time.

| Request | Wall time for four | Peak RSS | Passed every control |
| --- | ---: | ---: | ---: |
| 72 BPM, C major, piano, 4 bars | 24.645 s | 456,536 KiB | 0/4 |
| 90 BPM, A minor, piano/violin, 8 bars | 23.321 s | 451,132 KiB | 0/4 |
| 40 BPM, Eb major, violin/bass, 4 bars | 21.959 s | 451,452 KiB | 0/4 |

Exact tempo passed 0/12, requested program combination 4/12, full scale adherence 6/12, length window 1/12 and 4/4 passed 12/12. The model is light enough to run locally in this test, but this reference generation is insufficient for strict composition controls. No neural adapter ships in the development preview. GTX 1650 and listener verification remain pending. Use the rule generator to begin assessing preference learning with the same candidate-pool protocol once Phase 2 starts.

Reproduce the rules with `uv run --locked python benchmarks/phase1_cpu.py` and the codecs with `uv run --locked --group research python benchmarks/midi_codec_comparison.py`. The standalone [LM3 benchmark](../benchmarks/lm3_reference.py) runs the reviewed snapshot's local entry point in a separate research environment with PyTorch CPU, MidiTok and Safetensors. It verifies the revision and artifact SHA-256 before launch. The rule, codec and LM3 timings measure different workloads and should not be treated as a timed quality comparison.
