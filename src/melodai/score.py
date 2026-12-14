from dataclasses import dataclass

TICKS_PER_BEAT = 480
BEATS_PER_BAR = 4
TICKS_PER_BAR = TICKS_PER_BEAT * BEATS_PER_BAR

SCALES = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
}
KEYS = {
    "C": 0,
    "C#": 1,
    "Db": 1,
    "D": 2,
    "D#": 3,
    "Eb": 3,
    "E": 4,
    "Fb": 4,
    "E#": 5,
    "F": 5,
    "F#": 6,
    "Gb": 6,
    "G": 7,
    "G#": 8,
    "Ab": 8,
    "A": 9,
    "A#": 10,
    "Bb": 10,
    "B": 11,
    "Cb": 11,
    "B#": 0,
}
PROGRAMS = {
    "piano": 0,
    "electric piano": 4,
    "guitar": 24,
    "bass": 33,
    "violin": 40,
    "cello": 42,
    "flute": 73,
}

# Standard MIDI key-signature metadata supports major and minor.
MIDI_MAJOR = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
MIDI_MINOR = ("Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm")


def midi_key_signature(tonic: str, scale: str) -> str:
    pitch_class = KEYS[tonic]
    if scale == "minor":
        return MIDI_MINOR[pitch_class]
    if scale == "dorian":
        pitch_class = (pitch_class - 2) % 12
    if scale == "mixolydian":
        pitch_class = (pitch_class - 7) % 12
    if scale == "major" and tonic in MIDI_MAJOR + ("C#", "Gb", "Cb"):
        return tonic
    return MIDI_MAJOR[pitch_class]


@dataclass(frozen=True, slots=True)
class Note:
    start: int
    end: int
    pitch: int
    velocity: int

    def __post_init__(self) -> None:
        if type(self.start) is not int or type(self.end) is not int:
            raise ValueError("note positions must be integers")
        if not 0 <= self.start < self.end:
            raise ValueError("a note must end after its non-negative start")
        if type(self.pitch) is not int or not 0 <= self.pitch <= 127:
            raise ValueError("MIDI pitch must be an integer from 0 to 127")
        if type(self.velocity) is not int or not 1 <= self.velocity <= 127:
            raise ValueError("MIDI velocity must be an integer from 1 to 127")


@dataclass(frozen=True, slots=True)
class Track:
    instrument: str
    notes: tuple[Note, ...]

    def __post_init__(self) -> None:
        if self.instrument not in PROGRAMS or not self.notes:
            raise ValueError("a track needs a supported instrument and at least one note")
        if not isinstance(self.notes, tuple):
            raise ValueError("track notes must be an immutable tuple")
        ends: dict[int, int] = {}
        for note in sorted(self.notes, key=lambda item: item.start):
            if note.start < ends.get(note.pitch, 0):
                raise ValueError("notes of the same pitch cannot overlap within a track")
            ends[note.pitch] = note.end


def validate_controls(bpm: int, tonic: str, scale: str, bars: int) -> None:
    if type(bpm) is not int or not 40 <= bpm <= 240:
        raise ValueError("tempo must be a whole number from 40 to 240 BPM")
    if tonic not in KEYS or scale not in SCALES:
        raise ValueError("unsupported key or scale")
    if type(bars) is not int or not 4 <= bars <= 8:
        raise ValueError("length must be four to eight bars")


@dataclass(frozen=True, slots=True)
class Score:
    bpm: int
    tonic: str
    scale: str
    bars: int
    tracks: tuple[Track, ...]

    def __post_init__(self) -> None:
        validate_controls(self.bpm, self.tonic, self.scale, self.bars)
        if not isinstance(self.tracks, tuple) or not 1 <= len(self.tracks) <= 4:
            raise ValueError("score must contain one to four tracks in an immutable tuple")
        allowed = {(KEYS[self.tonic] + interval) % 12 for interval in SCALES[self.scale]}
        for track in self.tracks:
            for note in track.notes:
                if note.end > self.duration:
                    raise ValueError("note extends beyond requested length")
                if note.pitch % 12 not in allowed:
                    raise ValueError("note falls outside the requested scale")

    @property
    def duration(self) -> int:
        return self.bars * TICKS_PER_BAR
