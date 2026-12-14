"""Measure an independently reviewed LM3 reference checkout against strict controls."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from time import perf_counter

from symusic import Score

from melodai.score import KEYS, PROGRAMS, SCALES

CASES = (
    ("C", "major", 72, ("piano",), "Piano", 4),
    ("A", "minor", 90, ("piano", "violin"), "Piano,Strings", 8),
    ("Eb", "major", 40, ("violin", "bass"), "Strings,Bass", 4),
)
REVISION = "127cc7267b0857119121b13cf51a9d0581a34b77"
ARTIFACT_SHA256 = {
    "model.safetensors": "db3c238e4c4b5e8abbcbfb3b1129f6d2285dcd13b90c35556ba04bb24ba4f022",
    "tokenizer.json": "5fa0ec180cc5bff744f35ab5128f6b0a5bb3845cbaceac29eaf53199c1f21e4d",
    "config.json": "88cefd53e34675d5f386bdba1d9c80222938ad50746e3a16abf646db1975138b",
    "model.py": "7c0c3dcaa9b34c6c6085a753c0d578dd502b08d68db5f66ae4c4769801a6b04c",
    "generate.py": "0b31c805277f5ace9b8437107c6adfb42bf57fe0ef21af5a23274b09a2b4ae46",
    "lm3_vocab.py": "6607ef60062957512e4244cba7b861564f485c0c531a241c3d115f6de72fb8e9",
}


def inspect_score(path, tonic, scale, bpm, instruments, bars):
    score = Score(path)
    tracks = [track for track in score.tracks if track.notes]
    active = [note for track in tracks if not track.is_drum for note in track.notes]
    scale_pitches = {(KEYS[tonic] + step) % 12 for step in SCALES[scale]}
    programs = sorted((int(track.program), bool(track.is_drum)) for track in tracks)
    actual = {
        "tempo": [round(event.qpm, 3) for event in score.tempos],
        "meter": [[event.numerator, event.denominator] for event in score.time_signatures],
        "programs": programs,
        "pitched_notes": len(active),
        "out_of_scale": sum(note.pitch % 12 not in scale_pitches for note in active),
        "bars_of_notes": round(score.end() / (4 * score.ticks_per_quarter), 3),
    }
    checks = {
        "tempo": bool(actual["tempo"])
        and all(abs(tempo - bpm) < 0.01 for tempo in actual["tempo"]),
        "meter": bool(actual["meter"]) and all(meter == [4, 4] for meter in actual["meter"]),
        "programs": programs == sorted((PROGRAMS[name], False) for name in instruments),
        "scale": bool(active) and actual["out_of_scale"] == 0,
        "length": bars - 1 < actual["bars_of_notes"] <= bars,
    }
    return {"actual": actual, "checks": checks, "all_pass": all(checks.values())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path, help="reviewed upstream snapshot")
    parser.add_argument("output", type=Path, help="new directory for research MIDIs")
    args = parser.parse_args()
    if (args.reference / "revision.txt").read_text().strip() != REVISION:
        parser.error("reference revision does not match the benchmark")
    for name, expected in ARTIFACT_SHA256.items():
        with (args.reference / name).open("rb") as artifact:
            if hashlib.file_digest(artifact, "sha256").hexdigest() != expected:
                parser.error(f"reference artifact digest mismatch: {name}")
    args.output.mkdir()
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    for index, (tonic, scale, bpm, instruments, families, bars) in enumerate(CASES):
        out = args.output / str(index)
        start = perf_counter()
        result = subprocess.run(
            [
                "/usr/bin/time",
                "-f",
                "%M",
                sys.executable,
                str(args.reference / "generate.py"),
                "--bpm",
                str(bpm),
                "--key",
                f"{tonic} {scale}",
                "--instruments",
                families,
                "--n",
                "4",
                "--tokens",
                "192",
                "--seed",
                "3",
                "--out",
                str(out),
            ],
            env=env,
            capture_output=True,
            text=True,
            check=True,
            timeout=150,
        )
        paths = sorted(out.glob("*.mid"))
        print(
            json.dumps(
                {
                    "case": index,
                    "wall_seconds": round(perf_counter() - start, 3),
                    "peak_rss_kib": int(result.stderr.strip().splitlines()[-1]),
                    "candidates": [
                        inspect_score(path, tonic, scale, bpm, instruments, bars) for path in paths
                    ],
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
