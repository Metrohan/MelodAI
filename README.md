# MelodAI 2.0 alpha

MelodAI is a local MIDI composition studio. Generate short variations with a prompt or musical controls, preview them on a piano roll, and use A/B comparisons to teach the studio how to rank future candidates.

![MelodAI Studio showing a four-bar piano and violin composition](docs/assets/studio.png)

## Run the studio

From the project directory, with [uv](https://docs.astral.sh/uv/getting-started/installation/) installed:

```sh
uv sync --locked --no-dev --python 3.12
uv run --locked --no-dev melodai-studio
```

Open [MelodAI Studio](http://127.0.0.1:8877). Pick **Generate variations** to save four candidates, then listen, vote, or download a MIDI file. The app runs offline after the Python packages are installed. Compositions and votes live in your local SQLite library. See the [studio guide](docs/PHASE_3_STUDIO.md) for changing its port or library location.

## Command line

```sh
uv run --locked --no-dev melodai "Melancholic piano and violin in A minor at 90 BPM for 8 bars" \
  --seed 42 --output .melodai-output
```

Choose a new destination directory. It receives the MIDI files and a manifest of resolved controls, seed and score events. The [library guide](docs/PHASE_2_PERSONALIZATION.md) shows how to import this set, record A/B votes and rank candidates from the command line.

## Alpha scope

The current CPU engine uses composition rules and a limited English prompt vocabulary. Supported controls include 4/4, four to eight bars, 40 to 240 BPM, four scales and up to four parts. A/B feedback changes candidate ranking. The evaluation measures MIDI controls and learning from a simulated preference. Human listening results are pending.

- [Evaluation and reproducibility](docs/PHASE_4_EVALUATION.md)
- [Alpha release notes](docs/ALPHA_RELEASE_NOTES.md)
- [Legacy audit](docs/LEGACY_AUDIT.md) and [original LSTM project](https://github.com/Metrohan/MelodAI/tree/7a66dc1af675461f3e01acc2eb7e7767ae5668da)
- [MIT license](LICENSE)

Run the local checks with `uv run --locked pytest` and `uv run --locked ruff check src/melodai tests benchmarks`.
