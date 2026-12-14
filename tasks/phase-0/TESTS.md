# Phase 0 verification

- Syntax compilation of all six source modules passed on stock Python 3.14.10.
- Stock Python CLI startup failed on missing `music21`. The project declares dependencies but supplies no historical lock.
- Isolated legacy dependencies resolved on Python 3.12.15 using `tensorflow-cpu==2.21.0 music21==10.5.2 tk==0.1.0`. Full observed version list is in `legacy-recovery.freeze.txt`. The PyPI `tk` package is incidental to the legacy requirements. Tkinter comes from the Python/OS runtime.
- Unchanged CLI without the hardcoded dataset path exited with `FileNotFoundError`.
- Unchanged CLI with a synthetic fixture finished 150 epochs and five rated samples. One run took 30.08 s and peaked at 667,020 KiB RSS on Intel i5-12450H restricted to two logical CPUs. All six exports parsed with four tracks including conductor. Each musical track recorded 64, 27 and 96 raw Note On events, respectively. Candidate 1 received the highest rating and its raw melody pitch sequence matched the final file, whose bytes differed. The external player delivered six stubbed calls.
- With no display the GUI failed in Tk as expected. A withdrawn desktop window created six widgets and ran the real generate handler with a stubbed info dialog and opener. It produced a MIDI and 64-note melody with zero optimizer steps. The threaded button, real playback and rating/Save interaction were outside this smoke test.
- No modern inference, training or human preference measurements. Static research and proposed measurements are distinguished in docs.

## Reproduce the CPU smoke

Run in an external scratch directory with the pinned source checkout. Use Linux x86-64, Python 3.12.15 and the resolved dependency list. The venv `python` is used below. A working Tcl/Tk runtime is needed for the GUI only.

```sh
repo=/absolute/path/to/MelodAI
smoke_dir=$(mktemp -d)
cd "$smoke_dir"
mkdir -p path/to/your/midi/dataset bin
printf '#!/bin/sh\nprintf "opened %%s\\n" "$1"\n' > bin/xdg-open
chmod +x bin/xdg-open
python - <<'PY'
from music21 import instrument, note, stream

score = stream.Part()
score.insert(0, instrument.Piano())
pitches = (60, 64, 67, 69, 67, 64, 62, 65)
for i in range(96):
    score.append(note.Note(pitches[i % len(pitches)], quarterLength=0.5))
score.write("midi", fp="path/to/your/midi/dataset/original.mid")
PY
printf '3\n5\n4\n2\n1\n' | env PATH="$smoke_dir/bin:$PATH" CUDA_VISIBLE_DEVICES='' \
  TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=1 OMP_NUM_THREADS=2 \
  python "$repo/src/main.py"
```

Check that all six MIDI files parse. Check the best-candidate relationship on raw MIDI Note On events. music21's score parser may split a sustained note at bar boundaries, so the number returned by `flatten().notes` can exceed the original number of MIDI note starts.
