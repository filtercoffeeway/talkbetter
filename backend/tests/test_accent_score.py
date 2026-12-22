"""Tests for the headline pronunciation-clarity score."""
from app.models.schemas import WeakSound
from app.services import accent_score


def test_weak_sounds_score_uses_lowest_fifth():
    assert accent_score.weak_sounds_score([100.0] * 8 + [40.0, 60.0]) == 50.0
    assert accent_score.weak_sounds_score([70.0, 100.0]) == 70.0  # at least one sound
    assert accent_score.weak_sounds_score([]) is None


def test_weakest_sounds_sorted_deduped_and_below_cutoff():
    sounds = [
        WeakSound(phoneme="th", word="three", accuracy=50),
        WeakSound(phoneme="th", word="thirty", accuracy=30),
        WeakSound(phoneme="v", word="Victor", accuracy=20),
        WeakSound(phoneme="r", word="brother", accuracy=80),
    ]
    assert [(s.phoneme, s.word) for s in accent_score.weakest_sounds(sounds)] == [
        ("v", "Victor"), ("th", "thirty"),
    ]


def test_headline_penalizes_skipped_words():
    assert accent_score.headline(60, 100) == 60.0
    assert accent_score.headline(60, 50) == 30.0
    assert accent_score.headline(None, 100) == 0.0
