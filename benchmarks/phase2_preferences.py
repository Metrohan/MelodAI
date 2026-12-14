"""Reproducible held-out ranking check with a simulated listener."""

import json
from itertools import combinations
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from melodai.cli import compose
from melodai.intent import parse_prompt
from melodai.library import Library, decode_manifest
from melodai.preferences import prior_vector, score_features, utility

TRAIN_PROMPTS = (
    "calm piano and violin in A minor at 86 BPM for 6 bars",
    "bright flute in C major at 110 BPM for 4 bars",
    "melancholic bass and flute in Bb minor at 93 BPM for 8 bars",
    "energetic piano and guitar in D dorian at 143 BPM for 7 bars",
    "piano, guitar and cello in F major at 104 BPM for 4 bars",
    "calm bass in C minor at 81 BPM for 6 bars",
    "bright electric piano and violin in G major at 121 BPM for 7 bars",
    "piano and flute in F minor at 71 BPM for 5 bars",
)
HOLDOUT_PROMPTS = (
    "bright cello and piano in E minor at 139 BPM for 4 bars",
    "melancholic violin in F# minor at 69 BPM for 8 bars",
    "calm guitar, piano and bass in Eb major at 89 BPM for 6 bars",
    "energetic electric piano and flute in A mixolydian at 155 BPM for 7 bars",
    "neutral flute and violin in D major at 97 BPM for 5 bars",
    "bright bass and guitar in Db major at 120 BPM for 6 bars",
    "calm piano in B dorian at 93 BPM for 4 bars",
    "energetic piano, cello, bass and violin in G minor at 144 BPM for 8 bars",
)
VOTER = {"density": 3.0, "offbeat": 2.0, "large_leaps": -1.0}
TIE_THRESHOLD = 0.025


def run(root: Path) -> dict:
    library = Library(root / "library.sqlite3")
    rng = Random(20261214)
    voter = prior_vector(VOTER)
    result = dict.fromkeys(
        (
            "train_votes",
            "train_ties",
            "holdout_comparisons",
            "holdout_ties",
            "baseline_correct",
            "learned_correct",
            "baseline_only",
            "learned_only",
        ),
        0,
    )
    for index, prompt in enumerate(TRAIN_PROMPTS + HOLDOUT_PROMPTS):
        train = index < len(TRAIN_PROMPTS)
        request = parse_prompt(prompt, seed=800 * index + 101)
        directory = root / f"batch-{index:02}"
        compose(request, 4, directory)
        manifest = directory / "manifest.json"
        batch = library.import_manifest(manifest)
        _, candidates = decode_manifest(manifest)
        labels = {item.number: utility(voter, score_features(item.score)) for item in candidates}
        baseline = library.rank(batch, learn=False)["candidates"]
        ranked = library.rank(batch)["candidates"]
        baseline_index = {row["candidate"]: rank for rank, row in enumerate(baseline)}
        learned_index = {row["candidate"]: rank for rank, row in enumerate(ranked)}
        for pair in combinations(labels, 2):
            a, b = rng.sample(pair, 2)
            difference = labels[a] - labels[b]
            tie = abs(difference) <= TIE_THRESHOLD
            if train:
                outcome = "tie" if tie else ("a" if difference > 0 else "b")
                library.submit(batch, a, b, outcome)
                result["train_ties" if tie else "train_votes"] += 1
            elif tie:
                result["holdout_ties"] += 1
            else:
                winner = a if difference > 0 else b
                base_ok = min(pair, key=baseline_index.__getitem__) == winner
                model_ok = min(pair, key=learned_index.__getitem__) == winner
                result["holdout_comparisons"] += 1
                result["baseline_correct"] += base_ok
                result["learned_correct"] += model_ok
                result["baseline_only"] += base_ok and not model_ok
                result["learned_only"] += model_ok and not base_ok
    total = result["holdout_comparisons"]
    result["accuracy_difference_pp"] = round(
        100 * (result["learned_correct"] - result["baseline_correct"]) / total, 2
    )
    return result


if __name__ == "__main__":
    with TemporaryDirectory(prefix="melodai-preferences-") as temporary:
        print(json.dumps(run(Path(temporary)), indent=2))
