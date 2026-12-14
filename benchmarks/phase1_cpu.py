"""Benchmark four local candidates, including MIDI serialization, without disk I/O."""

import json
from math import ceil
from statistics import median
from time import perf_counter_ns

from melodai.generation import generate_candidates
from melodai.intent import parse_prompt
from melodai.midi import encode_midi

PROMPTS = (
    "calm piano in C major at 72 BPM for 4 bars",
    "melancholic piano and violin in A minor at 90 BPM for 8 bars",
    "energetic bass, guitar, cello and flute in D dorian at 154 BPM for 8 bars",
    "bright electric piano and cello in Bb mixolydian at 121 BPM for 6 bars",
    "guitar in C# minor at 112 BPM for 7 bars",
    "violin and bass in Eb major at 40 BPM for 4 bars",
    "piano and flute in F# minor at 240 BPM for 8 bars",
    "cello and guitar in G mixolydian at 97 BPM for 5 bars",
    "bright cello and violin in Db major at 126 BPM for 5 bars",
    "calm guitar in F minor at 80 BPM for 4 bars",
    "energetic electric piano and bass in E minor at 166 BPM for 6 bars",
    "melancholic flute and cello in G minor at 66 BPM for 8 bars",
    "bright piano in B major at 105 BPM for 4 bars",
    "violin in F mixolydian at 133 BPM for 7 bars",
    "calm bass and electric piano in E dorian at 81 BPM for 6 bars",
    "guitar, flute and violin in Ab major at 182 BPM for 8 bars",
    "calm cello in Eb dorian at 61 BPM for 7 bars",
    "energetic violin, bass and piano in F# major at 190 BPM for 4 bars",
    "melancholic guitar in Bb minor at 92 BPM for 5 bars",
    "bright flute and electric piano in F dorian at 110 BPM for 7 bars",
    "piano, guitar, cello and violin in Gb major at 70 BPM for 8 bars",
    "energetic flute in G# minor at 175 BPM for 8 bars",
    "electric piano and violin in A mixolydian at 88 BPM for 4 bars",
    "melancholic bass and cello in C minor at 77 BPM for 8 bars",
)
SEEDS = (3, 31, 2026)


def main() -> None:
    timings = []
    sizes = []
    unique_batches = 0
    for prompt in PROMPTS:
        for seed in SEEDS:
            request = parse_prompt(prompt, seed=seed)
            start = perf_counter_ns()
            candidates = generate_candidates(request)
            encoded = [encode_midi(candidate.score) for candidate in candidates]
            timings.append((perf_counter_ns() - start) / 1_000_000)
            sizes.extend(map(len, encoded))
            unique_batches += len(set(encoded)) == len(encoded)
    timings.sort()
    print(
        json.dumps(
            {
                "batches": len(timings),
                "candidates": len(sizes),
                "distinct_batches": unique_batches,
                "p50_ms": round(median(timings), 3),
                "p95_ms": round(timings[ceil(len(timings) * 0.95) - 1], 3),
                "max_ms": round(max(timings), 3),
                "median_midi_bytes": median(sizes),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
