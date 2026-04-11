"""Kokoro-82M TTS backend via kokoro-fastapi."""

from __future__ import annotations

import requests

from tts.backends.base import TTSBackend, TTSBackendError

DEFAULT_API_URL = "http://localhost:8880"
DEFAULT_TIMEOUT = 30
DEFAULT_VOICES_TIMEOUT = 10


class KokoroBackend(TTSBackend):
    """TTS backend for Kokoro-82M via kokoro-fastapi.

    Options:
        api_url: Base URL of kokoro-fastapi (default: http://localhost:8880)
        timeout: Timeout for audio generation in seconds (default: 30)
        voices_timeout: Timeout for voice listing in seconds (default: 10)
    """

    def __init__(self, **options):
        super().__init__(**options)
        self.api_url = self.options.get("api_url", DEFAULT_API_URL)
        self.timeout = self.options.get("timeout", DEFAULT_TIMEOUT)
        self.voices_timeout = self.options.get("voices_timeout", DEFAULT_VOICES_TIMEOUT)

    def generate_audio(self, text: str, voice: str) -> bytes:
        try:
            response = requests.post(
                f"{self.api_url}/v1/audio/speech",
                json={
                    "model": "kokoro",
                    "input": text,
                    "voice": voice,
                    "response_format": "opus",
                    "stream": False,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.content
        except requests.exceptions.RequestException as exc:
            raise TTSBackendError(str(exc)) from exc

    def get_voices(self, lang: str | None = None) -> list[dict]:
        try:
            response = requests.get(
                f"{self.api_url}/v1/audio/voices",
                timeout=self.voices_timeout,
            )
            response.raise_for_status()
            voices = response.json().get("voices", [])
        except requests.exceptions.RequestException as exc:
            raise TTSBackendError(str(exc)) from exc

        result = []
        for v in voices:
            if isinstance(v, str):
                result.append({"id": v, "name": v})
            else:
                result.append({"id": v.get("id", ""), "name": v.get("name", str(v))})

        if lang:
            result = [v for v in result if v["id"].startswith(lang)]

        return result

    def get_supported_languages(self) -> list[dict]:
        return [
            {"code": "a", "name": "American English"},
            {"code": "b", "name": "British English"},
            {"code": "e", "name": "Spanish"},
            {"code": "f", "name": "French"},
            {"code": "h", "name": "Hindi"},
            {"code": "i", "name": "Italian"},
            {"code": "j", "name": "Japanese"},
            {"code": "p", "name": "Brazilian Portuguese"},
            {"code": "z", "name": "Mandarin Chinese"},
        ]

    def get_default_voice(self) -> str:
        return "af_heart"
