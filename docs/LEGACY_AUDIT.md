# Legacy repository audit

**Audit date** 2026-12-14\
**Repository** [Metrohan/MelodAI](https://github.com/Metrohan/MelodAI)\
**Baseline** [main at 7a66dc1af675461f3e01acc2eb7e7767ae5668da](https://github.com/Metrohan/MelodAI/tree/7a66dc1af675461f3e01acc2eb7e7767ae5668da)

## Repository snapshot

The clone exposed one remote branch, `main`, and no tags. Eleven commits are reachable, starting March 17, 2025. Latest commit on July 22, 2026 narrowed README claims via PR #1. GitHub API returned zero releases. GitHub connector issue search returned zero issues for `repo:Metrohan/MelodAI is:issue`. A removed `deeplearningdemo.py` is the only other filename found across reachable history. No tracked dataset, private profile, release binary or model checkpoint was present in reachable history. No remote state was written. Existing README states the project is on hold. [Commit history](https://github.com/Metrohan/MelodAI/commits/main/), [PR #1](https://github.com/Metrohan/MelodAI/pull/1).

```text
MelodAI/
├── .gitignore
├── LICENSE
├── README.md
├── requirements.txt
└── src/
    ├── agent.py
    ├── data_utils.py
    ├── main.py
    ├── model.py
    ├── smart_chords.py
    └── ui.py
```

There are six Python source modules, no tests, package/build metadata, lockfile, CI workflow, trained weights or training data. `.gitignore` excludes MIDI, `data/`, `models/` and HDF5 weights. Track names in the README include `src/gui.py` and `src/utils.py`, which are absent. The actual GUI entry point is `src/ui.py`. License is MIT. See [provenance and dependencies](LICENSING_REVIEW.md).

## Recovery and verification

| Test | Result |
| --- | --- |
| Python 3.14.10 syntax compilation | All six modules compile. Stock CLI fails on missing `music21`. |
| Isolated dependency environment | Python 3.12.15 x86-64, TensorFlow CPU 2.21.0, music21 10.5.2, NumPy 2.5.5, Keras 3.16.0, Tcl/Tk 9.0.4. See the [resolved package list](../tasks/phase-0/legacy-recovery.freeze.txt). This is a reconstructed environment. |
| Original CLI from an empty working directory | Expected failure at the hard-coded `path/to/your/midi/dataset`. |
| Original CLI with a self-authored 96-note synthetic input at that relative path | Completed 150 epochs, consumed five scripted ratings, produced five candidates and one final MIDI, exit 0. External opener was stubbed. A single run on an Intel i5-12450H restricted to two logical CPUs took 30.08 s wall and peaked at 667,020 KiB RSS. This is a smoke result, with training and import time included. |
| Export readback | All six artifacts parsed into three musical parts plus the MIDI conductor track. Raw Note On counts per musical track were 64, 27 and 96. Final output preserved the winning candidate's ordered melody pitches, and its bytes differed. The export re-arranges the melody with randomized parameters. |
| Tkinter verification | In a withdrawn desktop window, widget creation and the real generate handler worked, emitted `gui_generated.mid` and recorded zero optimizer steps. The message dialog and opener were stubbed. The threaded click path, real listening, rating modal and Save were not interactively exercised. No-display startup fails in Tk as expected. |

The exact test scenario and command sequence are in [TESTS.md](../tasks/phase-0/TESTS.md). Training reproduction depends on author-supplied source MIDI for a real comparison. No private dataset or archived checkpoint was supplied.

## Reuse and retirement

| Module | Reuse | Keep as baseline or replace in 2.0 |
| --- | --- | --- |
| `data_utils.py` | Use the MIDI input concept and tiny synthetic fixtures. | Preserve exact 32-pitch windows only for original baseline evaluation. Map modern input to tick-based notes, track metadata and controls. |
| `model.py` | Keep LSTM as A1 experimental reference. Replay via a stable environment and the same input. | Replace training-per-request and global randomness. Never ship a pretrained model claim before artifact verification. |
| `smart_chords.py` | Progression patterns and note lengths can inform authored fallback rules and fixtures. | Reimplement scale-derived chord qualities, selected meter and synchronized part lengths. Review percussion program/channel behavior. |
| `agent.py` | The feedback interaction is a product precedent. | Preserve the immediate-reward algorithm for historical reproduction. Replace it with a versioned local ranker and cold-start prior. |
| `main.py` | Retain the end-to-end path as a regression baseline. | Replace trusted path assumptions, fixed filenames, automatic desktop opening and training inside the generation flow. |
| `ui.py` | Retain workflow ideas: generate, listen, rate, export. | Isolate all future studio behavior from the generator and renderer. Replace the existing window and shared worker state. |

See [architecture and data flow](ARCHITECTURE_CURRENT.md) and [prioritized technical debt](TECHNICAL_DEBT.md).
