"""Compare MIDI tokenization round-trips on MelodAI's generated score fixtures."""

import json
from importlib.metadata import version
from statistics import median
from time import perf_counter_ns

from miditok import REMI, TSD, Structured, TokenizerConfig
from phase1_cpu import PROMPTS
from symusic import Score as SymbolicScore

from melodai.generation import generate_candidates
from melodai.intent import parse_prompt
from melodai.midi import encode_midi


def rows(music):
    return sorted(
        (track.program, note.pitch, note.start, note.duration, note.velocity)
        for track in music.tracks
        for note in track.notes
    )


def evaluate(tokenizer_type) -> dict:
    tokenizer = tokenizer_type(
        TokenizerConfig(
            use_programs=True,
            one_token_stream_for_programs=True,
            use_tempos=True,
            use_time_signatures=True,
        )
    )
    tokens_per_bar = []
    starts_error = []
    durations_error = []
    velocities_error = []
    tempo_error = []
    meter_matches = 0
    alignment_failures = 0
    encoded_times = []
    for prompt in PROMPTS:
        request = parse_prompt(prompt, seed=3)
        (candidate,) = generate_candidates(request, count=1)
        source = SymbolicScore.from_midi(encode_midi(candidate.score))
        start = perf_counter_ns()
        tokens = tokenizer.encode(source)
        encoded_times.append((perf_counter_ns() - start) / 1_000_000)
        decoded = tokenizer.decode(tokens).resample(source.ticks_per_quarter)
        tokens_per_bar.append(len(tokens.ids) / request.bars)
        meter_matches += (
            bool(decoded.time_signatures)
            and decoded.time_signatures[0] == (source.time_signatures[0])
        )
        tempo_error.append(abs(decoded.tempos[0].qpm - source.tempos[0].qpm))
        before, after = rows(source), rows(decoded)
        if [row[:2] for row in before] != [row[:2] for row in after]:
            alignment_failures += 1
            continue
        for old, new in zip(before, after, strict=True):
            starts_error.append(abs(old[2] - new[2]))
            durations_error.append(abs(old[3] - new[3]))
            velocities_error.append(abs(old[4] - new[4]))
    return {
        "vocabulary": len(tokenizer),
        "median_tokens_per_bar": median(tokens_per_bar),
        "max_tokens_per_bar": max(tokens_per_bar),
        "median_encode_ms": round(median(encoded_times), 3),
        "pitch_program_count_mismatches": alignment_failures,
        "max_start_error_ticks": max(starts_error, default=None),
        "max_duration_error_ticks": max(durations_error, default=None),
        "max_velocity_error": max(velocities_error, default=None),
        "max_tempo_error_bpm": round(max(tempo_error), 3),
        "meter_matches": meter_matches,
    }


def main() -> None:
    print(
        json.dumps(
            {
                "fixture_count": len(PROMPTS),
                "miditok": version("miditok"),
                "results": {
                    name: evaluate(algorithm)
                    for name, algorithm in (
                        ("REMI+", REMI),
                        ("TSD", TSD),
                        ("Structured", Structured),
                    )
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
