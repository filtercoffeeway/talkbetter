"""Phase 1 — Speech-to-text, dispatched by TRANSCRIPTION_PROVIDER.

  local -> transcription_local  (faster-whisper on this machine; no key)
  groq  -> transcription_groq   (Whisper hosted by Groq; needs GROQ_API_KEY)

Both return the same Transcript (text + word timings + duration), so switching
is a config change only.
"""
from __future__ import annotations

import importlib.util

from app.config import settings
from app.models.schemas import Transcript

# Whisper is trained on cleaned-up subtitles, so it quietly drops "um"/"uh" —
# exactly what filler tracking needs to see. A disfluent prompt nudges it to
# transcribe verbatim. Shared by every Whisper-based provider.
VERBATIM_PROMPT = "Umm, so, uh, I was like, you know, hmm, thinking that, uh, we could"


def is_available() -> bool:
    """True when the configured provider has what it needs to run."""
    provider = settings.transcription_provider
    if provider == "groq":
        return bool(settings.groq_api_key)
    if provider == "local":
        return importlib.util.find_spec("faster_whisper") is not None
    return False


def describe() -> str:
    """Short label for the startup banner, e.g. 'groq/whisper-large-v3-turbo'."""
    provider = settings.transcription_provider
    if provider == "groq":
        return f"groq/{settings.groq_whisper_model}"
    if provider == "local":
        return f"local/whisper-{settings.whisper_model}"
    return provider


def transcribe(audio_bytes: bytes, filename: str | None = None) -> Transcript:
    """Transcribe audio bytes to text + word timings."""
    provider = settings.transcription_provider
    if provider == "groq":
        from app.services import transcription_groq as impl
    elif provider == "local":
        from app.services import transcription_local as impl
    else:
        raise ValueError(f"Unknown TRANSCRIPTION_PROVIDER: {provider!r}")
    return impl.transcribe(audio_bytes, filename)
