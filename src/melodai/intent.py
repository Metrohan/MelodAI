import re
from dataclasses import dataclass

from melodai.score import PROGRAMS, validate_controls

MAX_SEED = 2**64 - 1
TEMPO = re.compile(r"(?<![\w.+-])([+-]?\d+(?:\.\d+)?)\s*bpm\b", re.IGNORECASE)
BARS = re.compile(r"(?<![\w.+-])([+-]?\d+)\s*[- ]?\s*bars?\b", re.IGNORECASE)
KEY = re.compile(r"\b([A-G])\s*([#b♯♭]?)\s+(major|minor|dorian|mixolydian)\b", re.IGNORECASE)
INSTRUMENT = re.compile(
    r"\b(?:"
    + "|".join(re.escape(name) for name in sorted(PROGRAMS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)
MOOD = re.compile(r"\b(calm|melancholic|energetic|bright)\b", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Request:
    bpm: int = 100
    tonic: str = "C"
    scale: str = "major"
    instruments: tuple[str, ...] = ("piano",)
    bars: int = 4
    seed: int = 0
    mood: str = "neutral"

    def __post_init__(self) -> None:
        validate_controls(self.bpm, self.tonic, self.scale, self.bars)
        if not isinstance(self.instruments, tuple) or (
            not 1 <= len(self.instruments) <= 4
            or len(set(self.instruments)) != len(self.instruments)
            or any(instrument not in PROGRAMS for instrument in self.instruments)
        ):
            raise ValueError("choose one to four distinct supported instruments")
        if type(self.seed) is not int or not 0 <= self.seed <= MAX_SEED:
            raise ValueError(f"seed must be a whole number from 0 to {MAX_SEED}")
        if self.mood not in ("neutral", "calm", "melancholic", "energetic", "bright"):
            raise ValueError("unsupported mood")


def unique_value(values: list[str], field: str) -> str | None:
    unique = set(values)
    if len(unique) > 1:
        raise ValueError(f"prompt specifies conflicting {field}; supply an explicit control")
    return values[0] if values else None


def integer_control(pattern: re.Pattern[str], prompt: str, field: str, default: int) -> int:
    value = unique_value(pattern.findall(prompt), field)
    if value is None:
        return default
    if "." in value:
        raise ValueError(f"{field} must be a whole number")
    return int(value)


def normalize_key(key: str) -> str:
    key = key.strip().replace("♯", "#").replace("♭", "b")
    return key[:1].upper() + key[1:].lower()


def parse_prompt(
    prompt: str,
    *,
    bpm: int | None = None,
    tonic: str | None = None,
    scale: str | None = None,
    instruments: tuple[str, ...] | None = None,
    bars: int | None = None,
    seed: int = 0,
) -> Request:
    if len(prompt) > 512:
        raise ValueError("prompt must be at most 512 characters")
    matches = KEY.findall(prompt)
    if tonic is None:
        tonic = (
            unique_value(
                [normalize_key(root + accidental) for root, accidental, _ in matches], "keys"
            )
            or "C"
        )
    if scale is None:
        scale = unique_value([mode.lower() for _, _, mode in matches], "scales") or "major"
    if instruments is None:
        instruments = tuple(dict.fromkeys(name.lower() for name in INSTRUMENT.findall(prompt)))
        instruments = instruments or ("piano",)
    mood = unique_value([name.lower() for name in MOOD.findall(prompt)], "moods")
    return Request(
        bpm=bpm if bpm is not None else integer_control(TEMPO, prompt, "tempo", 100),
        tonic=normalize_key(tonic),
        scale=scale.lower(),
        instruments=instruments,
        bars=bars if bars is not None else integer_control(BARS, prompt, "bar count", 4),
        seed=seed,
        mood=mood or "neutral",
    )
