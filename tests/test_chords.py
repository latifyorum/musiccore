import itertools

import pytest

from musiccore.chords import (
    CHORD_QUALITIES,
    QUALITY_ALIASES,
    ChordParseError,
    ChordSpec,
    format_chord,
    parse_chord,
    parse_chords,
)

# riffgen's MANUAL_QUALITIES / _QUALITY_ALIASES as they were before the merge. Everything valid
# then must read the same now.
OLD_QUALITIES = {
    "": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "sus2": (0, 2, 7),
    "sus4": (0, 5, 7), "7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10),
    "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9), "5": (0, 7),
    "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9),
    "9": (0, 4, 7, 10, 14), "m9": (0, 3, 7, 10, 14), "maj9": (0, 4, 7, 11, 14),
    "add9": (0, 4, 7, 14), "madd9": (0, 3, 7, 14), "mmaj7": (0, 3, 7, 11),
}
OLD_ALIASES = {
    "maj": "", "M": "", "min": "m", "-": "m", "min7": "m7", "-7": "m7",
    "M7": "maj7", "Δ": "maj7", "Δ7": "maj7", "mM7": "mmaj7",
    "+": "aug", "°": "dim", "°7": "dim7", "ø": "m7b5", "ø7": "m7b5", "sus": "sus4",
}
NEW_QUALITIES = {
    "7sus4": (0, 5, 7, 10), "7b9": (0, 4, 7, 10, 13), "7#9": (0, 4, 7, 10, 15),
    "7b5": (0, 4, 6, 10), "7#5": (0, 4, 8, 10), "maj7#11": (0, 4, 7, 11, 18),
    "69": (0, 4, 7, 9, 14), "11": (0, 4, 7, 10, 14, 17), "m11": (0, 3, 7, 10, 14, 17),
    "13": (0, 4, 7, 10, 14, 21),
}


def spec(text, **kw):
    return parse_chord(text, **kw)


# ------------------------------------------------------------ table / compatibility
def test_old_riffgen_qualities_are_unchanged():
    for name, ivs in OLD_QUALITIES.items():
        assert CHORD_QUALITIES[name] == ivs


def test_new_qualities_have_the_specified_intervals():
    for name, ivs in NEW_QUALITIES.items():
        assert CHORD_QUALITIES[name] == ivs
    assert set(CHORD_QUALITIES) == set(OLD_QUALITIES) | set(NEW_QUALITIES)


@pytest.mark.parametrize("alias,canonical", sorted(OLD_ALIASES.items()))
def test_old_aliases_still_resolve(alias, canonical):
    assert spec("C" + alias).quality == canonical


@pytest.mark.parametrize("alias,canonical", [
    ("7sus", "7sus4"), ("aug7", "7#5"), ("+7", "7#5"), ("M9", "maj9"), ("min9", "m9"),
    ("min7b5", "m7b5"), ("m7-5", "m7b5"), ("m7(b5)", "m7b5"), ("-9", "m9"), ("mMaj7", "mmaj7"),
])
def test_new_aliases(alias, canonical):
    assert spec("C" + alias).quality == canonical


def test_every_alias_points_at_a_real_quality():
    assert all(target in CHORD_QUALITIES for target in QUALITY_ALIASES.values())


def test_old_riffgen_tone_expectations():
    def tones(s):
        c = spec(s)
        return c.quality, c.tones

    assert tones("Cm9") == ("m9", (0, 3, 7, 10, 2))
    assert tones("C6") == ("6", (0, 4, 7, 9))
    assert tones("Cadd9") == ("add9", (0, 4, 7, 2))
    assert tones("CM7") == ("maj7", (0, 4, 7, 11))
    assert tones("C+") == ("aug", (0, 4, 8))
    assert tones("C-") == ("m", (0, 3, 7))
    assert tones("Cmaj") == ("", (0, 4, 7))
    assert tones("Bb") == ("", (10, 2, 5))
    assert [c.tones for c in parse_chords("Am Dm G C")] == [(9, 0, 4), (2, 5, 9), (7, 11, 2), (0, 4, 7)]


# ------------------------------------------------------------------ normalisation
@pytest.mark.parametrize("text,quality", [
    ("C(add9)", "add9"), ("Cm7(b5)", "m7b5"), ("Cm(maj7)", "mmaj7"), ("C7(#9)", "7#9"),
    ("C7(♭9)", "7b9"), ("Cm7♭5", "m7b5"), ("C7♯5", "7#5"), ("Cmaj7♯11", "maj7#11"),
    ("C6/9", "69"), ("Cm9/G", "m9"),
    ("CMaj7", "maj7"), ("CMAJ7", "maj7"), ("CMin9", "m9"), ("CMIN7", "m7"), ("CDim", "dim"),
    ("CDIM7", "dim7"), ("CAug", "aug"), ("CSUS4", "sus4"), ("CSus", "sus4"), ("CAdd9", "add9"),
    ("CMaj", ""),
])
def test_normalisation(text, quality):
    assert spec(text).quality == quality


def test_one_letter_M_and_m_stay_case_sensitive():
    assert spec("CM").quality == ""
    assert spec("Cm").quality == "m"
    assert spec("CM7").quality == "maj7"
    assert spec("Cm7").quality == "m7"
    assert spec("CM9").quality == "maj9"
    assert spec("Cm9").quality == "m9"


def test_six_nine_with_slash_bass():
    c = spec("C6/9/E")
    assert (c.quality, c.bass) == ("69", 4)


def test_accidentals_in_root_and_bass():
    assert spec("F#m").root == 6 and spec("F♯m").root == 6
    assert spec("Bbm").root == 10 and spec("B♭m").root == 10
    assert spec("C/Bb").bass == 10 and spec("C/B♭").bass == 10 and spec("C/F♯").bass == 6
    assert spec("am").root == 9 and spec("am").quality == "m"


# ------------------------------------------------------------------------ errors
@pytest.mark.parametrize("bad", [
    "Cm5", "Cmb5", "Cmaj7b5", "Cm11x", "Cadd", "C#x", "X", "H", "C/", "C/H", "C//E", "C/E/G",
    "Cm7b5x", "Csus3", "C7sus2", "Cdim9", "C13b9", "Cmajor", "C69x",
    "C(", "C)", "C()", "C(add9", "Cadd9)", "C((add9))", "C)add9(", "Cm7(b5)(", "C()x",
])
def test_unknown_chords_always_raise(bad):
    with pytest.raises(ValueError):
        spec(bad)
    with pytest.raises(ChordParseError) as e:
        parse_chords(bad)
    assert e.value.code == "bad_chord"
    assert e.value.params == {"token": bad}


def test_no_silent_major_fallback_for_suffixes_bassgen_used_to_swallow():
    # old bassgen read these as Cm7 / C / Cm / C / C / Cm / C
    assert spec("Cm7b5").quality == "m7b5"
    assert spec("Caug").quality == "aug"
    assert spec("Cm9").quality == "m9"
    assert spec("CM7").quality == "maj7"
    assert spec("Csus2").intervals == (0, 2, 7)
    assert spec("Cdim7").intervals == (0, 3, 6, 9)
    for bad in ["Cm7b9x", "Caug9", "C7alt"]:
        with pytest.raises(ValueError):
            spec(bad)


def test_empty_text_is_an_error():
    for text in ["", "   ", " , | "]:
        with pytest.raises(ChordParseError) as e:
            parse_chords(text)
        assert e.value.code == "no_chord_text"


def test_error_is_a_value_error_with_english_message():
    with pytest.raises(ValueError, match="Could not parse chord token: 'Zm'"):
        parse_chords("Am Zm")


# --------------------------------------------------------------------- data model
def test_intervals_keep_the_octave_and_tones_reduce_it():
    c = spec("C9")
    assert c.intervals == (0, 4, 7, 10, 14)
    assert c.tones == (0, 4, 7, 10, 2)
    assert spec("G13").intervals == (0, 4, 7, 10, 14, 21)
    assert spec("G13").tones == (7, 11, 2, 5, 9, 4)  # G B D F A E


def test_slash_chord_is_a_different_chord_from_the_plain_one():
    assert spec("C/E") != spec("C")
    assert spec("C/E").bass == 4 and spec("C").bass is None
    assert spec("C/E").root == 0 and spec("C/E").quality == ""


def test_slash_bass_in_tones():
    assert spec("C/G").tones == (0, 4, 7)              # already a chord tone
    assert spec("Am7/E").tones == (9, 0, 4, 7)
    assert spec("C/D").tones == (0, 4, 7, 2)           # not in the chord: appended
    assert spec("C/D").root == 0


def test_chordspec_is_frozen_hashable_and_validated():
    c = spec("Am7")
    with pytest.raises(Exception):
        c.root = 3
    assert len({spec("Am7"), spec("Am7"), spec("Am7:2")}) == 2
    with pytest.raises(ValueError):
        ChordSpec(0, "nope", (0, 4, 7))
    with pytest.raises(ValueError):
        ChordSpec(0, "m", (0, 4, 7))           # intervals disagree with the quality
    with pytest.raises(ValueError):
        ChordSpec(12, "", (0, 4, 7))
    with pytest.raises(ValueError):
        ChordSpec(0, "", (0, 4, 7), bass=-1)
    with pytest.raises(ValueError):
        ChordSpec(0, "", (0, 4, 7), bars=0.3)
    assert ChordSpec(0, "", [0, 4, 7], None, 2).intervals == (0, 4, 7)  # list and int are accepted


# ------------------------------------------------------------------------ duration
@pytest.mark.parametrize("text,bars", [("Am", 1.0), ("Am:1", 1.0), ("Am:2", 2.0), ("Am:0.5", 0.5),
                                       ("Am:1.5", 1.5), ("Am:0.25", 0.25), ("Am:0.75", 0.75),
                                       ("Am:16", 16.0), ("Am7/E:2", 2.0), ("Am:1.50", 1.5)])
def test_valid_durations(text, bars):
    assert spec(text).bars == bars


def test_default_bars_is_used_when_no_duration():
    assert spec("Am", default_bars=2).bars == 2.0
    assert spec("Am:3", default_bars=2).bars == 3.0   # the token wins
    assert [c.bars for c in parse_chords("Am F:0.5 C", default_bars=4)] == [4.0, 0.5, 4.0]


@pytest.mark.parametrize("bad", ["Am:", "Am:0", "Am:0.0", "Am:-1", "Am:0.3", "Am:0.1", "Am:1.1", "Am:abc",
                                 "Am:1e1", "Am:1,5", "Am:inf", "Am:nan", "Am:2:3", "Am:2/E", "Am: 2",
                                 "Am:.5", "Am:1.", "Am:" + "9" * 400])
def test_invalid_durations(bad):
    with pytest.raises(ValueError):
        parse_chords(bad)


def test_bad_duration_error_code_and_token():
    with pytest.raises(ChordParseError) as e:
        parse_chords("Am F:0.3 C")
    assert e.value.code == "bad_duration" and e.value.params == {"token": "F:0.3"}


def test_bad_default_bars_is_a_programming_error():
    for bad in (0, -1, 0.3, float("nan"), float("inf"), "x"):
        with pytest.raises(ValueError):
            parse_chord("Am", default_bars=bad)


# -------------------------------------------------------------------- parse_chords
def test_separators():
    got = parse_chords("Am F, C | G,Dm  |  E7\nBb")
    assert [(c.root, c.quality) for c in got] == [(9, "m"), (5, ""), (0, ""), (7, ""), (2, "m"), (4, "7"), (10, "")]


def test_slash_is_not_a_separator():
    got = parse_chords("C/G Am7/E")
    assert [(c.root, c.bass) for c in got] == [(0, 7), (9, 4)]


# ------------------------------------------------------------------------- format
def test_format_examples():
    assert format_chord(spec("Am")) == "Am"
    assert format_chord(spec("Bbmaj7")) == "A#maj7"
    assert format_chord(spec("Bbmaj7"), flats=True) == "Bbmaj7"
    assert format_chord(spec("Am7/E:2")) == "Am7/E:2"
    assert format_chord(spec("C/Bb:0.5"), flats=True) == "C/Bb:0.5"
    assert format_chord(spec("C/A#:1.5")) == "C/A#:1.5"
    assert format_chord(spec("Cm(Maj7)")) == "Cmmaj7"
    assert format_chord(spec("C6/9")) == "C69"
    assert format_chord(spec("Am:1")) == "Am"            # one bar is the default and is left off
    assert format_chord(spec("Am:2"), default_bars=2) == "Am"
    assert format_chord(spec("Am", default_bars=2), default_bars=2) == "Am"
    assert format_chord(spec("Am:1", default_bars=2), default_bars=2) == "Am:1"


@pytest.mark.parametrize("flats", [False, True])
def test_round_trip_every_quality_and_root(flats):
    for root, quality in itertools.product(range(12), CHORD_QUALITIES):
        x = ChordSpec(root, quality, CHORD_QUALITIES[quality])
        assert parse_chord(format_chord(x, flats)) == x, (root, quality)


@pytest.mark.parametrize("flats", [False, True])
def test_round_trip_with_bass_and_durations(flats):
    for quality in CHORD_QUALITIES:
        for root, bass, bars in itertools.product((0, 6, 10, 11), (None, 0, 3, 6, 10, 11), (0.25, 1, 1.5, 4, 16)):
            x = ChordSpec(root, quality, CHORD_QUALITIES[quality], bass, bars)
            assert parse_chord(format_chord(x, flats)) == x, format_chord(x, flats)


def test_round_trip_with_other_default_bars():
    for quality in ("", "m7", "69"):
        for bars in (0.25, 1, 2, 3.5):
            x = ChordSpec(5, quality, CHORD_QUALITIES[quality], 9, bars)
            for default in (0.5, 1, 2):
                text = format_chord(x, default_bars=default)
                assert parse_chord(text, default_bars=default) == x
            assert parse_chord(format_chord(x)) == x


def test_formatted_text_round_trips_as_a_progression():
    text = "Am7/E C:2 F#m7b5 G7#9/B:0.5 Dmaj7#11"
    again = " ".join(format_chord(c) for c in parse_chords(text))
    assert parse_chords(again) == parse_chords(text)
