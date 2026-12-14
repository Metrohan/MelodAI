from dataclasses import dataclass
from random import Random
from typing import Protocol

from melodai.intent import MAX_SEED, Request
from melodai.score import KEYS, SCALES, TICKS_PER_BAR, TICKS_PER_BEAT, Note, Score, Track

# Degrees are zero-based. The final bar returns to the tonic.
PROGRESSIONS = ((0, 3, 4, 0), (0, 5, 3, 4), (0, 1, 4, 0))
RHYTHMS = {
    "neutral": ((2, 2, 2, 2), (3, 1, 2, 2), (2, 1, 1, 4)),
    "calm": ((4, 4), (4, 2, 2), (2, 2, 4)),
    "melancholic": ((3, 1, 4), (2, 4, 2), (4, 2, 2)),
    "energetic": ((1, 1, 1, 1, 2, 2), (2, 1, 1, 1, 1, 2), (1, 2, 1, 2, 2)),
    "bright": ((2, 1, 1, 2, 2), (1, 1, 2, 4), (2, 2, 2, 2)),
}


@dataclass(frozen=True, slots=True)
class Candidate:
    engine: str
    seed: int
    score: Score


class Generator(Protocol):
    id: str

    def generate(self, request: Request, seed: int) -> Score: ...


class RuleGenerator:
    id = "rules-v1"

    def generate(self, request: Request, seed: int) -> Score:
        rng = Random(seed)
        scale = SCALES[request.scale]
        tonic = 60 + KEYS[request.tonic]
        progression = rng.choice(PROGRESSIONS)
        patterns = RHYTHMS[request.mood]
        motif = rng.choice(patterns)
        tracks: list[list[Note]] = [[] for _ in request.instruments]

        def pitch(degree: int) -> int:
            octave, index = divmod(degree, len(scale))
            return tonic + octave * 12 + scale[index]

        for bar in range(request.bars):
            offset = bar * TICKS_PER_BAR
            last_bar = bar == request.bars - 1
            chord = 0 if last_bar else progression[bar % len(progression)]
            contour = motif if bar % 2 == 0 else rng.choice(patterns)
            length = len(contour)
            for step, units in enumerate(contour):
                duration = units * TICKS_PER_BEAT // 2
                degree = chord if step == 0 else chord + rng.choice((0, 1, 2, 4, -1))
                if last_bar and step == length - 1:
                    degree = 0
                tracks[0].append(
                    Note(offset, offset + duration, pitch(degree), rng.randint(65, 90))
                )
                offset += duration

            start = bar * TICKS_PER_BAR
            if len(tracks) > 1:
                for degree in (chord - 7, chord - 5, chord - 3):
                    tracks[1].append(Note(start, start + TICKS_PER_BAR, pitch(degree), 56))
            for index, interval in enumerate((0, 4), start=2):
                if index < len(tracks):
                    for beat in (0, 2):
                        onset = start + beat * TICKS_PER_BEAT
                        tracks[index].append(
                            Note(onset, onset + TICKS_PER_BEAT, pitch(chord + interval - 7), 52)
                        )

        return Score(
            request.bpm,
            request.tonic,
            request.scale,
            request.bars,
            tuple(
                Track(instrument, tuple(notes))
                for instrument, notes in zip(request.instruments, tracks, strict=True)
            ),
        )


def generate_candidates(
    request: Request, *, count: int = 4, generator: Generator | None = None
) -> tuple[Candidate, ...]:
    if type(count) is not int or not 1 <= count <= 8:
        raise ValueError("candidate count must be a whole number from one to eight")
    engine = RuleGenerator() if generator is None else generator
    candidates = []
    for index in range(count):
        seed = (request.seed + index) & MAX_SEED
        score = engine.generate(request, seed)
        expected = (request.bpm, request.tonic, request.scale, request.bars, request.instruments)
        actual = (
            score.bpm,
            score.tonic,
            score.scale,
            score.bars,
            tuple(track.instrument for track in score.tracks),
        )
        if actual != expected:
            raise ValueError(f"{engine.id} returned a score that does not match the request")
        candidates.append(Candidate(engine.id, seed, score))
    return tuple(candidates)
