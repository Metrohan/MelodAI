import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

from melodai.generation import generate_candidates
from melodai.intent import Request, parse_prompt
from melodai.midi import encode_midi
from melodai.score import PROGRAMS, SCALES, TICKS_PER_BEAT


def new_output(directory: Path, files: dict[str, bytes]) -> None:
    directory.mkdir()
    written = []
    try:
        for name, content in files.items():
            path = directory / name
            with path.open("xb") as handle:
                written.append(path)
                handle.write(content)
    except OSError:
        for path in reversed(written):
            path.unlink(missing_ok=True)
        try:
            directory.rmdir()
        except OSError:
            pass
        raise


def compose(request: Request, count: int, output: Path) -> None:
    files = {}
    entries = []
    for index, candidate in enumerate(generate_candidates(request, count=count), start=1):
        name = f"candidate-{index:02}.mid"
        data = encode_midi(candidate.score)
        files[name] = data
        entries.append(
            {
                "file": name,
                "seed": candidate.seed,
                "engine": candidate.engine,
                "midi_sha256": hashlib.sha256(data).hexdigest(),
                "score": asdict(candidate.score),
            }
        )
    manifest = {
        "schema_version": 1,
        "ticks_per_beat": TICKS_PER_BEAT,
        "meter": [4, 4],
        "request": asdict(request),
        "candidates": entries,
    }
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    new_output(output, files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate seedable MIDI compositions locally.")
    parser.add_argument("prompt", help="English musical prompt using supported controls")
    parser.add_argument("--output", type=Path, required=True, help="new destination directory")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--count", type=int, default=4)
    parser.add_argument("--tempo", type=int, metavar="BPM")
    parser.add_argument("--key", dest="tonic", help="tonic, e.g. F# or Bb")
    parser.add_argument("--scale", choices=SCALES)
    parser.add_argument("--instrument", action="append", choices=PROGRAMS)
    parser.add_argument("--bars", type=int)
    args = parser.parse_args(argv)

    try:
        request = parse_prompt(
            args.prompt,
            bpm=args.tempo,
            tonic=args.tonic,
            scale=args.scale,
            instruments=tuple(args.instrument) if args.instrument else None,
            bars=args.bars,
            seed=args.seed,
        )
        compose(request, args.count, args.output)
    except FileExistsError:
        parser.exit(2, f"melodai: output already exists: {args.output}\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"melodai: {error}\n")
    print(
        f"Wrote {args.count} MIDI candidate(s) and manifest.json to {args.output}", file=sys.stdout
    )
    return 0
