"""Measure exported MIDI controls and frozen-pool preference ablations locally."""

import argparse
import json
from collections import Counter
from io import BytesIO
from itertools import combinations, pairwise
from pathlib import Path
from random import Random
from statistics import mean
from tempfile import TemporaryDirectory

from mido import MidiFile, tempo2bpm
from phase1_cpu import PROMPTS, SEEDS
from phase2_preferences import HOLDOUT_PROMPTS, TIE_THRESHOLD, TRAIN_PROMPTS, VOTER
from phase4_legacy import CASES, SEED

from melodai.cli import compose
from melodai.generation import generate_candidates
from melodai.intent import Request, parse_prompt
from melodai.library import Library, decode_manifest
from melodai.midi import encode_midi
from melodai.preferences import prior_vector, score_features, utility
from melodai.score import KEYS, PROGRAMS, SCALES, midi_key_signature

CONSONANT = {0, 3, 4, 5, 7, 8, 9}
CHECKS = ("tempo", "key", "meter", "instruments", "duration", "scale")
PROFILES = ("B_neutral", "C_explicit", "D_learned")


def analyze_midi(data: bytes, desired: Request) -> dict:
    midi = MidiFile(file=BytesIO(data))
    ticks = midi.ticks_per_beat
    keys, modes, meters, tempos = set(), set(), set(), set()
    programs = {}
    onsets: dict[int, list[int]] = {}
    boundaries: Counter[int] = Counter()
    notes_by_track = []
    end = 0
    for index, track in enumerate(midi.tracks):
        time = 0
        notes = []
        for message in track:
            time += message.time
            kind = message.type
            if kind == "set_tempo":
                tempos.add(round(tempo2bpm(message.tempo), 3))
            elif kind == "key_signature":
                keys.add(message.key)
            elif kind == "time_signature":
                meters.add((message.numerator, message.denominator))
            elif kind == "text" and message.text.startswith("MelodAI scale: "):
                modes.add(message.text.removeprefix("MelodAI scale: "))
            elif kind == "program_change":
                programs[index, message.channel] = message.program
            elif kind in ("note_on", "note_off") and message.channel != 9:
                note_on = kind == "note_on" and message.velocity > 0
                boundaries[time] += 1 if note_on else -1
                if note_on:
                    notes.append(message.note)
                    onsets.setdefault(time, []).append(message.note)
                    programs.setdefault((index, message.channel), 0)
        if notes:
            notes_by_track.append(notes)
        end = max(end, time)
    pitched = [pitch for notes in notes_by_track for pitch in notes]
    allowed = {(KEYS[desired.tonic] + interval) % 12 for interval in SCALES[desired.scale]}
    adherence = sum(pitch % 12 in allowed for pitch in pitched) / max(1, len(pitched))
    key = midi_key_signature(desired.tonic, desired.scale)
    if desired.scale in ("major", "minor"):
        key_matches = keys == {key}
    else:
        key_matches = keys == {key} and modes == {f"{desired.tonic} {desired.scale}"}
    checks = {
        "tempo": bool(tempos) and all(abs(tempo - desired.bpm) < 0.01 for tempo in tempos),
        "key": key_matches,
        "meter": meters == {(4, 4)},
        "instruments": sorted(programs.values())
        == sorted(PROGRAMS[i] for i in desired.instruments),
        "duration": end == 4 * desired.bars * ticks,
        "scale": bool(pitched) and adherence == 1,
    }
    active = peak = 0
    for time in sorted(boundaries):
        active += boundaries[time]
        peak = max(peak, active)
    melody = notes_by_track[0] if notes_by_track else []
    intervals = [right - left for left, right in pairwise(melody)]
    patterns = list(zip(intervals, intervals[1:], intervals[2:], strict=False))
    simultaneous = [
        (right - left) % 12
        for notes in onsets.values()
        for left, right in combinations(sorted(notes), 2)
    ]
    return {
        "controls": checks,
        "all_controls": bool(pitched) and all(checks.values()),
        "metrics": {
            "pitch_diversity": len(set(pitched)),
            "notes_per_beat": len(pitched) / max(1, end / ticks),
            "peak_polyphony": peak,
            "scale_adherence": adherence,
            "offbeat_onset_share": sum(time % ticks != 0 for time in onsets) / max(1, len(onsets)),
            "interval_trigram_repetition": 1 - len(set(patterns)) / len(patterns)
            if patterns
            else 0,
            "onset_consonance": sum(interval in CONSONANT for interval in simultaneous)
            / len(simultaneous)
            if simultaneous
            else None,
        },
    }


def aggregate(items: list[dict]) -> dict:
    means = {}
    for key in items[0]["metrics"]:
        values = [item["metrics"][key] for item in items if item["metrics"][key] is not None]
        means[key] = round(mean(values), 3) if values else None
    return {
        "count": len(items),
        "all_controls": sum(item["all_controls"] for item in items),
        "control_passes": {key: sum(item["controls"][key] for item in items) for key in CHECKS},
        "mean_metrics": means,
    }


def generator_comparison(legacy: Path | None) -> dict:
    encoded = []
    for prompt in PROMPTS:
        for seed in SEEDS:
            request = parse_prompt(prompt, seed=seed)
            encoded.extend(
                analyze_midi(encode_midi(item.score), request)
                for item in generate_candidates(request)
            )
    common = []
    historical = []
    resources = []
    for index, (prompt, _) in enumerate(CASES):
        request = parse_prompt(prompt, seed=SEED)
        item = generate_candidates(request, count=1)[0]
        common.append(analyze_midi(encode_midi(item.score), request))
        if legacy is not None:
            folder = legacy / str(index)
            resource = json.loads((folder / "metadata.json").read_text())
            if resource["prompt"] != prompt:
                raise ValueError("legacy reference prompt differs from the evaluation case")
            resources.append(resource)
            historical.append(
                analyze_midi((folder / "final_composition.mid").read_bytes(), request)
            )
    return {
        "rules_24_prompts": aggregate(encoded),
        "rules_matched_subset": aggregate(common),
        "legacy_matched_subset": aggregate(historical) if historical else None,
        "legacy_resources": resources,
    }


def cluster_interval(rows: list[dict], treatment: str, control: str) -> list[float]:
    rng = Random(1842)
    rows = [row for row in rows if row["decisive"]]
    draws = []
    for _ in range(2000):
        selected = rng.choices(rows, k=len(rows))
        total = sum(row["decisive"] for row in selected)
        delta = sum(row[treatment] - row[control] for row in selected)
        draws.append(100 * delta / total)
    draws.sort()
    return [round(draws[index], 2) for index in (50, 1949)]


def preference_ablation(root: Path) -> dict:
    library = Library(root / "ablation.sqlite3")
    library.update_profile({"density": 0.75})
    voter = prior_vector(VOTER)
    neutral = prior_vector({})
    rng = Random(20261214)
    decisive_training = 0
    rows = []
    for index, prompt in enumerate(TRAIN_PROMPTS + HOLDOUT_PROMPTS):
        train = index < len(TRAIN_PROMPTS)
        directory = root / f"batch-{index:02}"
        compose(parse_prompt(prompt, seed=800 * index + 101), 4, directory)
        manifest = directory / "manifest.json"
        batch = library.import_manifest(manifest)
        _, candidates = decode_manifest(manifest)
        features = {item.number: score_features(item.score) for item in candidates}
        labels = {number: utility(voter, vector) for number, vector in features.items()}
        policies = {
            "B_neutral": sorted(
                features,
                key=lambda number: (-utility(neutral, features[number]), number),
            ),
            "C_explicit": [
                row["candidate"] for row in library.rank(batch, learn=False)["candidates"]
            ],
            "D_learned": [row["candidate"] for row in library.rank(batch)["candidates"]],
        }
        order = {
            name: {number: rank for rank, number in enumerate(numbers)}
            for name, numbers in policies.items()
        }
        row = {"decisive": 0, "ties": 0, **dict.fromkeys(PROFILES, 0)}
        for pair in combinations(labels, 2):
            a, b = rng.sample(pair, 2)
            difference = labels[a] - labels[b]
            tied = abs(difference) <= TIE_THRESHOLD
            if train:
                outcome = "tie" if tied else ("a" if difference > 0 else "b")
                library.submit(batch, a, b, outcome)
                decisive_training += not tied
                continue
            if tied:
                row["ties"] += 1
            else:
                winner = a if difference > 0 else b
                row["decisive"] += 1
                for name in PROFILES:
                    row[name] += min(pair, key=order[name].__getitem__) == winner
        if not train:
            rows.append(row)
    decisive = sum(row["decisive"] for row in rows)
    correct = {name: sum(row[name] for row in rows) for name in PROFILES}
    contrasts = {}
    for treatment, control in (
        ("C_explicit", "B_neutral"),
        ("D_learned", "B_neutral"),
        ("D_learned", "C_explicit"),
    ):
        contrasts[f"{treatment}_vs_{control}"] = {
            "difference_pp": 100 * (correct[treatment] - correct[control]) / decisive,
            "prompt_cluster_bootstrap_95_percent": cluster_interval(rows, treatment, control),
        }
    return {
        "training_decisive": decisive_training,
        "holdout_prompts": len(rows),
        "holdout_decisive": decisive,
        "holdout_ties": sum(row["ties"] for row in rows),
        "correct": correct,
        "contrasts": contrasts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy-results", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="melodai-eval-") as temporary:
        print(
            json.dumps(
                {
                    "generation": generator_comparison(args.legacy_results),
                    "preference": preference_ablation(Path(temporary)),
                },
                indent=2,
            )
        )
