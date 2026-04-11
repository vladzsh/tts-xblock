"""Tests for TTS backend abstraction."""

import unittest

from tts.backends.base import TTSBackend, TTSBackendError


class TestTTSBackendBase(unittest.TestCase):
    """Test that TTSBackend ABC enforces the contract."""

    def test_cannot_instantiate_abc(self):
        """TTSBackend cannot be instantiated directly."""
        with self.assertRaises(TypeError):
            TTSBackend()

    def test_concrete_class_must_implement_all_methods(self):
        """A subclass missing any abstract method cannot be instantiated."""
        class IncompleteBackend(TTSBackend):
            def generate_audio(self, text, voice):
                pass
            # missing get_voices, get_supported_languages, get_default_voice

        with self.assertRaises(TypeError):
            IncompleteBackend()

    def test_concrete_class_with_all_methods(self):
        """A subclass implementing all methods can be instantiated."""
        class FakeBackend(TTSBackend):
            def generate_audio(self, text, voice):
                return b"audio"
            def get_voices(self, lang=None):
                return []
            def get_supported_languages(self):
                return []
            def get_default_voice(self):
                return "default"

        backend = FakeBackend()
        self.assertEqual(backend.generate_audio("hi", "v"), b"audio")
        self.assertEqual(backend.get_default_voice(), "default")

    def test_options_stored(self):
        """Options passed to __init__ are stored."""
        class FakeBackend(TTSBackend):
            def generate_audio(self, text, voice):
                pass
            def get_voices(self, lang=None):
                pass
            def get_supported_languages(self):
                pass
            def get_default_voice(self):
                pass

        backend = FakeBackend(api_url="http://example.com", timeout=60)
        self.assertEqual(backend.options["api_url"], "http://example.com")
        self.assertEqual(backend.options["timeout"], 60)

    def test_tts_backend_error(self):
        """TTSBackendError can be raised and caught."""
        with self.assertRaises(TTSBackendError):
            raise TTSBackendError("connection refused")
