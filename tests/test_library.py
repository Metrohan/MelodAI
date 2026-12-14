import hashlib
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from melodai.cli import compose
from melodai.intent import MAX_SEED, Request
from melodai.library import Library
from melodai.preferences import FEATURES, fit_preferences, prior_vector, utility


def build_batch(root: Path) -> tuple[Library, str, Path]:
    output = root / "music"
    compose(Request(seed=MAX_SEED), 4, output)
    library = Library(root / "library.sqlite3")
    batch = library.import_manifest(output / "manifest.json")
    return library, batch, output


def test_import_idempotence_and_midi_recovery(tmp_path):
    library, batch, output = build_batch(tmp_path)
    assert library.import_manifest(output / "manifest.json") == batch
    reopened = Library(library.path)
    assert [(row["batch"], row["count"]) for row in reopened.history()] == [(batch, 4)]
    target = tmp_path / "saved.mid"
    digest = reopened.export_midi(batch, 1, target)
    assert target.read_bytes() == (output / "candidate-01.mid").read_bytes()
    assert digest == hashlib.sha256(target.read_bytes()).hexdigest()
    with pytest.raises(FileExistsError):
        reopened.export_midi(batch, 2, target)


def test_invalid_second_candidate_does_not_store_batch(tmp_path):
    compose(Request(), 2, tmp_path / "music")
    manifest_path = tmp_path / "music" / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["candidates"][1]["score"]["tracks"][0]["notes"][0]["velocity"] += 1
    manifest_path.write_text(json.dumps(manifest))
    library = Library(tmp_path / "library.db")
    with pytest.raises(ValueError, match="digest"):
        library.import_manifest(manifest_path)
    assert library.history() == []


def test_feedback_is_idempotent_across_retries_and_canonicalizes_side(tmp_path):
    library, batch, _ = build_batch(tmp_path)

    def record(_):
        return library.submit(batch, 2, 1, "a")

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(record, range(10))) == 1
    assert library.submit(batch, 1, 2, "b") is False
    with pytest.raises(ValueError, match="different feedback"):
        library.submit(batch, 1, 2, "a")
    with pytest.raises(ValueError, match="same batch"):
        library.submit(batch, 1, 999, "a")
    assert library.submit(batch, 1, 2, "a", event="second listen")


def test_learning_survives_restart_and_reset_keeps_profile_and_history(tmp_path):
    library, batch, _ = build_batch(tmp_path)
    baseline = library.rank(batch)
    assert [row["candidate"] for row in baseline["candidates"]] == [1, 2, 3, 4]
    library.submit(batch, 1, 2, "b")
    library.submit(batch, 1, 3, "tie")
    library.submit(batch, 1, 4, "skip")
    learned = Library(library.path).rank(batch)
    ranking = [row["candidate"] for row in learned["candidates"]]
    assert ranking.index(2) < ranking.index(1)
    assert learned["feedback"] == {"decisive": 1, "ties": 1, "skips": 1}
    assert library.rank(batch, learn=False)["candidates"] == baseline["candidates"]

    library.update_profile({"offbeat": 1.5})
    prior_only = library.rank(batch, learn=False)["candidates"]
    library.reset_feedback()
    assert library.rank(batch)["candidates"] == prior_only
    assert library.profile() == {"offbeat": 1.5}
    assert library.history()[0]["batch"] == batch


def test_unknown_database_schema_is_rejected_without_modifying_it(tmp_path):
    path = tmp_path / "future.db"
    db = sqlite3.connect(path)
    try:
        db.execute("PRAGMA user_version=2")
        with pytest.raises(ValueError, match="schema version 2"):
            Library(path)
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
    finally:
        db.close()


def test_fit_transfers_to_held_out_features_and_shrinks_sparse_feedback():
    low = (0.1,) + (0.0,) * (len(FEATURES) - 1)
    high = (0.5,) + low[1:]
    unseen = (0.4,) + low[1:]
    prior = prior_vector({})
    sparse = fit_preferences(prior, [(high, low)])
    repeated = fit_preferences(prior, [(high, low)] * 8)
    assert 0 < utility(sparse, unseen) < utility(repeated, unseen)
    assert utility(repeated, unseen) > utility(repeated, low)


def test_installed_module_cli_persists_between_processes(tmp_path):
    _, _, output = build_batch(tmp_path)
    database = tmp_path / "cli.sqlite3"
    command = [sys.executable, "-m", "melodai.library_cli", "--db", str(database)]

    def cli(*args):
        result = subprocess.run(command + list(args), check=True, capture_output=True, text=True)
        return json.loads(result.stdout)

    batch = cli("import", str(output / "manifest.json"))["batch"]
    assert cli("history")[0]["batch"] == batch
    assert cli("vote", batch, "1", "2", "b")["recorded"]
    assert cli("rank", batch)["feedback"]["decisive"] == 1
    failure = subprocess.run(command + ["reset"], check=False, capture_output=True, text=True)
    assert failure.returncode == 2
    assert cli("reset", "--confirm")["feedback_reset"]
    assert cli("rank", batch)["feedback"]["decisive"] == 0


def test_existing_foreign_database_keeps_its_schema(tmp_path):
    path = tmp_path / "other.sqlite3"
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE other (data TEXT)")
        with pytest.raises(ValueError, match="another application's schema"):
            Library(path)
        assert db.execute("SELECT name FROM sqlite_schema").fetchone() == ("other",)
    finally:
        db.close()
