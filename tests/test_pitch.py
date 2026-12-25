import pytest

from musiccore.pitch import FLAT_NAMES, MAJOR_SCALE, MINOR_SCALE, SHARP_NAMES, Key, pc_name, pitch_class, pitch_name


def test_pc_name_and_pitch_name():
    assert pc_name(1) == "C#" and pc_name(1, flats=True) == "Db"
    assert pc_name(13) == "C#"
    assert pitch_name(60) == "C4" and pitch_name(61, flats=True) == "Db4"
    assert len(SHARP_NAMES) == len(FLAT_NAMES) == 12


def test_scales():
    assert MAJOR_SCALE == {0, 2, 4, 5, 7, 9, 11}
    assert MINOR_SCALE == {0, 2, 3, 5, 7, 8, 10}


def test_key():
    assert Key(9, "minor").scale == frozenset({9, 11, 0, 2, 4, 5, 7})
    assert Key(10, "major").flats is True and Key(7, "major").flats is False
    assert str(Key(10, "major")) == "Bb major" and str(Key(6, "minor")) == "F# minor"
    assert Key(0, "major") == Key(0, "major")


@pytest.mark.parametrize("letter,acc,pc", [("C", "", 0), ("c", "", 0), ("B", "#", 0), ("C", "b", 11),
                                           ("F", "♯", 6), ("E", "♭", 3), ("A", "b", 8)])
def test_pitch_class(letter, acc, pc):
    assert pitch_class(letter, acc) == pc
