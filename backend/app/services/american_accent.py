"""Experimental: how American a recording sounds, 0-100.

Uses CommonAccent, a classifier of 16 English accents, through ONNX Runtime (no
PyTorch). Each 5-second window gets a similarity to every accent; the raw margin
is American-or-Canadian minus the closest other accent, averaged over windows.

The scale comes from a check on 88 real speakers (Speech Accent Archive, all
reading one paragraph): 100 = the median American, 0 = the lowest speaker of any
accent. Americans outranked Indian speakers 98% of the time and British speakers
always. Whether the score rises as one person's accent improves is NOT known, so
it stays out of the program's scores. Don't move the anchors mid-program.

Optional: without the model file (see scripts/export_accent_model.py) or
onnxruntime, is_available() is False and the score is left out.
"""
from __future__ import annotations

import importlib.util
from functools import lru_cache

import numpy as np

from app.config import settings
from app.services.audio import SAMPLE_RATE, to_pcm_16k

WINDOW = 5 * SAMPLE_RATE
MIN_WINDOWS = 2            # under 10 s is too little speech for a steady score
MARGIN_0, MARGIN_100 = -0.60, 0.27
_US, _CANADA = 1, 2        # positions in the model's 16 accents
_N_FFT, _HOP, _MELS = 400, 160, 80


def is_available() -> bool:
    return settings.accent_model_file.is_file() and importlib.util.find_spec("onnxruntime") is not None


@lru_cache(maxsize=1)
def _session():
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2  # leave cores for the web server
    return ort.InferenceSession(
        str(settings.accent_model_file), opts, providers=["CPUExecutionProvider"]
    )


@lru_cache(maxsize=1)
def _mel_filters() -> np.ndarray:
    mel = np.linspace(0, 2595 * np.log10(1 + SAMPLE_RATE / 2 / 700), _MELS + 2)
    hz = 700 * (10 ** (mel / 2595) - 1)
    center, band = hz[1:-1], np.diff(hz)[:-1]
    freqs = np.linspace(0, SAMPLE_RATE / 2, _N_FFT // 2 + 1)
    slope = (freqs[:, None] - center) / band
    return np.maximum(0, np.minimum(1 + slope, 1 - slope))


def features(window: np.ndarray) -> np.ndarray:
    """Log-mel features matching the ones the model was trained on (SpeechBrain Fbank)."""
    padded = np.pad(window.astype(np.float64), _N_FFT // 2)
    frames = np.lib.stride_tricks.sliding_window_view(padded, _N_FFT)[::_HOP]
    hamming = 0.54 - 0.46 * np.cos(2 * np.pi * np.arange(_N_FFT) / _N_FFT)
    power = np.abs(np.fft.rfft(frames * hamming)) ** 2
    db = 10 * np.log10(np.maximum(power @ _mel_filters(), 1e-10))
    db = np.maximum(db, db.max() - 80)
    return (db - db.mean(axis=0)).astype(np.float32)


def margin(cosines: np.ndarray) -> float:
    """American/Canadian similarity minus the closest other accent, for one window."""
    north_american = [_US, _CANADA]
    return float(cosines[north_american].max() - np.delete(cosines, north_american).max())


def to_score(raw: float) -> float:
    return round(float(np.clip(100 * (raw - MARGIN_0) / (MARGIN_100 - MARGIN_0), 0, 100)), 1)


def score(audio_bytes: bytes, src_suffix: str = ".webm") -> float | None:
    """0-100, or None if there is less than 10 seconds of audio."""
    wave = to_pcm_16k(audio_bytes, src_suffix)
    count = len(wave) // WINDOW
    if count < MIN_WINDOWS:
        return None
    session = _session()
    margins = [
        margin(session.run(None, {"feats": features(wave[i * WINDOW:(i + 1) * WINDOW])[None]})[0][0])
        for i in range(count)
    ]
    return to_score(float(np.mean(margins)))
