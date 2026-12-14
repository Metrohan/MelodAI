from collections.abc import Iterable, Mapping, Sequence
from itertools import pairwise
from math import exp, isfinite

from melodai.score import PROGRAMS, SCALES, TICKS_PER_BEAT, Score

# Bounded, fixed scales keep the prior and regularization comparable across features.
FEATURES = (
    "density",
    "offbeat",
    "pitch_span",
    "large_leaps",
    "polyphony",
    "tempo",
    *(f"scale:{name}" for name in SCALES),
    *(f"instrument:{name}" for name in PROGRAMS),
)


def score_features(score: Score) -> tuple[float, ...]:
    notes = [note for track in score.tracks for note in track.notes]
    starts: dict[int, int] = {}
    for note in notes:
        starts[note.start] = starts.get(note.start, 0) + 1
    melody = sorted(score.tracks[0].notes, key=lambda note: (note.start, note.pitch))
    leaps = sum(abs(left.pitch - right.pitch) > 5 for left, right in pairwise(melody))
    instruments = {track.instrument for track in score.tracks}
    return (
        min(len(notes) / (score.duration / TICKS_PER_BEAT) / 8, 1),
        sum(note.start % TICKS_PER_BEAT != 0 for note in notes) / len(notes),
        (max(note.pitch for note in notes) - min(note.pitch for note in notes)) / 127,
        leaps / max(len(melody) - 1, 1),
        sum(count > 1 for count in starts.values()) / len(starts),
        (score.bpm - 40) / 200,
        *(float(score.scale == name) for name in SCALES),
        *(float(name in instruments) for name in PROGRAMS),
    )


def prior_vector(weights: Mapping[str, float]) -> tuple[float, ...]:
    for key, value in weights.items():
        if key not in FEATURES or type(value) not in (int, float) or not -4 <= value <= 4:
            raise ValueError("profile weights require a known feature and a number from -4 to 4")
    return tuple(float(weights.get(name, 0)) for name in FEATURES)


def utility(weights: Sequence[float], features: Sequence[float]) -> float:
    return sum(weight * value for weight, value in zip(weights, features, strict=True))


def fit_preferences(
    prior: Sequence[float],
    pairs: Iterable[tuple[Sequence[float], Sequence[float]]],
) -> tuple[float, ...]:
    """Minimize mean logistic loss plus a quadratic penalty around the explicit prior."""
    edges = [tuple(x - y for x, y in zip(winner, loser, strict=True)) for winner, loser in pairs]
    if not edges:
        return tuple(prior)
    penalty = 0.15 * max(1, 8 / len(edges))
    # The logistic curvature is at most ||edge||²/4. Use that bound for a safe step.
    step = 1 / (penalty + max(sum(value * value for value in edge) for edge in edges) / 4)
    weights = list(prior)
    for _ in range(80):
        gradient = [
            penalty * (weight - target) for weight, target in zip(weights, prior, strict=True)
        ]
        for edge in edges:
            z = utility(weights, edge)
            probability = 1 / (1 + exp(min(z, 700)))
            for index, value in enumerate(edge):
                gradient[index] -= probability * value / len(edges)
        if max(abs(value) for value in gradient) < 1e-8:
            break
        weights = [weight - step * value for weight, value in zip(weights, gradient, strict=True)]
    if not all(map(isfinite, weights)):
        raise ValueError("non-finite learned preference")
    return tuple(weights)
