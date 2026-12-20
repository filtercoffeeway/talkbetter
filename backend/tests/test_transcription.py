"""Transcription dispatch + the Groq provider (no network: the client is faked)."""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.config import settings
from app.services import transcription, transcription_groq


def test_unknown_provider_raises():
    with patch.object(settings, "transcription_provider", "nope"):
        with pytest.raises(ValueError):
            transcription.transcribe(b"x", "a.webm")
        assert transcription.is_available() is False


def test_groq_available_only_with_key():
    with patch.object(settings, "transcription_provider", "groq"):
        assert transcription.is_available() is False
        with patch.object(settings, "groq_api_key", "k"):
            assert transcription.is_available() is True


def test_dispatch_routes_to_groq():
    with (
        patch.object(settings, "transcription_provider", "groq"),
        patch.object(transcription_groq, "transcribe", return_value="T") as impl,
    ):
        assert transcription.transcribe(b"abc", "x.webm") == "T"
        impl.assert_called_once_with(b"abc", "x.webm")


def _verbose_json():
    return {
        "text": " Um, so I think, uh, it works.",
        "duration": 4.5,
        "words": [
            {"word": " Um", "start": 0.0, "end": 0.3},
            {"word": "so", "start": 0.4, "end": 0.6},
            {"word": "I", "start": 0.7, "end": 0.8},
            {"word": "think", "start": 0.8, "end": 1.1},
            {"word": "uh", "start": 2.9, "end": 3.1},
            {"word": "it", "start": 3.2, "end": 3.3},
            {"word": "works", "start": 3.3, "end": 3.7},
        ],
        "segments": [{"text": "...", "start": 0.0, "end": 3.7}],
    }


def test_groq_request_and_parse():
    fake = MagicMock()
    fake.audio.transcriptions.create.return_value = _verbose_json()
    with (
        patch.object(transcription_groq, "_client", fake),
        patch.object(settings, "groq_whisper_model", "whisper-large-v3-turbo"),
    ):
        t = transcription_groq.transcribe(b"audio", "clip.webm")

    kwargs = fake.audio.transcriptions.create.call_args.kwargs
    assert kwargs["file"] == ("clip.webm", b"audio")
    assert kwargs["model"] == "whisper-large-v3-turbo"
    assert kwargs["response_format"] == "verbose_json"
    assert "word" in kwargs["timestamp_granularities"]
    assert kwargs["prompt"] == transcription.VERBATIM_PROMPT

    assert t.text == "Um, so I think, uh, it works."
    assert t.duration_sec == 4.5
    assert [w.word for w in t.words] == ["Um", "so", "I", "think", "uh", "it", "works"]
    assert t.words[4].start == 2.9


def test_groq_parses_sdk_model_extras_and_missing_duration():
    """SDK objects keep verbose_json fields in model_extra; duration may be absent."""
    data = _verbose_json()
    del data["duration"]
    result = SimpleNamespace(text=data["text"], model_extra={k: v for k, v in data.items() if k != "text"})
    t = transcription_groq._to_transcript(result)
    assert len(t.words) == 7
    assert t.duration_sec == 3.7   # falls back to the last segment/word end


def test_analyze_without_transcription_key_returns_503(client):
    r = client.post("/api/analyze", files={"audio": ("a.webm", b"x", "audio/webm")})
    assert r.status_code == 503
    assert "GROQ_API_KEY" in r.json()["detail"]
