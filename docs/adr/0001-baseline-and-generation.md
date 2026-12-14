# ADR 0001 · Baseline and generation

**Status** Proposed, 2026-12-14.

**Problem and decision.** Preserve the runnable legacy baseline at `7a66dc1` and keep an explicit generation adapter contract. Start with an authored, seedable rule engine. Evaluate Text2MIDI first as an optional research adapter, then screen NotaGen-small and MIDI-RWKV. Keep MIDI-GPT for separately licensed research.

**Alternatives.** Adopting the LSTM directly carries the pitch-only interface and untrained GUI. Requiring a modern checkpoint introduces first-run downloads, an extra runtime and redistribution questions. Training a new model needs data and compute before the preference hypothesis can be tested.

**Cost and licensing.** Rule generation uses bounded CPU work and no weights. An optional model adds medium integration work for tokenizer pinning, preprocessing and transcoding, and 140 MB to over 2 GB of raw FP32 weights for the studied short list. Approve code, model and dataset terms separately.

**Verification.** Require reproducible rule export, original A1 replay on the synthetic fixture, and an eligible adapter passing [hardware, constraint and quality gates](../MODEL_COMPARISON.md#hardware-validation-gate). Record and publish the measured choice only after approval.
