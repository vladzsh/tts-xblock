"""Tests for TTSXBlock."""

import json
import base64
import unittest
from unittest.mock import patch, MagicMock
from xblock.fields import ScopeIds
from xblock.test.toy_runtime import ToyRuntime
from tts import TTSXBlock


class TTSXBlockTestMixin:
    """Shared test helpers."""

    def setUp(self):
        self.runtime = ToyRuntime()

    def _make_block(self):
        scope_ids = ScopeIds(
            user_id="test_user",
            block_type="tts",
            def_id="def_id",
            usage_id="usage_id",
        )
        return TTSXBlock(self.runtime, scope_ids=scope_ids)

    def _call_handler(self, block, handler_name, data=None):
        """Call a json_handler and return parsed response dict."""
        request = MagicMock()
        request.method = "POST"
        request.body = json.dumps(data or {}).encode('utf-8')
        response = getattr(block, handler_name)(request)
        return json.loads(response.body)


class TestTTSXBlockFields(TTSXBlockTestMixin, unittest.TestCase):
    """Test XBlock field definitions and defaults."""

    def test_default_display_name(self):
        block = self._make_block()
        self.assertEqual(block.display_name, "TTS Slide")

    def test_default_html_content(self):
        block = self._make_block()
        self.assertEqual(block.html_content, "")

    def test_default_tts_text(self):
        block = self._make_block()
        self.assertEqual(block.tts_text, "")

    def test_default_voice(self):
        block = self._make_block()
        self.assertEqual(block.voice, "af_heart")

    def test_default_audio_data(self):
        block = self._make_block()
        self.assertEqual(block.audio_data, "")


import requests as requests_lib


class TestGenerateAudioHandler(TTSXBlockTestMixin, unittest.TestCase):
    """Test the generate_audio handler."""

    @patch('tts.tts.requests.post')
    def test_generate_audio_success(self, mock_post):
        """Test successful audio generation."""
        fake_mp3 = b'\xff\xfb\x90\x00' * 100  # fake MP3 bytes
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = fake_mp3
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        block = self._make_block()
        result = self._call_handler(block, 'generate_audio', {'text': 'Hello world', 'voice': 'af_bella'})

        expected_b64 = base64.b64encode(fake_mp3).decode('utf-8')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['audio_data'], expected_b64)
        self.assertEqual(block.audio_data, expected_b64)
        self.assertEqual(block.tts_text, 'Hello world')
        self.assertEqual(block.voice, 'af_bella')

    @patch('tts.tts.requests.post')
    def test_generate_audio_api_error(self, mock_post):
        """Test handling of API errors."""
        mock_post.side_effect = requests_lib.exceptions.ConnectionError("Connection refused")

        block = self._make_block()
        result = self._call_handler(block, 'generate_audio', {'text': 'Hello world', 'voice': 'af_heart'})

        self.assertEqual(result['status'], 'error')
        self.assertIn('message', result)

    @patch('tts.tts.requests.post')
    def test_generate_audio_timeout(self, mock_post):
        """Test handling of request timeout."""
        mock_post.side_effect = requests_lib.exceptions.Timeout("Request timed out")

        block = self._make_block()
        result = self._call_handler(block, 'generate_audio', {'text': 'Hello world', 'voice': 'af_heart'})

        self.assertEqual(result['status'], 'error')
        self.assertIn('message', result)


class TestSaveSettingsHandler(TTSXBlockTestMixin, unittest.TestCase):
    """Test the save_settings handler."""

    def test_save_all_fields(self):
        """Test saving all Studio fields."""
        block = self._make_block()
        result = self._call_handler(block, 'save_settings', {
            'display_name': 'My TTS Slide',
            'html_content': '<h1>Hello</h1>',
            'tts_text': 'Hello world',
            'voice': 'af_bella',
        })

        self.assertEqual(result['status'], 'ok')
        self.assertEqual(block.display_name, 'My TTS Slide')
        self.assertEqual(block.html_content, '<h1>Hello</h1>')
        self.assertEqual(block.tts_text, 'Hello world')
        self.assertEqual(block.voice, 'af_bella')

    def test_save_partial_fields(self):
        """Test saving only some fields preserves defaults."""
        block = self._make_block()
        result = self._call_handler(block, 'save_settings', {
            'display_name': 'Updated Name',
        })

        self.assertEqual(result['status'], 'ok')
        self.assertEqual(block.display_name, 'Updated Name')
        self.assertEqual(block.html_content, '')
        self.assertEqual(block.voice, 'af_heart')


class TestGetVoicesHandler(TTSXBlockTestMixin, unittest.TestCase):
    """Test the get_voices handler."""

    @patch('tts.tts.requests.get')
    def test_get_voices_success(self, mock_get):
        """Test successful voice list retrieval."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"voices": ["af_heart", "af_bella", "am_adam"]}
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response

        block = self._make_block()
        result = self._call_handler(block, 'get_voices')

        self.assertIn('voices', result)
        self.assertEqual(len(result['voices']), 3)

    @patch('tts.tts.requests.get')
    def test_get_voices_api_error(self, mock_get):
        """Test handling of API errors when fetching voices."""
        mock_get.side_effect = requests_lib.exceptions.ConnectionError("Connection refused")

        block = self._make_block()
        result = self._call_handler(block, 'get_voices')

        self.assertEqual(result['status'], 'error')
