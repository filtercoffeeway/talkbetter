"""The headline pronunciation-clarity score, computed from a provider's raw scores.

Azure's own overall score mostly says "every word was recognizable", so readings
bunch up in the 90s. This one looks only at the weakest fifth of the sounds:

    pron_score = weak_sounds_score * completeness / 100

It measures clarity, not accent: in a check with US, British and Indian synthetic
voices all three scored alike. Prosody is reported but left out of the headline
because it barely moved between readers (88.5-89.9).

Don't change these numbers mid-program: they set the scale of the 30-day trend.
"""
from __future__ import annotations

import math

from app.models.schemas import WeakSound

WEAK_FRACTION = 0.2       # share of sounds that make up weak_sounds_score
WEAK_SOUND_CUTOFF = 80.0  # sounds at or above this are never listed as weak
MAX_WEAK_SOUNDS = 5


def weak_sounds_score(accuracies: list[float]) -> float | None:
    """Mean accuracy of the lowest WEAK_FRACTION of sounds (at least one)."""
    if not accuracies:
        return None
    n = math.ceil(len(accuracies) * WEAK_FRACTION)
    return round(sum(sorted(accuracies)[:n]) / n, 1)


def weakest_sounds(sounds: list[WeakSound]) -> list[WeakSound]:
    """The lowest-scoring sounds below the cutoff, each sound listed once."""
    picked: dict[str, WeakSound] = {}
    for s in sorted(sounds, key=lambda s: s.accuracy):
        if s.accuracy < WEAK_SOUND_CUTOFF:
            picked.setdefault(s.phoneme, s)
    return list(picked.values())[:MAX_WEAK_SOUNDS]


def headline(weak: float | None, completeness: float) -> float:
    """The weakest-sounds score, scaled down for skipped words."""
    return round((weak or 0.0) * completeness / 100, 1)
