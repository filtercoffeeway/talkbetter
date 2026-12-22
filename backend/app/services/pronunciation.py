"""Phase 3 — American-accent scoring, dispatched by PRONUNCIATION_PROVIDER.

  azure -> pronunciation_azure  (Azure Pronunciation Assessment; needs a key)

A new provider is a new module returning the same AccentReport plus a branch
here, so switching stays a config change.
"""
from __future__ import annotations

from app.config import settings
from app.models.schemas import AccentReport


class PronunciationError(RuntimeError):
    """The provider couldn't score the recording; the message is shown to the user."""


def is_available() -> bool:
    """True when the configured provider has what it needs to run.

    Used by the router to skip Phase 3 gracefully instead of erroring.
    """
    if settings.pronunciation_provider == "azure":
        return bool(settings.azure_speech_key and settings.azure_speech_region)
    return False


def assess(audio_bytes: bytes, reference_text: str, src_suffix: str = ".webm") -> AccentReport:
    """Score pronunciation of `audio_bytes` against `reference_text`."""
    provider = settings.pronunciation_provider
    if provider == "azure":
        from app.services import pronunciation_azure as impl
    else:
        raise ValueError(f"Unknown PRONUNCIATION_PROVIDER: {provider!r}")
    return impl.assess(audio_bytes, reference_text, src_suffix)
