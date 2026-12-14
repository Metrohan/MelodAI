import hashlib
import json
import os
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from melodai.intent import MAX_SEED, Request
from melodai.midi import encode_midi
from melodai.preferences import fit_preferences, prior_vector, score_features, utility
from melodai.score import BEATS_PER_BAR, TICKS_PER_BEAT, Note, Score, Track

MAX_MANIFEST_BYTES = 2 * 1024 * 1024
SCHEMA_VERSION = 1
APPLICATION_ID = 0x4D454C4F
SCHEMA = (
    "CREATE TABLE batches (id TEXT PRIMARY KEY, request TEXT NOT NULL)",
    """CREATE TABLE candidates (
        batch TEXT NOT NULL REFERENCES batches(id),
        number INTEGER NOT NULL,
        score TEXT NOT NULL,
        engine TEXT NOT NULL,
        seed TEXT NOT NULL,
        digest TEXT NOT NULL,
        PRIMARY KEY (batch, number)
    )""",
    """CREATE TABLE feedback (
        batch TEXT NOT NULL,
        event TEXT NOT NULL,
        a INTEGER NOT NULL,
        b INTEGER NOT NULL,
        outcome TEXT NOT NULL CHECK(outcome IN ('a', 'b', 'tie', 'skip')),
        PRIMARY KEY (batch, event),
        CHECK (a < b),
        FOREIGN KEY (batch, a) REFERENCES candidates(batch, number),
        FOREIGN KEY (batch, b) REFERENCES candidates(batch, number)
    )""",
    """CREATE TABLE profile (
        singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
        weights TEXT NOT NULL
    )""",
    "INSERT INTO profile VALUES (1, '{}')",
)


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def score_from_json(raw: dict) -> Score:
    fields = dict(raw)
    fields["tracks"] = tuple(
        Track(track["instrument"], tuple(Note(**note) for note in track["notes"]))
        for track in fields["tracks"]
    )
    return Score(**fields)


@dataclass(frozen=True, slots=True)
class StoredCandidate:
    number: int
    score: Score
    engine: str
    seed: int
    digest: str


def decode_manifest(path: Path) -> tuple[Request, tuple[StoredCandidate, ...]]:
    with path.open("rb") as handle:
        content = handle.read(MAX_MANIFEST_BYTES + 1)
    if len(content) > MAX_MANIFEST_BYTES:
        raise ValueError("manifest exceeds 2 MiB")
    try:
        document = json.loads(content)
        if (
            type(document["schema_version"]) is not int
            or document["schema_version"] != 1
            or document["ticks_per_beat"] != TICKS_PER_BEAT
            or document["meter"] != [BEATS_PER_BAR, 4]
        ):
            raise ValueError("unsupported manifest version, meter or MIDI timebase")
        request_fields = dict(document["request"])
        request_fields["instruments"] = tuple(request_fields["instruments"])
        request = Request(**request_fields)
        rows = document["candidates"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= 8:
            raise ValueError("manifest must contain one to eight candidates")
        candidates = []
        for number, row in enumerate(rows, start=1):
            score = score_from_json(row["score"])
            if (score.bpm, score.tonic, score.scale, score.bars) != (
                request.bpm,
                request.tonic,
                request.scale,
                request.bars,
            ) or tuple(track.instrument for track in score.tracks) != request.instruments:
                raise ValueError(f"candidate {number} does not match the request")
            seed = row["seed"]
            engine = row["engine"]
            if type(seed) is not int or not 0 <= seed <= MAX_SEED:
                raise ValueError(f"invalid seed in candidate {number}")
            if not isinstance(engine, str) or not 1 <= len(engine) <= 128:
                raise ValueError(f"invalid engine in candidate {number}")
            digest = hashlib.sha256(encode_midi(score)).hexdigest()
            if digest != row["midi_sha256"]:
                raise ValueError(f"MIDI digest mismatch in candidate {number}")
            candidates.append(StoredCandidate(number, score, engine, seed, digest))
        return request, tuple(candidates)
    except (KeyError, TypeError, AttributeError, OverflowError) as error:
        raise ValueError("invalid Phase 1 manifest") from error


class Library:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # sqlite3 creates new files using the process umask. Reserve private permissions first.
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with self.transaction(write=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            app_id = db.execute("PRAGMA application_id").fetchone()[0]
            if version not in (0, SCHEMA_VERSION):
                raise ValueError(f"unsupported library schema version {version}")
            if version == 0 and app_id == 0:
                if db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                    raise ValueError("database already contains another application's schema")
                for statement in SCHEMA:
                    db.execute(statement)
                db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif app_id != APPLICATION_ID or version != SCHEMA_VERSION:
                raise ValueError("database is not a supported MelodAI library")

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        finally:
            db.close()

    def import_manifest(self, path: Path) -> str:
        return self.store_batch(*decode_manifest(path))

    def store_batch(self, request: Request, candidates: tuple[StoredCandidate, ...]) -> str:
        request_json = canonical_json(asdict(request))
        identifier = hashlib.sha256(
            canonical_json([request_json, [asdict(candidate) for candidate in candidates]]).encode()
        ).hexdigest()
        with self.transaction(write=True) as db:
            inserted = db.execute(
                "INSERT INTO batches VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                (identifier, request_json),
            ).rowcount
            if inserted:
                db.executemany(
                    "INSERT INTO candidates VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        (
                            identifier,
                            candidate.number,
                            canonical_json(asdict(candidate.score)),
                            candidate.engine,
                            str(candidate.seed),
                            candidate.digest,
                        )
                        for candidate in candidates
                    ],
                )
        return identifier

    def history(self) -> list[dict]:
        with self.transaction() as db:
            rows = db.execute(
                """SELECT batches.id, request, COUNT(candidates.number)
                FROM batches JOIN candidates ON batches.id = candidates.batch
                GROUP BY batches.id ORDER BY batches.rowid DESC"""
            )
            return [
                {"batch": batch, "request": json.loads(request), "count": count}
                for batch, request, count in rows
            ]

    def submit(self, batch: str, a: int, b: int, outcome: str, event: str | None = None) -> bool:
        if type(a) is not int or type(b) is not int or a == b:
            raise ValueError("choose two different candidate numbers")
        if outcome not in ("a", "b", "tie", "skip"):
            raise ValueError("result must be a, b, tie or skip")
        if b < a:
            a, b = b, a
            outcome = {"a": "b", "b": "a"}.get(outcome, outcome)
        if event is None:
            event = f"pair:{a}:{b}"
        if not isinstance(event, str) or not 1 <= len(event) <= 128:
            raise ValueError("event ID must contain 1 to 128 characters")
        with self.transaction(write=True) as db:
            existing = db.execute(
                "SELECT a,b,outcome FROM feedback WHERE batch=? AND event=?", (batch, event)
            ).fetchone()
            if existing is not None:
                if existing != (a, b, outcome):
                    raise ValueError("event ID already identifies different feedback")
                return False
            count = db.execute(
                "SELECT COUNT(*) FROM candidates WHERE batch=? AND number IN (?,?)", (batch, a, b)
            ).fetchone()[0]
            if count != 2:
                raise ValueError("both candidates must exist in the same batch")
            db.execute("INSERT INTO feedback VALUES (?, ?, ?, ?, ?)", (batch, event, a, b, outcome))
        return True

    def profile(self) -> dict[str, float]:
        with self.transaction() as db:
            return json.loads(db.execute("SELECT weights FROM profile").fetchone()[0])

    def update_profile(self, changes: Mapping[str, float]) -> dict[str, float]:
        prior_vector(changes)
        with self.transaction(write=True) as db:
            weights = json.loads(db.execute("SELECT weights FROM profile").fetchone()[0])
            weights.update(changes)
            db.execute("UPDATE profile SET weights=?", (canonical_json(weights),))
            return weights

    def reset_feedback(self) -> None:
        with self.transaction(write=True) as db:
            db.execute("DELETE FROM feedback")

    def rank(self, batch: str, *, learn: bool = True) -> dict:
        with self.transaction() as db:
            rows = db.execute(
                "SELECT number,score,digest FROM candidates WHERE batch=? ORDER BY number", (batch,)
            ).fetchall()
            if not rows:
                raise ValueError("unknown batch")
            counts = dict.fromkeys(("a", "b", "tie", "skip"), 0)
            counts.update(db.execute("SELECT outcome,COUNT(*) FROM feedback GROUP BY outcome"))
            profile = json.loads(db.execute("SELECT weights FROM profile").fetchone()[0])
            weights = prior_vector(profile)
            if learn:
                comparisons = db.execute(
                    """SELECT a.score, b.score, f.outcome FROM feedback f
                    JOIN candidates a ON a.batch=f.batch AND a.number=f.a
                    JOIN candidates b ON b.batch=f.batch AND b.number=f.b
                    WHERE f.outcome IN ('a', 'b') ORDER BY f.batch,f.event"""
                )
                pairs = []
                for left, right, outcome in comparisons:
                    features = score_features(score_from_json(json.loads(left)))
                    other = score_features(score_from_json(json.loads(right)))
                    pairs.append((features, other) if outcome == "a" else (other, features))
                weights = fit_preferences(weights, pairs)

        scored = [
            {
                "candidate": number,
                "score": utility(weights, score_features(score_from_json(json.loads(score)))),
                "midi_sha256": digest,
            }
            for number, score, digest in rows
        ]
        scored.sort(key=lambda candidate: (-candidate["score"], candidate["candidate"]))
        return {
            "batch": batch,
            "ranker": "pairwise-v1" if learn else "explicit-prior-v1",
            "feedback": {
                "decisive": counts["a"] + counts["b"],
                "ties": counts["tie"],
                "skips": counts["skip"],
            },
            "candidates": scored,
        }

    def get_batch(self, batch: str) -> dict:
        with self.transaction() as db:
            request = db.execute("SELECT request FROM batches WHERE id=?", (batch,)).fetchone()
            if request is None:
                raise ValueError("unknown batch")
            rows = db.execute(
                "SELECT number,score,engine,seed,digest FROM candidates "
                "WHERE batch=? ORDER BY number",
                (batch,),
            ).fetchall()
        return {
            "batch": batch,
            "request": json.loads(request[0]),
            "candidates": [
                {
                    "number": number,
                    "score": json.loads(score),
                    "engine": engine,
                    "seed": seed,
                    "midi_sha256": digest,
                }
                for number, score, engine, seed, digest in rows
            ],
        }

    def midi_bytes(self, batch: str, number: int) -> tuple[bytes, str]:
        with self.transaction() as db:
            row = db.execute(
                "SELECT score,digest FROM candidates WHERE batch=? AND number=?", (batch, number)
            ).fetchone()
        if row is None:
            raise ValueError("unknown candidate")
        score, expected = row
        data = encode_midi(score_from_json(json.loads(score)))
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("saved MIDI digest no longer matches the encoder")
        return data, expected

    def export_midi(self, batch: str, number: int, path: Path) -> str:
        data, expected = self.midi_bytes(batch, number)
        with path.open("xb") as handle:
            try:
                handle.write(data)
            except OSError:
                handle.close()
                path.unlink(missing_ok=True)
                raise
        return expected
