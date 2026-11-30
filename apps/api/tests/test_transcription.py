from __future__ import annotations

import pytest

from app.config import settings
from app.domain.schemas import TranscriptionOut
from app.services import transcription
from app.services.transcription import Transcript, TranscriptionError


class FakeResponse:
    def __init__(self, status_code: int, body: dict) -> None:
        self.status_code = status_code
        self._body = body

    def json(self) -> dict:
        return self._body


def _sarvam_body(text: str = "एसी ठीक से काम नहीं कर रही है") -> dict:
    return {
        "transcript": text,
        "language_code": "hi-IN",
        "language_probability": 0.98,
    }


def test_sarvam_is_preferred_and_parsed(monkeypatch):
    monkeypatch.setattr(settings, "transcription_provider", "auto")
    monkeypatch.setattr(settings, "sarvam_api_key", "test-sarvam")
    calls: list[str] = []

    def fake_post(url, **kwargs):
        calls.append(url)
        return FakeResponse(200, _sarvam_body())

    monkeypatch.setattr(transcription.httpx, "post", fake_post)
    result = transcription.transcribe_audio(b"audio", "audio/webm")

    assert result == Transcript(
        text="एसी ठीक से काम नहीं कर रही है",
        language="hi-IN",
        confidence=0.98,
        provider="sarvam",
    )
    assert calls == [transcription.SARVAM_STT_URL]


def test_auto_falls_back_to_deepgram(monkeypatch):
    monkeypatch.setattr(settings, "transcription_provider", "auto")
    monkeypatch.setattr(settings, "sarvam_api_key", "test-sarvam")
    monkeypatch.setattr(settings, "deepgram_api_key", "test-deepgram")
    calls: list[str] = []

    def fake_post(url, **kwargs):
        calls.append(url)
        if url == transcription.SARVAM_STT_URL:
            return FakeResponse(503, {})
        return FakeResponse(
            200,
            {
                "results": {
                    "channels": [
                        {
                            "detected_language": "en",
                            "alternatives": [
                                {"transcript": "The AC is not cooling.", "confidence": 0.91}
                            ],
                        }
                    ]
                }
            },
        )

    monkeypatch.setattr(transcription.httpx, "post", fake_post)
    result = transcription.transcribe_audio(b"audio", "audio/webm")

    assert result.text == "The AC is not cooling."
    assert result.provider == "deepgram"
    assert calls == [transcription.SARVAM_STT_URL, transcription.DEEPGRAM_STT_URL]


def test_transcription_rejects_empty_audio():
    with pytest.raises(TranscriptionError):
        transcription.transcribe_audio(b"", "audio/webm")


def test_transcribe_endpoint_accepts_audio_and_returns_text(client, monkeypatch):
    monkeypatch.setattr(
        "app.routers.conductor.transcribe_audio",
        lambda audio, content_type: Transcript(
            text="सीट पर पानी गिर रहा है",
            language="hi-IN",
            confidence=0.9,
            provider="sarvam",
        ),
    )
    response = client.post(
        "/api/conductor/transcribe",
        files={"file": ("alert.webm", b"fake-audio", "audio/webm")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["text"] == "सीट पर पानी गिर रहा है"
    assert body["language"] == "hi-IN"
    assert body["provider"] == "sarvam"
    assert TranscriptionOut.model_validate(body)


def test_transcribe_endpoint_rejects_non_audio(client):
    response = client.post(
        "/api/conductor/transcribe",
        files={"file": ("note.txt", b"not audio", "text/plain")},
    )
    assert response.status_code == 400
