"""Chord-text parsing and formatting, shared by riffgen, bassgen and chordgen.

A chord token is  ROOT [QUALITY] [/BASS] [:BARS]

    Am   F#m7   Bbmaj7   C/E   Cm7(b5)   C6/9   G7#9:2   Dm9/A:0.5

* ROOT    A-G (either case) + optional ``#``/``b`` (``♯``/``♭`` also work).
* QUALITY one of CHORD_QUALITIES or an alias; see ``_canonical_quality`` for how the text is
          normalised first. An unknown quality is ALWAYS a ChordParseError (a ValueError): there
          is no fallback to a major triad anywhere.
* /BASS   slash-chord bass note. Kept in ``ChordSpec.bass``; ``C/E`` and ``C`` are different chords.
* :BARS   duration in bars, a positive multiple of 0.25 (``:2``, ``:0.5``, ``:1.5``). If missing,
          the caller's ``default_bars`` is used.

Chords in a text are separated by whitespace, ``,`` or ``|`` (``/`` is never a separator).
Use a dot for fractions: ``Am:1.5`` (``Am:1,5`` would be read as two tokens).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .pitch import pc_name, pitch_class

# canonical quality -> semitone intervals from the root. Intervals above the octave are kept
# (9 is 14, 11 is 17, 13 is 21) so the voicing intent survives; reduce with ``% 12`` for pitch classes.
CHORD_QUALITIES: dict[str, tuple[int, ...]] = {
    # triads and power chord
    "": (0, 4, 7),
    "m": (0, 3, 7),
    "dim": (0, 3, 6),
    "aug": (0, 4, 8),
    "sus2": (0, 2, 7),
    "sus4": (0, 5, 7),
    "5": (0, 7),
    # sixths
    "6": (0, 4, 7, 9),
    "m6": (0, 3, 7, 9),
    "69": (0, 4, 7, 9, 14),
    # sevenths
    "7": (0, 4, 7, 10),
    "maj7": (0, 4, 7, 11),
    "m7": (0, 3, 7, 10),
    "m7b5": (0, 3, 6, 10),
    "dim7": (0, 3, 6, 9),
    "mmaj7": (0, 3, 7, 11),
    "7sus4": (0, 5, 7, 10),
    "7b5": (0, 4, 6, 10),
    "7#5": (0, 4, 8, 10),
    # ninths and up
    "9": (0, 4, 7, 10, 14),
    "m9": (0, 3, 7, 10, 14),
    "maj9": (0, 4, 7, 11, 14),
    "add9": (0, 4, 7, 14),
    "madd9": (0, 3, 7, 14),
    "7b9": (0, 4, 7, 10, 13),
    "7#9": (0, 4, 7, 10, 15),
    "maj7#11": (0, 4, 7, 11, 18),
    "11": (0, 4, 7, 10, 14, 17),
    "m11": (0, 3, 7, 10, 14, 17),
    "13": (0, 4, 7, 10, 14, 21),
}

# Accepted spellings -> canonical quality. Looked up AFTER the text has been normalised.
QUALITY_ALIASES: dict[str, str] = {
    "maj": "", "M": "",
    "min": "m", "-": "m",
    "min7": "m7", "-7": "m7",
    "M7": "maj7", "Δ": "maj7", "Δ7": "maj7",
    "mM7": "mmaj7", "mMaj7": "mmaj7",
    "+": "aug", "°": "dim", "°7": "dim7",
    "ø": "m7b5", "ø7": "m7b5", "min7b5": "m7b5", "m7-5": "m7b5",
    "sus": "sus4", "7sus": "7sus4",
    "aug7": "7#5", "+7": "7#5",
    "M9": "maj9", "min9": "m9", "-9": "m9",
}

# Long names starting with these are matched case-insensitively (Maj7, MAJ7, Min9, Dim, SUS4, Add9).
# The one-letter "M" (major) and "m" (minor) stay case-sensitive.
_LONG_NAME_PREFIXES = ("maj", "min", "dim", "aug", "sus", "add")

_ROOT_RE = re.compile(r"^([A-Ga-g])([#b♯♭]?)(.*)$", re.DOTALL)
# "<quality>/<bass>" with the bass at the very end. "6/9" does not match (9 is not a note), so
# the quality text "6/9" survives and is normalised to "69" later.
_BASS_RE = re.compile(r"^(.*?)/([A-Ga-g])([#b♯♭]?)$", re.DOTALL)
_BARS_RE = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")
_SPLIT_RE = re.compile(r"[\s,|]+")
# Parentheses are only dropped when they form plain, non-empty, non-nested groups: C(add9), Cm7(b5).
_PARENS_OK_RE = re.compile(r"[^()]*(?:\([^()]+\)[^()]*)*")


class ChordParseError(ValueError):
    """Raised for any chord text that cannot be read.

    ``code`` and ``params`` let the caller translate the message into its own language:
    ``bad_chord`` (token), ``bad_duration`` (token), ``no_chord_text``. ``str(error)`` is an
    English message.
    """

    _MESSAGES = {
        "bad_chord": "Could not parse chord token: {token!r} (examples: Am, F#m7, Bb, Cmaj7, Gsus4, C/G)",
        "bad_duration": "Invalid duration in {token!r}: use :N where N is a positive multiple of 0.25 "
                        "(examples: Am:2, C:0.5)",
        "no_chord_text": "Please enter at least one chord (e.g. Am Dm G C).",
    }

    def __init__(self, code: str, **params):
        self.code = code
        self.params = params
        super().__init__(self._MESSAGES[code].format(**params))


def _valid_bars(bars) -> bool:
    """True for a finite, positive multiple of 0.25."""
    try:
        bars = float(bars)
    except (TypeError, ValueError):
        return False
    return bars > 0 and (bars * 4).is_integer()  # inf and nan fail is_integer()


@dataclass(frozen=True)
class ChordSpec:
    """One parsed chord.

    root      pitch class 0-11
    quality   canonical name, a key of CHORD_QUALITIES ('' = major, 'm7', 'maj7#11', ...)
    intervals semitones from the root, octave-up extensions kept (9 -> 14)
    bass      slash-chord bass pitch class, or None
    bars      duration in bars: a positive multiple of 0.25
    """

    root: int
    quality: str
    intervals: tuple[int, ...]
    bass: int | None = None
    bars: float = 1.0

    def __post_init__(self):
        if self.quality not in CHORD_QUALITIES:
            raise ValueError(f"unknown chord quality: {self.quality!r}")
        intervals = tuple(self.intervals)
        if intervals != CHORD_QUALITIES[self.quality]:
            raise ValueError(f"intervals {intervals} do not match quality {self.quality!r}")
        if not 0 <= self.root < 12 or (self.bass is not None and not 0 <= self.bass < 12):
            raise ValueError("root and bass must be pitch classes (0-11)")
        if not _valid_bars(self.bars):
            raise ValueError(f"bars must be a positive multiple of 0.25, got {self.bars!r}")
        object.__setattr__(self, "intervals", intervals)
        object.__setattr__(self, "bars", float(self.bars))

    @property
    def tones(self) -> tuple[int, ...]:
        """Pitch classes, root first. A slash bass that is not in the chord is appended."""
        tones = tuple((self.root + i) % 12 for i in self.intervals)
        if self.bass is not None and self.bass not in tones:
            tones += (self.bass,)
        return tones


def _canonical_quality(raw: str) -> str | None:
    """Normalise the quality text, then resolve aliases. None if it is not a known quality."""
    if "(" in raw or ")" in raw:
        if not _PARENS_OK_RE.fullmatch(raw):  # "C(", "C()", "C((add9))" are errors, not a major triad
            return None
        raw = raw.replace("(", "").replace(")", "")  # C(add9), Cm7(b5), Cm(maj7)
    s = raw.replace("♯", "#").replace("♭", "b")
    s = s.replace("6/9", "69")
    if s.lower().startswith(_LONG_NAME_PREFIXES):
        s = s.lower()
    s = QUALITY_ALIASES.get(s, s)
    return s if s in CHORD_QUALITIES else None


def _parse_bars(text: str, token: str) -> float:
    if not _BARS_RE.match(text):
        raise ChordParseError("bad_duration", token=token)
    bars = float(text)
    if not _valid_bars(bars):
        raise ChordParseError("bad_duration", token=token)
    return bars


def parse_chord(token: str, default_bars: float = 1.0) -> ChordSpec:
    """Parse one token such as ``Am``, ``F#m7/C#``, ``Bbmaj7:2``. Raises ChordParseError."""
    if not _valid_bars(default_bars):
        raise ValueError(f"default_bars must be a positive multiple of 0.25, got {default_bars!r}")
    token = token.strip()
    body, colon, duration = token.partition(":")

    m = _ROOT_RE.match(body)
    if not m:
        raise ChordParseError("bad_chord", token=token)
    letter, acc, rest = m.groups()
    bass = None
    bm = _BASS_RE.match(rest)
    if bm:
        rest, bass_letter, bass_acc = bm.groups()
        bass = pitch_class(bass_letter, bass_acc)
    quality = _canonical_quality(rest)
    if quality is None:
        raise ChordParseError("bad_chord", token=token)

    bars = _parse_bars(duration, token) if colon else float(default_bars)
    return ChordSpec(
        root=pitch_class(letter, acc),
        quality=quality,
        intervals=CHORD_QUALITIES[quality],
        bass=bass,
        bars=bars,
    )


def parse_chords(text: str, default_bars: float = 1.0) -> list[ChordSpec]:
    """Parse a whitespace/comma/bar-line separated chord string. Empty text is an error."""
    tokens = [x for x in _SPLIT_RE.split(text.strip()) if x]
    if not tokens:
        raise ChordParseError("no_chord_text")
    return [parse_chord(tok, default_bars) for tok in tokens]


def _format_bars(bars: float) -> str:
    if bars.is_integer():
        return str(int(bars))
    return f"{bars:.2f}".rstrip("0").rstrip(".")  # multiples of 0.25 need at most two decimals


def format_chord(spec: ChordSpec, flats: bool = False, *, default_bars: float = 1.0) -> str:
    """Canonical text for a chord, e.g. ``Bbm7/F:2``. Reads back to an equal ChordSpec.

    The ``:N`` suffix is left off when ``spec.bars == default_bars`` (the default 1.0 matches
    parse_chord's default), so a plain one-bar chord prints as ``Am``. Pass the same
    ``default_bars`` you parsed with to get the same compact text back.
    """
    text = pc_name(spec.root, flats) + spec.quality
    if spec.bass is not None:
        text += "/" + pc_name(spec.bass, flats)
    if spec.bars != float(default_bars):
        text += ":" + _format_bars(spec.bars)
    return text
