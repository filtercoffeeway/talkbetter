"""Phase 1 — Speech-to-text with Whisper hosted by Groq (cloud, needs a key).

Selected with TRANSCRIPTION_PROVIDER=groq; needs GROQ_API_KEY. Same Whisper
model family as the local provider, with the same verbatim prompt, so filler
and pace numbers stay comparable. Audio is sent as uploaded (webm/opus is
accepted), so no ffmpeg step.
"""
from __future__ import annotations

from typing import Any

from app.config import settings
from app.models.schemas import Transcript, WordTiming
from app.services.transcription import VERBATIM_PROMPT

_client = None


def _get_client():
    global _client
    if _client is None:
        from groq import Groq

        _client = Groq(api_key=settings.groq_api_key)
    return _client


def _field(obj: Any, name: str, default: Any = None) -> Any:
    """Read `name` from an SDK model or a dict.

    The SDK's Transcription model only declares `text`; the verbose_json extras
    (words, segments, duration) arrive as undeclared fields.
    """
    if isinstance(obj, dict):
        return obj.get(name, default)
    value = getattr(obj, name, None)
    if value is None:
        extra = getattr(obj, "model_extra", None) or {}
        value = extra.get(name, default)
    return value


def _to_transcript(result: Any) -> Transcript:
    words = [
        WordTiming(
            word=str(_field(w, "word", "")).strip(),
            start=float(_field(w, "start", 0.0)),
            end=float(_field(w, "end", 0.0)),
        )
        for w in (_field(result, "words") or [])
    ]
    words = [w for w in words if w.word]

    duration = _field(result, "duration")
    if duration is None:
        segments = _field(result, "segments") or []
        ends = [float(_field(s, "end", 0.0)) for s in segments] + [w.end for w in words]
        duration = max(ends, default=0.0)

    return Transcript(
        text=str(_field(result, "text", "")).strip(),
        words=words,
        duration_sec=float(duration),
    )


def transcribe(audio_bytes: bytes, filename: str | None = None) -> Transcript:
    """Transcribe audio bytes to text + word timings via Groq's Whisper API."""
    result = _get_client().audio.transcriptions.create(
        file=(filename or "audio.webm", audio_bytes),
        model=settings.groq_whisper_model,
        prompt=VERBATIM_PROMPT,
        language="en",
        temperature=0.0,
        response_format="verbose_json",
        timestamp_granularities=["word", "segment"],
    )
    return _to_transcript(result)
