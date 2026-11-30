"""Speech-to-text for conductor voice alerts."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from ..config import settings
from ..logging import get_logger

logger = get_logger("transcription")

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
DEEPGRAM_STT_URL = "https://api.deepgram.com/v1/listen"


class TranscriptionError(RuntimeError):
    """The recording could not be transcribed by any configured provider."""


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str | None
    confidence: float | None
    provider: str


def _sarvam(audio: bytes, content_type: str) -> Transcript:
    if not settings.sarvam_api_key:
        raise TranscriptionError("Sarvam is not configured.")

    response = httpx.post(
        SARVAM_STT_URL,
        headers={"api-subscription-key": settings.sarvam_api_key},
        files={"file": ("alert.webm", audio, content_type or "audio/webm")},
        data={
            "model": settings.sarvam_stt_model,
            "language_code": settings.sarvam_stt_language,
            "mode": "transcribe",
        },
        timeout=settings.transcription_timeout_seconds,
    )
    if response.status_code >= 400:
        raise TranscriptionError(f"Sarvam returned {response.status_code}.")
    body = response.json()
    text = str(body.get("transcript") or "").strip()
    if not text:
        raise TranscriptionError("Sarvam returned an empty transcript.")
    confidence = body.get("language_probability")
    return Transcript(
        text=text,
        language=body.get("language_code"),
        confidence=float(confidence) if confidence is not None else None,
        provider="sarvam",
    )


def _deepgram(audio: bytes, content_type: str) -> Transcript:
    if not settings.deepgram_api_key:
        raise TranscriptionError("Deepgram is not configured.")

    response = httpx.post(
        DEEPGRAM_STT_URL,
        params={
            "model": settings.deepgram_stt_model,
            "smart_format": "true",
            "punctuate": "true",
            "language": settings.deepgram_stt_language,
        },
        headers={
            "Authorization": f"Token {settings.deepgram_api_key}",
            "Content-Type": content_type or "audio/webm",
        },
        content=audio,
        timeout=settings.transcription_timeout_seconds,
    )
    if response.status_code >= 400:
        raise TranscriptionError(f"Deepgram returned {response.status_code}.")
    body = response.json()
    try:
        channel = body["results"]["channels"][0]
        alternative = channel["alternatives"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise TranscriptionError("Deepgram returned an unexpected response.") from exc
    text = str(alternative.get("transcript") or "").strip()
    if not text:
        raise TranscriptionError("Deepgram returned an empty transcript.")
    confidence = alternative.get("confidence")
    return Transcript(
        text=text,
        language=channel.get("detected_language")
        or settings.deepgram_stt_language,
        confidence=float(confidence) if confidence is not None else None,
        provider="deepgram",
    )


def transcribe_audio(audio: bytes, content_type: str) -> Transcript:
    """Transcribe a short recording, preferring Sarvam for Indic languages."""
    if not audio:
        raise TranscriptionError("The recording was empty.")

    provider = settings.transcription_provider
    attempts: list[str] = []

    if provider in ("auto", "sarvam"):
        try:
            return _sarvam(audio, content_type)
        except Exception as exc:  # noqa: BLE001 - try the other provider
            attempts.append(f"sarvam: {exc}")
            logger.warning("sarvam transcription failed type=%s", type(exc).__name__)

    if provider in ("auto", "deepgram"):
        try:
            return _deepgram(audio, content_type)
        except Exception as exc:  # noqa: BLE001 - report the combined failure
            attempts.append(f"deepgram: {exc}")
            logger.warning("deepgram transcription failed type=%s", type(exc).__name__)

    logger.error(
        "transcription failed providers=%s attempts=%s", provider, attempts
    )
    raise TranscriptionError(
        "Voice transcription is unavailable right now. Type the alert instead."
    )
