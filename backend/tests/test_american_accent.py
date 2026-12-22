"""Tests for the experimental American-accent score (the model itself is stubbed)."""
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from app.services import american_accent as aa
from app.models.schemas import AccentReport

REPORT = AccentReport(accuracy_score=90, fluency_score=90, completeness_score=100, pron_score=80)


def _cosines(**at):
    c = np.zeros(16)
    for i, v in at.items():
        c[int(i[1:])] = v
    return c


def test_margin_compares_north_american_with_the_closest_other():
    assert aa.margin(_cosines(_1=0.5, _4=0.2)) == 0.3
    assert aa.margin(_cosines(_2=0.5, _1=0.1)) == 0.5      # Canadian counts as North American
    assert aa.margin(_cosines(_4=0.4)) == -0.4


def test_score_scale_and_clipping():
    assert aa.to_score(0.27) == 100 and aa.to_score(-0.60) == 0
    assert aa.to_score(1.0) == 100 and aa.to_score(-1.0) == 0


def test_features_shape_and_normalization():
    f = aa.features(np.random.default_rng(0).normal(size=aa.WINDOW).astype(np.float32))
    assert f.shape == (501, 80)
    assert np.allclose(f.mean(axis=0), 0, atol=1e-3)


def test_short_recordings_get_no_score():
    with patch.object(aa, "to_pcm_16k", return_value=np.zeros(aa.WINDOW, dtype=np.float32)):
        assert aa.score(b"x") is None


def test_score_averages_windows():
    outputs = iter([_cosines(_1=0.27), _cosines(_4=0.60)])
    session = SimpleNamespace(run=lambda *_: [next(outputs)[None]])
    wave = np.random.default_rng(0).normal(size=2 * aa.WINDOW + 100).astype(np.float32)
    with patch.object(aa, "to_pcm_16k", return_value=wave), patch.object(aa, "_session", return_value=session):
        assert aa.score(b"x") == aa.to_score((0.27 - 0.60) / 2)


def _read_benchmark(client):
    return client.post(
        "/api/analyze", files={"audio": ("a.webm", b"x", "audio/webm")},
        data={"profile_id": "1", "program_day": "1", "activity_id": "benchmark-read"},
    )


def test_score_reaches_the_response_and_benchmark_trend(client, mock_transcribe, mock_pace):
    client.post("/api/profiles", json={"name": "Mahesh"})
    with (
        patch("app.services.pronunciation.is_available", return_value=True),
        patch("app.services.pronunciation.assess", return_value=REPORT.model_copy()),
        patch.object(aa, "is_available", return_value=True),
        patch.object(aa, "score", return_value=25.0),
    ):
        assert _read_benchmark(client).json()["accent"]["american_score"] == 25.0
    history = client.get("/api/program/benchmarks?profile_id=1").json()
    assert history["entries"][0]["american_score"] == 25.0
    assert history["entries"][0]["score"] == 80.0          # not part of the daily score
    assert history["weeks"][0]["avg_american_score"] == 25.0


def test_failure_does_not_lose_the_take(client, mock_transcribe, mock_pace):
    client.post("/api/profiles", json={"name": "Mahesh"})
    with (
        patch("app.services.pronunciation.is_available", return_value=True),
        patch("app.services.pronunciation.assess", return_value=REPORT.model_copy()),
        patch.object(aa, "is_available", return_value=True),
        patch.object(aa, "score", side_effect=RuntimeError("boom")),
    ):
        r = _read_benchmark(client)
    assert r.status_code == 200
    assert r.json()["accent"]["american_score"] is None
    assert r.json()["program"]["benchmark_recorded"] is True
