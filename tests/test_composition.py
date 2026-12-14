import hashlib
import json
import subprocess
import sys
from io import BytesIO

import pytest
from mido import MidiFile, bpm2tempo

from melodai.generation import RuleGenerator, generate_candidates
from melodai.intent import MAX_SEED, Request, parse_prompt
from melodai.midi import encode_midi
from melodai.score import PROGRAMS, Note, Score, Track


def test_prompt_controls_and_overrides():
    request = parse_prompt(
        "Compose a melancholic piano and violin piece in A minor at 90 BPM for 8 bars.",
        bpm=110,
        seed=17,
    )
    assert request == Request(110, "A", "minor", ("piano", "violin"), 8, 17, "melancholic")
    assert parse_prompt("electric piano and piano in E♭ dorian").instruments == (
        "electric piano",
        "piano",
    )
    assert parse_prompt("electric piano").instruments == ("electric piano",)


@pytest.mark.parametrize(
    "prompt",
    [
        "40.5 bpm",
        "-90 bpm",
        "2400 bpm",
        "90 bpm or 120 bpm",
        "3 bars",
        "9-bar flute",
        "A minor or C major",
    ],
)
def test_bad_controls(prompt):
    with pytest.raises(ValueError):
        parse_prompt(prompt)


def test_score_rejects_bad_notes():
    with pytest.raises(ValueError, match="overlap"):
        Track("piano", (Note(0, 20, 60, 80), Note(10, 30, 60, 80)))
    with pytest.raises(ValueError, match="scale"):
        Score(100, "C", "major", 4, (Track("piano", (Note(0, 20, 61, 80),)),))
    with pytest.raises(ValueError, match="length"):
        Score(100, "C", "major", 4, (Track("piano", (Note(0, 9000, 60, 80),)),))


def test_candidate_identity_and_repeatability():
    request = parse_prompt("calm cello in A minor at 87 bpm", seed=MAX_SEED)
    candidates = generate_candidates(request)
    assert candidates == generate_candidates(request)
    assert [candidate.seed for candidate in candidates] == [MAX_SEED, 0, 1, 2]
    assert len({encode_midi(candidate.score) for candidate in candidates}) == 4


def test_adapter_cannot_silently_change_controls():
    class WrongTempo(RuleGenerator):
        def generate(self, request, seed):
            return super().generate(Request(bpm=150), seed)

    with pytest.raises(ValueError, match="does not match"):
        generate_candidates(Request(bpm=90), generator=WrongTempo())


def test_midi_track_events_roundtrip():
    request = parse_prompt("guitar violin bass and flute in D dorian at 91 BPM for 8 bars")
    score = generate_candidates(request, count=1)[0].score
    midi = MidiFile(file=BytesIO(encode_midi(score)))
    assert midi.ticks_per_beat == 480
    assert midi.tracks[0][0].tempo == bpm2tempo(91)
    assert midi.tracks[0][2].key == "C"
    assert midi.tracks[0][3].text == "MelodAI scale: D dorian"
    for channel, (part, track) in enumerate(zip(score.tracks, midi.tracks[1:], strict=True)):
        assert track[1].program == PROGRAMS[part.instrument]
        active = {}
        notes = []
        tick = 0
        for event in track:
            tick += event.time
            if event.type == "note_on":
                assert event.channel == channel and event.note not in active
                active[event.note] = (tick, event.velocity)
            if event.type == "note_off":
                start, velocity = active.pop(event.note)
                notes.append(Note(start, tick, event.note, velocity))

        def key(note):
            return note.start, note.pitch

        assert sorted(notes, key=key) == sorted(part.notes, key=key)
        assert not active
        assert tick == score.duration


def test_cli_offline_artifacts_and_existing_output(tmp_path):
    folder = tmp_path / "output"
    command = [
        sys.executable,
        "-m",
        "melodai",
        "flute in D minor at 92 BPM",
        "--seed",
        "42",
        "--output",
        str(folder),
    ]
    subprocess.run(command, check=True, capture_output=True)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["request"]["bpm"] == 92
    assert len(manifest["candidates"]) == 4
    assert sorted(entry.name for entry in folder.iterdir()) == [
        "candidate-01.mid",
        "candidate-02.mid",
        "candidate-03.mid",
        "candidate-04.mid",
        "manifest.json",
    ]
    for candidate in manifest["candidates"]:
        midi = (folder / candidate["file"]).read_bytes()
        assert candidate["midi_sha256"] == hashlib.sha256(midi).hexdigest()
    repeated = subprocess.run(command, check=False, capture_output=True, text=True)
    assert repeated.returncode == 2
    assert "output already exists" in repeated.stderr
    assert json.loads((folder / "manifest.json").read_text()) == manifest
