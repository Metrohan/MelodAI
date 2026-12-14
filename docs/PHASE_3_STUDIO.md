# Phase 3 · MelodAI Studio

Run from the repository:

```sh
uv sync --locked --python 3.12
uv run --locked melodai-studio
```

Open [the local studio](http://127.0.0.1:8877). A fresh library opens with playable example variations. Press **Generate variations** to save your own four candidates. Pick a variation to inspect its piano roll, start browser audio with the play button, and download the selected MIDI. Use **Compare** to audition any two saved variations and submit a preference, tie or skip. The saved library and ranking reload from the same SQLite database as the CLI.

Run with `--port 8878` if the default address is in use. Use `--db /path/to/library.sqlite3` to try a separate library. A demo preview only reads generated example data until the user saves a generated batch. Download writes through the browser. Synth voices are lightweight Web Audio previews. The MIDI contains program and timing metadata for DAW playback.

## Implementation

A Python loopback HTTP process serves the bundled HTML, CSS and JavaScript and uses the same score builder, exporter and SQLite ranker as the CLI. This keeps the preview in the existing Python package with no new runtime dependencies, build step, CDN or audio asset download. The generate route limits payload size and permits one generation in flight. Write routes require the exact local browser origin. All routes check the loopback Host header. Clients cannot choose filesystem destinations through the API. The database path is an explicit server startup option.

The present studio supports auditioning and candidate selection. Note editing, user-facing profile controls, audio export, and human listening-quality evaluation are separate work.

## Verification

Twenty-four pytest checks passed, including three real loopback integration tests. Chromium browser automation verified the fresh demo, generation, score rendering, Web Audio playback and playhead, A/B persistence across reload, MIDI download and a narrow portrait layout without horizontal overflow. Browser audio was exercised with a muted headless browser. Audible playback quality remains for the owner review.
