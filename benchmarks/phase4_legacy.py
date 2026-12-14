"""Replay the pinned legacy CLI on three generated, monophonic synthetic fixtures."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter

# Each ordered pitch pattern is repeated to form a 96-note user-owned fixture.
CASES = (
    ("calm piano in C major at 72 BPM for 4 bars", (60, 64, 67, 69, 67, 64, 62, 65)),
    (
        "melancholic piano and violin in A minor at 90 BPM for 8 bars",
        (69, 72, 76, 74, 72, 69, 67, 64),
    ),
    (
        "piano and flute in F# minor at 98 BPM for 8 bars",
        (66, 69, 73, 71, 69, 66, 64, 61),
    ),
)
SEED = 42
PINNED = "7a66dc1af675461f3e01acc2eb7e7767ae5668da"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("output", type=Path, help="new scratch directory for generated evidence")
    args = parser.parse_args()
    repo = args.repository.resolve()
    git = ["git", "-C", str(repo)]
    subprocess.run([*git, "diff", "--quiet", PINNED, "--", "src/"], check=True)
    args.output.mkdir()

    # Run a launcher in the same interpreter that has the legacy TensorFlow dependencies.
    # The original main.py, fixed relative dataset path and training loop are preserved.
    launcher = """
import subprocess
import sys
import runpy
from pathlib import Path
from music21 import instrument, note, stream
import tensorflow as tf

pattern = [int(x) for x in sys.argv[3:]]
source = stream.Part()
source.insert(0, instrument.Piano())
for i in range(96):
    source.append(note.Note(pattern[i % len(pattern)], quarterLength=0.5))
folder = Path("path/to/your/midi/dataset")
folder.mkdir(parents=True)
source.write("midi", fp=folder / "original.mid")
tf.keras.utils.set_random_seed(int(sys.argv[2]))
sys.path.insert(0, str(Path(sys.argv[1]).parent))
original_call = subprocess.call
def call(args, *pos, **kw):
    if args[0] == "xdg-open":
        return 0
    return original_call(args, *pos, **kw)
subprocess.call = call
runpy.run_path(sys.argv[1], run_name="__main__")
"""
    first_cores = sorted(os.sched_getaffinity(0))[:2]
    cpus = ",".join(map(str, first_cores))
    env = dict(
        os.environ,
        CUDA_VISIBLE_DEVICES="",
        TF_NUM_INTRAOP_THREADS="2",
        TF_NUM_INTEROP_THREADS="1",
        OMP_NUM_THREADS="2",
        TF_CPP_MIN_LOG_LEVEL="2",
        TF_ENABLE_ONEDNN_OPTS="0",
        PYTHONHASHSEED=str(SEED),
    )
    for index, (prompt, pitches) in enumerate(CASES):
        folder = args.output / str(index)
        folder.mkdir()
        start = perf_counter()
        with (folder / "output.log").open("w") as log:
            subprocess.run(
                [
                    "/usr/bin/time",
                    "-o",
                    "resources.txt",
                    "-f",
                    "%M",
                    "taskset",
                    "-c",
                    cpus,
                    sys.executable,
                    "-c",
                    launcher,
                    str(repo / "src/main.py"),
                    str(SEED),
                    *map(str, pitches),
                ],
                cwd=folder,
                env=env,
                input="3\n5\n4\n2\n1\n",
                text=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=150,
            )
        metadata = {
            "prompt": prompt,
            "wall_seconds": round(perf_counter() - start, 3),
            "peak_rss_kib": int((folder / "resources.txt").read_text().strip()),
        }
        (folder / "metadata.json").write_text(json.dumps(metadata) + "\n")
        print(json.dumps(metadata), flush=True)


if __name__ == "__main__":
    main()
