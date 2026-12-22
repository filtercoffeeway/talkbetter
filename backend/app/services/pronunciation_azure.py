"""Phase 3 — American-accent scoring via Azure Pronunciation Assessment.

Selected with PRONUNCIATION_PROVIDER=azure; needs AZURE_SPEECH_KEY/REGION.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from app.config import settings
from app.models.schemas import AccentReport, PhonemeScore, WeakSound, WordPronunciation
from app.services import accent_score
from app.services.audio import to_wav_16k
from app.services.pronunciation import PronunciationError

_ACCURACY_THRESHOLD = 80.0


def _failure_message(result, speechsdk) -> str:
    """Explain a result that isn't RecognizedSpeech."""
    if result.reason == speechsdk.ResultReason.NoMatch:
        return "Azure heard no speech in the recording. Check the microphone and try again."
    details = result.cancellation_details
    if details is None:
        return f"Azure accent scoring failed: {result.reason}"
    if details.code == speechsdk.CancellationErrorCode.AuthenticationFailure:
        return (
            "Azure rejected the speech key. Check AZURE_SPEECH_KEY and "
            f"AZURE_SPEECH_REGION in {settings.keys_file}."
        )
    return f"Azure accent scoring failed: {details.error_details or details.code}"


def assess(audio_bytes: bytes, reference_text: str, src_suffix: str = ".webm") -> AccentReport:
    """Score pronunciation of audio against the reference sentence via Azure."""
    import azure.cognitiveservices.speech as speechsdk

    wav_bytes = to_wav_16k(audio_bytes, src_suffix)

    speech_config = speechsdk.SpeechConfig(
        subscription=settings.azure_speech_key,
        region=settings.azure_speech_region,
    )
    speech_config.speech_recognition_language = "en-US"  # prosody is en-US only

    pron_config = speechsdk.PronunciationAssessmentConfig(
        reference_text=reference_text,
        grading_system=speechsdk.PronunciationAssessmentGradingSystem.HundredMark,
        granularity=speechsdk.PronunciationAssessmentGranularity.Phoneme,
        enable_miscue=True,
    )
    pron_config.enable_prosody_assessment()

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(wav_bytes)
        wav_path = tmp.name

    try:
        audio_cfg = speechsdk.audio.AudioConfig(filename=wav_path)
        recognizer = speechsdk.SpeechRecognizer(
            speech_config=speech_config,
            audio_config=audio_cfg,
        )
        pron_config.apply_to(recognizer)

        result = recognizer.recognize_once_async().get()

        if result.reason != speechsdk.ResultReason.RecognizedSpeech:
            raise PronunciationError(_failure_message(result, speechsdk))

        pron_result = speechsdk.PronunciationAssessmentResult(result)

        # The SDK only sets `words` / `phonemes` / `error_type` when Azure's JSON
        # includes them (e.g. an omitted word has no phonemes), and the property
        # getters raise AttributeError otherwise — hence the getattr defaults.
        problem_words: list[WordPronunciation] = []
        sounds: list[WeakSound] = []
        for word in getattr(pron_result, "words", None) or []:
            accuracy = getattr(word, "accuracy_score", 0.0)
            error_type = getattr(word, "error_type", None)
            if error_type in ("None", ""):
                error_type = None
            phonemes = [
                PhonemeScore(phoneme=p.phoneme, accuracy=p.accuracy_score)
                for p in (getattr(word, "phonemes", None) or [])
            ]
            sounds += [
                WeakSound(phoneme=p.phoneme, word=word.word, accuracy=p.accuracy)
                for p in phonemes
            ]
            if accuracy < _ACCURACY_THRESHOLD or error_type is not None:
                problem_words.append(
                    WordPronunciation(
                        word=word.word,
                        accuracy=accuracy,
                        error_type=error_type,
                        phonemes=phonemes,
                    )
                )

        prosody = getattr(pron_result, "prosody_score", None)
        weak = accent_score.weak_sounds_score([s.accuracy for s in sounds])
        return AccentReport(
            accuracy_score=pron_result.accuracy_score,
            fluency_score=pron_result.fluency_score,
            completeness_score=pron_result.completeness_score,
            pron_score=accent_score.headline(weak, pron_result.completeness_score),
            prosody_score=prosody,
            weak_sounds_score=weak,
            weak_sounds=accent_score.weakest_sounds(sounds),
            problem_words=problem_words,
        )
    finally:
        Path(wav_path).unlink(missing_ok=True)
