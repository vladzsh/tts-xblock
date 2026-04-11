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


from unittest.mock import patch, MagicMock
import requests as requests_lib

from tts.backends.kokoro import KokoroBackend, DEFAULT_API_URL, DEFAULT_TIMEOUT, DEFAULT_VOICES_TIMEOUT


class TestKokoroBackend(unittest.TestCase):
    """Test KokoroBackend implementation."""

    def test_default_constants(self):
        """Backend uses default constants when no options provided."""
        backend = KokoroBackend()
        self.assertEqual(backend.api_url, DEFAULT_API_URL)
        self.assertEqual(backend.timeout, DEFAULT_TIMEOUT)
        self.assertEqual(backend.voices_timeout, DEFAULT_VOICES_TIMEOUT)

    def test_custom_options(self):
        """Backend uses custom options when provided."""
        backend = KokoroBackend(api_url="http://custom:9999", timeout=60)
        self.assertEqual(backend.api_url, "http://custom:9999")
        self.assertEqual(backend.timeout, 60)

    @patch('tts.backends.kokoro.requests.post')
    def test_generate_audio_success(self, mock_post):
        """Successful audio generation returns OGG bytes."""
        fake_ogg = b'\x4f\x67\x67\x53' * 100
        mock_response = MagicMock()
        mock_response.content = fake_ogg
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        backend = KokoroBackend()
        result = backend.generate_audio("Hello world", "af_heart")

        self.assertEqual(result, fake_ogg)
        mock_post.assert_called_once_with(
            f"{DEFAULT_API_URL}/v1/audio/speech",
            json={
                "model": "kokoro",
                "input": "Hello world",
                "voice": "af_heart",
                "response_format": "opus",
                "stream": False,
            },
            timeout=DEFAULT_TIMEOUT,
        )

    @patch('tts.backends.kokoro.requests.post')
    def test_generate_audio_api_error(self, mock_post):
        """API error raises TTSBackendError."""
        mock_post.side_effect = requests_lib.exceptions.ConnectionError("refused")

        backend = KokoroBackend()
        with self.assertRaises(TTSBackendError):
            backend.generate_audio("Hello", "af_heart")

    @patch('tts.backends.kokoro.requests.post')
    def test_generate_audio_timeout(self, mock_post):
        """Timeout raises TTSBackendError."""
        mock_post.side_effect = requests_lib.exceptions.Timeout("timed out")

        backend = KokoroBackend()
        with self.assertRaises(TTSBackendError):
            backend.generate_audio("Hello", "af_heart")

    @patch('tts.backends.kokoro.requests.get')
    def test_get_voices_success_string_list(self, mock_get):
        """Voices returned as string list are normalized."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"voices": ["af_heart", "af_bella", "am_adam"]}
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        backend = KokoroBackend()
        result = backend.get_voices()

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0], {"id": "af_heart", "name": "af_heart"})

    @patch('tts.backends.kokoro.requests.get')
    def test_get_voices_with_lang_filter(self, mock_get):
        """Voices are filtered by language prefix."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"voices": ["af_heart", "af_bella", "bm_george"]}
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        backend = KokoroBackend()
        result = backend.get_voices(lang="b")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "bm_george")

    @patch('tts.backends.kokoro.requests.get')
    def test_get_voices_api_error(self, mock_get):
        """API error raises TTSBackendError."""
        mock_get.side_effect = requests_lib.exceptions.ConnectionError("refused")

        backend = KokoroBackend()
        with self.assertRaises(TTSBackendError):
            backend.get_voices()

    def test_get_supported_languages(self):
        """Returns Kokoro's supported languages."""
        backend = KokoroBackend()
        langs = backend.get_supported_languages()
        self.assertIsInstance(langs, list)
        self.assertTrue(len(langs) > 0)
        self.assertIn("code", langs[0])
        self.assertIn("name", langs[0])

    def test_get_default_voice(self):
        """Returns af_heart as default."""
        backend = KokoroBackend()
        self.assertEqual(backend.get_default_voice(), "af_heart")
