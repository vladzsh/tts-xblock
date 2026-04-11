"""Tests for TTSXBlock."""

import json
import base64
import unittest
from unittest.mock import patch, MagicMock

from xblock.fields import ScopeIds
from xblock.test.toy_runtime import ToyRuntime
from tts import TTSXBlock
from tts.backends.base import TTSBackendError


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

    def _make_mock_backend(self):
        """Create a mock backend with default return values."""
        backend = MagicMock()
        backend.get_default_voice.return_value = "af_heart"
        backend.get_voices.return_value = [
            {"id": "af_heart", "name": "af_heart"},
            {"id": "af_bella", "name": "af_bella"},
        ]
        backend.get_supported_languages.return_value = [
            {"code": "a", "name": "American English"},
            {"code": "b", "name": "British English"},
        ]
        backend.generate_audio.return_value = b'\x4f\x67\x67\x53' * 100
        return backend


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
        self.assertEqual(block.voice, "")

    def test_default_audio_data(self):
        block = self._make_block()
        self.assertEqual(block.audio_data, "")


class TestGenerateAudioHandler(TTSXBlockTestMixin, unittest.TestCase):
    """Test the generate_audio handler."""

    @patch('tts.tts.get_backend')
    def test_generate_audio_success(self, mock_get_backend):
        """Test successful audio generation."""
        fake_ogg = b'\x4f\x67\x67\x53' * 100
        mock_backend = self._make_mock_backend()
        mock_backend.generate_audio.return_value = fake_ogg
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'generate_audio', {
            'text': 'Hello world',
            'voice': 'af_bella',
        })

        expected_b64 = base64.b64encode(fake_ogg).decode('utf-8')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['audio_data'], expected_b64)
        self.assertEqual(block.audio_data, expected_b64)
        self.assertEqual(block.tts_text, 'Hello world')
        self.assertEqual(block.voice, 'af_bella')
        mock_backend.generate_audio.assert_called_once_with('Hello world', 'af_bella')

    @patch('tts.tts.get_backend')
    def test_generate_audio_backend_error(self, mock_get_backend):
        """Test handling of backend errors."""
        mock_backend = self._make_mock_backend()
        mock_backend.generate_audio.side_effect = TTSBackendError("Connection refused")
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'generate_audio', {
            'text': 'Hello world',
            'voice': 'af_heart',
        })

        self.assertEqual(result['status'], 'error')
        self.assertIn('Connection refused', result['message'])

    @patch('tts.tts.get_backend')
    def test_generate_audio_uses_default_voice(self, mock_get_backend):
        """When no voice provided, uses backend default."""
        mock_backend = self._make_mock_backend()
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'generate_audio', {
            'text': 'Hello world',
        })

        self.assertEqual(result['status'], 'ok')
        mock_backend.generate_audio.assert_called_once_with('Hello world', 'af_heart')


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
        self.assertEqual(block.voice, '')


class TestGetVoicesHandler(TTSXBlockTestMixin, unittest.TestCase):
    """Test the get_voices handler."""

    @patch('tts.tts.get_backend')
    def test_get_voices_success(self, mock_get_backend):
        """Test successful voice list retrieval."""
        mock_backend = self._make_mock_backend()
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'get_voices')

        self.assertIn('voices', result)
        self.assertEqual(len(result['voices']), 2)

    @patch('tts.tts.get_backend')
    def test_get_voices_with_lang(self, mock_get_backend):
        """Test voice list filtered by language."""
        mock_backend = self._make_mock_backend()
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'get_voices', {'lang': 'a'})

        mock_backend.get_voices.assert_called_once_with('a')

    @patch('tts.tts.get_backend')
    def test_get_voices_backend_error(self, mock_get_backend):
        """Test handling of backend errors when fetching voices."""
        mock_backend = self._make_mock_backend()
        mock_backend.get_voices.side_effect = TTSBackendError("Connection refused")
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'get_voices')

        self.assertEqual(result['status'], 'error')


class TestGetLanguagesHandler(TTSXBlockTestMixin, unittest.TestCase):
    """Test the get_languages handler."""

    @patch('tts.tts.get_backend')
    def test_get_languages_success(self, mock_get_backend):
        """Test successful language list retrieval."""
        mock_backend = self._make_mock_backend()
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'get_languages')

        self.assertIn('languages', result)
        self.assertEqual(len(result['languages']), 2)

    @patch('tts.tts.get_backend')
    def test_get_languages_backend_error(self, mock_get_backend):
        """Test handling of backend errors when fetching languages."""
        mock_backend = self._make_mock_backend()
        mock_backend.get_supported_languages.side_effect = TTSBackendError("fail")
        mock_get_backend.return_value = mock_backend

        block = self._make_block()
        result = self._call_handler(block, 'get_languages')

        self.assertEqual(result['status'], 'error')


class TestTTSIntegration(TTSXBlockTestMixin, unittest.TestCase):
    """Integration test for full TTS workflow."""

    @patch('tts.tts.get_backend')
    def test_full_studio_workflow(self, mock_get_backend):
        """Test: save settings, generate audio, verify fields."""
        mock_backend = self._make_mock_backend()
        fake_ogg = b'\x4f\x67\x67\x53' * 50
        mock_backend.generate_audio.return_value = fake_ogg
        mock_get_backend.return_value = mock_backend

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

        # Step 4: Verify backend was called correctly
        mock_backend.generate_audio.assert_called_once_with(
            'Welcome. This is lesson one.',
            'af_bella',
        )

    @patch('tts.tts.get_backend')
    def test_regenerate_overwrites_audio(self, mock_get_backend):
        """Test that regenerating audio overwrites previous data."""
        mock_backend = self._make_mock_backend()
        mock_get_backend.return_value = mock_backend

        block = self._make_block()

        # Generate first audio
        mock_backend.generate_audio.return_value = b'first_audio_data'
        self._call_handler(block, 'generate_audio', {'text': 'First', 'voice': 'af_heart'})
        first_audio = block.audio_data

        # Generate second audio
        mock_backend.generate_audio.return_value = b'second_audio_data'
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

    def test_student_view_uses_ogg_mime(self):
        block = self._make_block()
        block.audio_data = "dGVzdA=="
        frag = block.student_view()
        self.assertIn('audio/ogg', frag.content)
        self.assertNotIn('audio/mpeg', frag.content)
