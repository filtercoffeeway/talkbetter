"""Phase 1 — Speech-to-text, dispatched by TRANSCRIPTION_PROVIDER.

  groq -> transcription_groq  (Whisper hosted by Groq; needs GROQ_API_KEY)

There are no local speech models: the backend is light enough for a Raspberry
Pi. A new provider is a new module returning the same Transcript plus a branch
here, so switching stays a config change.
"""
from __future__ import annotations

from app.config import settings
from app.models.schemas import Transcript

# Whisper is trained on cleaned-up subtitles, so it quietly drops "um"/"uh" —
# exactly what filler tracking needs to see. A disfluent prompt nudges it to
# transcribe verbatim. Shared by every Whisper-based provider.
VERBATIM_PROMPT = "Umm, so, uh, I was like, you know, hmm, thinking that, uh, we could"


def is_available() -> bool:
    """True when the configured provider has what it needs to run."""
    if settings.transcription_provider == "groq":
        return bool(settings.groq_api_key)
    return False


def describe() -> str:
    """Short label for the startup banner, e.g. 'groq/whisper-large-v3-turbo'."""
    if settings.transcription_provider == "groq":
        return f"groq/{settings.groq_whisper_model}"
    return settings.transcription_provider


def transcribe(audio_bytes: bytes, filename: str | None = None) -> Transcript:
    """Transcribe audio bytes to text + word timings."""
    provider = settings.transcription_provider
    if provider == "groq":
        from app.services import transcription_groq as impl
    else:
        raise ValueError(f"Unknown TRANSCRIPTION_PROVIDER: {provider!r}")
    return impl.transcribe(audio_bytes, filename)
