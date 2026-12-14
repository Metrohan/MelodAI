# MelodAI 2.0 alpha 1

A local preview of the redesigned MIT-licensed MIDI composition studio.

## Included

- Browser piano roll, synth preview, four seedable variants and MIDI export.
- Explicit controls for tempo, key, scale, instruments and passage length.
- Local SQLite history, A/B preference collection and feature-based ranking.
- Terminal generation and library management.
- Reproducible benchmarks against the original LSTM and a simulated preference on unseen prompts.

## Limitations

The default engine composes with rules on CPU. It recognizes a bounded English vocabulary. The alpha has no approved neural adapter, multimeter generation or note editing. Its browser audio is an approximate preview of the score. Human evaluation of preference lift and listening quality is still open.

The original LSTM source lives at the historical commit in the [legacy audit](LEGACY_AUDIT.md). Use the [studio guide](PHASE_3_STUDIO.md) to launch a local instance and the [evaluation report](PHASE_4_EVALUATION.md) for benchmark methods and results.
