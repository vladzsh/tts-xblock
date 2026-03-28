"""Tests for TTSXBlock."""

import json
import base64
import unittest
from unittest.mock import patch, MagicMock

import requests as requests_lib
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


class TestTTSIntegration(TTSXBlockTestMixin, unittest.TestCase):
    """Integration test for full TTS workflow."""

    @patch('tts.tts.requests.post')
    def test_full_studio_workflow(self, mock_post):
        """Test: save settings, generate audio, verify student view data."""
        block = self._make_block()

        # Step 1: Save settings
        result = self._call_handler(block, 'save_settings', {
            'display_name': 'Lesson 1 Narration',
            'html_content': '<h1>Welcome</h1><p>This is lesson one.</p>',
            'tts_text': 'Welcome. This is lesson one.',
            'voice': 'af_bella',
        })
        self.assertEqual(result['status'], 'ok')

        # Step 2: Generate audio
        fake_mp3 = b'\xff\xfb\x90\x00' * 50
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.content = fake_mp3
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        result = self._call_handler(block, 'generate_audio', {
            'text': 'Welcome. This is lesson one.',
            'voice': 'af_bella',
        })
        self.assertEqual(result['status'], 'ok')

        # Step 3: Verify all fields are populated
        self.assertEqual(block.display_name, 'Lesson 1 Narration')
        self.assertEqual(block.html_content, '<h1>Welcome</h1><p>This is lesson one.</p>')
        self.assertEqual(block.tts_text, 'Welcome. This is lesson one.')
        self.assertEqual(block.voice, 'af_bella')
        self.assertTrue(len(block.audio_data) > 0)

        # Step 4: Verify kokoro API was called correctly
        mock_post.assert_called_once_with(
            'http://localhost:8880/v1/audio/speech',
            json={
                'model': 'kokoro',
                'input': 'Welcome. This is lesson one.',
                'voice': 'af_bella',
                'response_format': 'mp3',
                'stream': False,
            },
            timeout=30,
        )

    @patch('tts.tts.requests.post')
    def test_regenerate_overwrites_audio(self, mock_post):
        """Test that regenerating audio overwrites previous data."""
        block = self._make_block()

        # Generate first audio
        mock_response_1 = MagicMock()
        mock_response_1.status_code = 200
        mock_response_1.content = b'first_audio_data'
        mock_response_1.raise_for_status = MagicMock()
        mock_post.return_value = mock_response_1

        self._call_handler(block, 'generate_audio', {'text': 'First', 'voice': 'af_heart'})
        first_audio = block.audio_data

        # Generate second audio
        mock_response_2 = MagicMock()
        mock_response_2.status_code = 200
        mock_response_2.content = b'second_audio_data'
        mock_response_2.raise_for_status = MagicMock()
        mock_post.return_value = mock_response_2

        self._call_handler(block, 'generate_audio', {'text': 'Second', 'voice': 'af_bella'})
        second_audio = block.audio_data

        self.assertNotEqual(first_audio, second_audio)
        self.assertEqual(block.tts_text, 'Second')
        self.assertEqual(block.voice, 'af_bella')


class TestViewRendering(TTSXBlockTestMixin, unittest.TestCase):
    """Test that views render without errors."""

    def test_student_view_renders(self):
        block = self._make_block()
        frag = block.student_view()
        self.assertIn('tts_block', frag.content)

    def test_student_view_hides_audio_when_empty(self):
        block = self._make_block()
        frag = block.student_view()
        self.assertIn('display: none', frag.content)

    def test_studio_view_renders(self):
        block = self._make_block()
        frag = block.studio_view()
        self.assertIn('tts-studio-editor', frag.content)
