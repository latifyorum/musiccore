"""Pitch-class names, scales and keys. No dependencies."""
from __future__ import annotations

from dataclasses import dataclass

SHARP_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

MAJOR_SCALE = frozenset({0, 2, 4, 5, 7, 9, 11})
MINOR_SCALE = frozenset({0, 2, 3, 5, 7, 8, 10})  # natural minor

# Tonics whose key signature uses flats (spelling only).
_FLAT_MAJOR = {5, 10, 3, 8, 1, 6}
_FLAT_MINOR = {2, 7, 0, 5, 10, 3}

# Natural-note letters (upper case) -> pitch class.
NOTE_LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def pc_name(pc: int, flats: bool = False) -> str:
    return (FLAT_NAMES if flats else SHARP_NAMES)[pc % 12]


def pitch_name(pitch: int, flats: bool = False) -> str:
    """MIDI 60 -> C4."""
    return f"{pc_name(pitch, flats)}{pitch // 12 - 1}"


def pitch_class(letter: str, accidental: str = "") -> int:
    """('b', 'b') -> 10. Letter is case-insensitive; accidental is '', '#', 'b', '♯' or '♭'."""
    pc = NOTE_LETTERS[letter.upper()]
    if accidental in ("#", "♯"):
        pc += 1
    elif accidental in ("b", "♭"):
        pc -= 1
    return pc % 12


@dataclass(frozen=True)
class Key:
    tonic: int  # pitch class
    mode: str  # "major" | "minor"

    @property
    def scale(self) -> frozenset:
        base = MAJOR_SCALE if self.mode == "major" else MINOR_SCALE
        return frozenset((self.tonic + i) % 12 for i in base)

    @property
    def flats(self) -> bool:
        return self.tonic in (_FLAT_MAJOR if self.mode == "major" else _FLAT_MINOR)

    def __str__(self) -> str:
        return f"{pc_name(self.tonic, self.flats)} {self.mode}"
