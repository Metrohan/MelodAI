import argparse
import json
import os
import sqlite3
from pathlib import Path

from melodai.library import Library
from melodai.preferences import FEATURES


def default_database() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "melodai" / "library.sqlite3"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Manage local compositions and listening feedback."
    )
    parser.add_argument("--db", type=Path, default=default_database(), help="SQLite library path")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("history", help="list imported composition batches")
    importer = commands.add_parser("import", help="import a Phase 1 manifest")
    importer.add_argument("manifest", type=Path)
    rank = commands.add_parser("rank", help="rank candidates in an imported batch")
    rank.add_argument("batch")
    rank.add_argument("--prior-only", action="store_true", help="use only explicit preferences")
    vote = commands.add_parser("vote", help="record an A/B comparison")
    vote.add_argument("batch")
    vote.add_argument("a", type=int)
    vote.add_argument("b", type=int)
    vote.add_argument("outcome", choices=("a", "b", "tie", "skip"))
    vote.add_argument("--event", help="custom idempotency key for a repeated comparison")
    export = commands.add_parser("export", help="write a saved candidate to a new MIDI file")
    export.add_argument("batch")
    export.add_argument("candidate", type=int)
    export.add_argument("destination", type=Path)
    profile = commands.add_parser("profile", help="show or set explicit preference weights")
    profile.add_argument("feature", choices=FEATURES, nargs="?")
    profile.add_argument("weight", type=float, nargs="?")
    reset = commands.add_parser("reset", help="clear recorded comparisons")
    reset.add_argument("--confirm", action="store_true", required=True)
    args = parser.parse_args(argv)

    try:
        library = Library(args.db)
        match args.command:
            case "history":
                result = library.history()
            case "import":
                result = {"batch": library.import_manifest(args.manifest)}
            case "rank":
                result = library.rank(args.batch, learn=not args.prior_only)
            case "vote":
                result = {
                    "recorded": library.submit(args.batch, args.a, args.b, args.outcome, args.event)
                }
            case "export":
                result = {
                    "midi_sha256": library.export_midi(args.batch, args.candidate, args.destination)
                }
            case "profile":
                if (args.feature is None) != (args.weight is None):
                    raise ValueError("provide a feature and weight together")
                result = (
                    library.profile()
                    if args.feature is None
                    else library.update_profile({args.feature: args.weight})
                )
            case "reset":
                library.reset_feedback()
                result = {"feedback_reset": True}
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(2, f"melodai-library: {error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
