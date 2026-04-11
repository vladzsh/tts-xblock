"""Abstract base class for TTS backends."""

from __future__ import annotations

from abc import ABC, abstractmethod


class TTSBackendError(Exception):
    """Raised by TTS backends on failure."""


class TTSBackend(ABC):
    """Abstract base class for TTS backends.

    Subclasses must implement all abstract methods.
    Configure via Django settings:
        TTS_BACKEND = "dotted.path.to.BackendClass"
        TTS_BACKEND_OPTIONS = {"api_url": "...", ...}
    """

    def __init__(self, **options):
        self.options = options

    @abstractmethod
    def generate_audio(self, text: str, voice: str) -> bytes:
        """Generate audio from text. Returns OGG bytes.

        The backend is responsible for converting to OGG
        if the provider doesn't support it natively.

        Raises TTSBackendError on failure.
        """

    @abstractmethod
    def get_voices(self, lang: str | None = None) -> list[dict]:
        """Return available voices.

        Each element: {"id": "voice_id", "name": "Voice Name"}
        If lang is provided, filter by language.
        """

    @abstractmethod
    def get_supported_languages(self) -> list[dict]:
        """Return supported languages.

        Each element: {"code": "en", "name": "English"}
        """

    @abstractmethod
    def get_default_voice(self) -> str:
        """Return the default voice ID for this backend."""
