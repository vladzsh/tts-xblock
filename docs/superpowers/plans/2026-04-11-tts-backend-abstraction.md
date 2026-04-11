# TTS Backend Abstraction Layer — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace hardcoded Kokoro-82M integration with an abstract TTSBackend layer configurable via Django settings.

**Architecture:** ABC-based backend pattern (like Django's `EMAIL_BACKEND`). XBlock calls `get_backend()` which resolves a dotted path from `TTS_BACKEND` setting via `import_string`. All Kokoro-specific logic moves to `KokoroBackend` class.

**Tech Stack:** Python, XBlock SDK, Django (`import_string`), `requests` (inside Kokoro backend only)

**Branch:** `feature/tts-backend-abstraction` (create from `main`)

---

## File Map

| Action | File | Responsibility |
|--------|------|----------------|
| Create | `tts/backends/__init__.py` | `get_backend()` — resolves, validates, caches backend instance |
| Create | `tts/backends/base.py` | `TTSBackend` ABC + `TTSBackendError` exception |
| Create | `tts/backends/kokoro.py` | `KokoroBackend(TTSBackend)` — all Kokoro-specific logic |
| Modify | `tts/tts.py` | Remove Kokoro coupling, delegate to `get_backend()` |
| Modify | `tts/__init__.py` | No change needed (re-exports TTSXBlock) |
| Modify | `tts/static/html/tts.html:3` | `audio/mpeg` → `audio/ogg` |
| Modify | `tts/static/html/tts_studio.html:24-29` | Add language `<select>` before voice |
| Modify | `tts/static/js/src/tts_studio.js:6,122-141,167` | Add language handler URL, language selector logic, `audio/ogg` MIME |
| Modify | `tts/tts.py:140` | `audio/mpeg` → `audio/ogg` in `studio_view` |
| Modify | `setup.py:28-30` | Update description, add `tts.backends` to packages |
| Rewrite | `tests/test_tts.py` | Mock `get_backend()` instead of `requests`, add backend tests |

---

### Task 1: Create TTSBackend ABC and TTSBackendError

**Files:**
- Create: `tts/backends/base.py`
- Create: `tests/test_backends.py`

- [ ] **Step 1: Write failing tests for ABC contract**

Create `tests/test_backends.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_backends.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'tts.backends'`

- [ ] **Step 3: Implement TTSBackend and TTSBackendError**

Create `tts/backends/__init__.py` (empty for now):

```python
```

Create `tts/backends/base.py`:

```python
"""Abstract base class for TTS backends."""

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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_backends.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
cd /Users/maclad/projects/tts-xblock
git add tts/backends/__init__.py tts/backends/base.py tests/test_backends.py
git commit -m "feat: add TTSBackend ABC and TTSBackendError"
```

---

### Task 2: Implement KokoroBackend

**Files:**
- Create: `tts/backends/kokoro.py`
- Modify: `tests/test_backends.py`

- [ ] **Step 1: Write failing tests for KokoroBackend**

Append to `tests/test_backends.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_backends.py::TestKokoroBackend -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'tts.backends.kokoro'`

- [ ] **Step 3: Implement KokoroBackend**

Create `tts/backends/kokoro.py`:

```python
"""Kokoro-82M TTS backend via kokoro-fastapi."""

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

    def generate_audio(self, text, voice):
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

    def get_voices(self, lang=None):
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
                result.append(v)

        if lang:
            result = [v for v in result if v["id"].startswith(lang)]

        return result

    def get_supported_languages(self):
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

    def get_default_voice(self):
        return "af_heart"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_backends.py -v`
Expected: All passed (TestTTSBackendBase + TestKokoroBackend)

- [ ] **Step 5: Commit**

```bash
cd /Users/maclad/projects/tts-xblock
git add tts/backends/kokoro.py tests/test_backends.py
git commit -m "feat: implement KokoroBackend with Kokoro-82M via kokoro-fastapi"
```

---

### Task 3: Implement get_backend()

**Files:**
- Modify: `tts/backends/__init__.py`
- Modify: `tests/test_backends.py`

- [ ] **Step 1: Write failing tests for get_backend()**

Append to `tests/test_backends.py`:

```python
from tts.backends import get_backend, _reset_backend


class TestGetBackend(unittest.TestCase):
    """Test backend resolution and caching."""

    def tearDown(self):
        _reset_backend()

    @patch('tts.backends.settings', create=True)
    def test_resolves_default_backend(self, mock_settings):
        """Default TTS_BACKEND resolves to KokoroBackend."""
        mock_settings.TTS_BACKEND = "tts.backends.kokoro.KokoroBackend"
        mock_settings.TTS_BACKEND_OPTIONS = {}

        backend = get_backend()

        self.assertIsInstance(backend, KokoroBackend)

    @patch('tts.backends.settings', create=True)
    def test_passes_options_to_backend(self, mock_settings):
        """TTS_BACKEND_OPTIONS are passed to backend __init__."""
        mock_settings.TTS_BACKEND = "tts.backends.kokoro.KokoroBackend"
        mock_settings.TTS_BACKEND_OPTIONS = {"api_url": "http://custom:9999"}

        backend = get_backend()

        self.assertEqual(backend.api_url, "http://custom:9999")

    @patch('tts.backends.settings', create=True)
    def test_caches_backend_instance(self, mock_settings):
        """get_backend() returns the same instance on repeated calls."""
        mock_settings.TTS_BACKEND = "tts.backends.kokoro.KokoroBackend"
        mock_settings.TTS_BACKEND_OPTIONS = {}

        backend1 = get_backend()
        backend2 = get_backend()

        self.assertIs(backend1, backend2)

    @patch('tts.backends.settings', create=True)
    def test_invalid_path_raises_import_error(self, mock_settings):
        """Invalid dotted path raises ImportError."""
        mock_settings.TTS_BACKEND = "nonexistent.module.Backend"
        mock_settings.TTS_BACKEND_OPTIONS = {}

        with self.assertRaises(ImportError):
            get_backend()

    @patch('tts.backends.settings', create=True)
    def test_non_subclass_raises_error(self, mock_settings):
        """Class that doesn't extend TTSBackend raises ImproperlyConfigured."""
        mock_settings.TTS_BACKEND = "tts.tts.TTSXBlock"
        mock_settings.TTS_BACKEND_OPTIONS = {}

        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            get_backend()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_backends.py::TestGetBackend -v`
Expected: FAIL — `ImportError: cannot import name 'get_backend'`

- [ ] **Step 3: Implement get_backend()**

Replace `tts/backends/__init__.py` with:

```python
"""TTS backend resolution."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from tts.backends.base import TTSBackend

_backend_instance = None


def get_backend():
    """Resolve, validate, and return the configured TTS backend.

    Uses TTS_BACKEND setting (dotted path) and TTS_BACKEND_OPTIONS (kwargs).
    Caches the instance as a module-level singleton.
    """
    global _backend_instance
    if _backend_instance is None:
        backend_path = getattr(
            settings, 'TTS_BACKEND', 'tts.backends.kokoro.KokoroBackend'
        )
        backend_options = getattr(settings, 'TTS_BACKEND_OPTIONS', {})
        backend_class = import_string(backend_path)

        if not issubclass(backend_class, TTSBackend):
            raise ImproperlyConfigured(
                f"TTS_BACKEND '{backend_path}' must be a subclass of "
                f"tts.backends.base.TTSBackend"
            )

        _backend_instance = backend_class(**backend_options)
    return _backend_instance


def _reset_backend():
    """Reset cached backend. For testing only."""
    global _backend_instance
    _backend_instance = None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_backends.py -v`
Expected: All passed

- [ ] **Step 5: Commit**

```bash
cd /Users/maclad/projects/tts-xblock
git add tts/backends/__init__.py tests/test_backends.py
git commit -m "feat: implement get_backend() with import_string resolution and caching"
```

---

### Task 4: Refactor XBlock to use backend abstraction

**Files:**
- Modify: `tts/tts.py`
- Modify: `tests/test_tts.py`

- [ ] **Step 1: Write updated XBlock handler tests**

Rewrite `tests/test_tts.py` — all handler tests now mock `get_backend()` instead of `requests`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_tts.py -v`
Expected: FAIL — `ImportError: cannot import name 'get_backend'` from `tts.tts`, field defaults changed, missing `get_languages` handler

- [ ] **Step 3: Refactor tts.py**

Replace `tts/tts.py` with:

```python
"""Text-to-Speech XBlock with pluggable TTS backend."""

import base64
import logging

from importlib.resources import files

from web_fragments.fragment import Fragment
from xblock.core import XBlock
from xblock.fields import String, Scope

from tts.backends import get_backend
from tts.backends.base import TTSBackendError

log = logging.getLogger(__name__)


class TTSXBlock(XBlock):
    """XBlock that displays HTML content with text-to-speech audio narration."""

    display_name = String(
        default="TTS Slide",
        scope=Scope.settings,
        help="Display name for this component",
    )
    html_content = String(
        default="",
        scope=Scope.content,
        help="HTML content to display to students",
    )
    tts_text = String(
        default="",
        scope=Scope.content,
        help="Text to convert to speech",
    )
    voice = String(
        default="",
        scope=Scope.content,
        help="Voice ID for TTS generation",
    )
    audio_data = String(
        default="",
        scope=Scope.content,
        help="Base64-encoded audio data",
    )

    def resource_string(self, path):
        """Handy helper for getting resources from our kit."""
        return files(__package__).joinpath(path).read_text(encoding="utf-8")

    @XBlock.json_handler
    def generate_audio(self, data, suffix=''):
        """Generate audio via configured TTS backend and store as base64."""
        text = data.get('text', '')
        backend = get_backend()
        voice = data.get('voice') or backend.get_default_voice()

        try:
            audio_bytes = backend.generate_audio(text, voice)
        except TTSBackendError as exc:
            log.error("TTS backend error: %s", exc)
            return {"status": "error", "message": str(exc)}

        self.audio_data = base64.b64encode(audio_bytes).decode('utf-8')
        self.tts_text = text
        self.voice = voice
        return {"status": "ok", "audio_data": self.audio_data}

    @XBlock.json_handler
    def save_settings(self, data, suffix=''):
        """Save Studio settings."""
        self.display_name = data.get('display_name', self.display_name)
        self.html_content = data.get('html_content', self.html_content)
        self.tts_text = data.get('tts_text', self.tts_text)
        self.voice = data.get('voice', self.voice)
        return {"status": "ok"}

    @XBlock.json_handler
    def get_voices(self, data, suffix=''):
        """Fetch available voices from configured TTS backend."""
        lang = data.get('lang')
        try:
            backend = get_backend()
            voices = backend.get_voices(lang)
            return {"voices": voices}
        except TTSBackendError as exc:
            log.error("TTS backend error fetching voices: %s", exc)
            return {"status": "error", "message": str(exc)}

    @XBlock.json_handler
    def get_languages(self, data, suffix=''):
        """Fetch supported languages from configured TTS backend."""
        try:
            backend = get_backend()
            languages = backend.get_supported_languages()
            return {"languages": languages}
        except TTSBackendError as exc:
            log.error("TTS backend error fetching languages: %s", exc)
            return {"status": "error", "message": str(exc)}

    def student_view(self, context=None):
        """The primary view of the TTSXBlock, shown to students."""
        html = self.resource_string("static/html/tts.html")
        audio_display = "block" if self.audio_data else "none"
        frag = Fragment(html.format(self=self, audio_display=audio_display))
        frag.add_css(self.resource_string("static/css/tts.css"))
        frag.add_javascript(self.resource_string("static/js/src/tts.js"))
        frag.initialize_js('TTSXBlock')
        return frag

    def _get_base_asset_url(self):
        """Get the base URL for course assets."""
        try:
            from xmodule.contentstore.content import StaticContent
            return StaticContent.get_base_url_path_for_course_assets(
                self.scope_ids.usage_id.context_key
            )
        except Exception:
            return ""

    def _get_course_key_string(self):
        """Get the course key as string."""
        try:
            return str(self.scope_ids.usage_id.context_key)
        except Exception:
            return ""

    def studio_view(self, context=None):
        """The Studio editing view."""
        html = self.resource_string("static/html/tts_studio.html")
        audio_display = "block" if self.audio_data else "none"
        audio_src = "data:audio/ogg;base64," + self.audio_data if self.audio_data else ""
        base_asset_url = self._get_base_asset_url()
        course_key = self._get_course_key_string()
        frag = Fragment(html.format(
            self=self,
            audio_display=audio_display,
            audio_src=audio_src,
            base_asset_url=base_asset_url,
            course_key=course_key,
        ))
        frag.add_css(self.resource_string("static/css/tts.css"))
        frag.add_javascript(self.resource_string("static/js/src/tts_studio.js"))
        frag.initialize_js('TTSStudio')
        return frag

    @staticmethod
    def workbench_scenarios():
        """Canned scenarios for display in the workbench."""
        return [
            ("TTSXBlock",
             """<tts/>
             """),
            ("Multiple TTS slides",
             """<vertical_demo>
                <tts/>
                <tts/>
                </vertical_demo>
             """),
        ]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/test_tts.py -v`
Expected: All passed

- [ ] **Step 5: Commit**

```bash
cd /Users/maclad/projects/tts-xblock
git add tts/tts.py tests/test_tts.py
git commit -m "refactor: decouple XBlock from Kokoro, delegate to TTSBackend"
```

---

### Task 5: Update templates and JS for OGG + language selector

**Files:**
- Modify: `tts/static/html/tts.html:3`
- Modify: `tts/static/html/tts_studio.html:24-29`
- Modify: `tts/static/js/src/tts_studio.js`

- [ ] **Step 1: Update tts.html MIME type**

In `tts/static/html/tts.html` line 3, change:

```html
        <audio class="tts-audio-el" src="data:audio/mpeg;base64,{self.audio_data}" preload="metadata"></audio>
```

to:

```html
        <audio class="tts-audio-el" src="data:audio/ogg;base64,{self.audio_data}" preload="metadata"></audio>
```

- [ ] **Step 2: Add language selector to tts_studio.html**

In `tts/static/html/tts_studio.html`, replace the voice field block (lines 24-29):

```html
                <div class="tts-studio-field">
                    <label for="tts-voice">Voice</label>
                    <select id="tts-voice">
                        <option value="{self.voice}" selected>{self.voice}</option>
                    </select>
                </div>
```

with:

```html
                <div class="tts-studio-field">
                    <label for="tts-language">Language</label>
                    <select id="tts-language">
                        <option value="">All languages</option>
                    </select>
                </div>

                <div class="tts-studio-field">
                    <label for="tts-voice">Voice</label>
                    <select id="tts-voice">
                        <option value="{self.voice}" selected>{self.voice}</option>
                    </select>
                </div>
```

- [ ] **Step 3: Update tts_studio.js**

Replace entire `tts/static/js/src/tts_studio.js` with:

```javascript
/* Javascript for TTSXBlock Studio view. */
function TTSStudio(runtime, element) {

    var generateUrl = runtime.handlerUrl(element, 'generate_audio');
    var saveUrl = runtime.handlerUrl(element, 'save_settings');
    var voicesUrl = runtime.handlerUrl(element, 'get_voices');
    var languagesUrl = runtime.handlerUrl(element, 'get_languages');

    var $generateBtn = $('.tts-generate-btn', element);
    var $errorMsg = $('.tts-studio-error', element);
    var $preview = $('.tts-studio-preview', element);
    var $audioPlayer = $('.tts-audio-preview', element);
    var $voiceSelect = $('#tts-voice', element);
    var $langSelect = $('#tts-language', element);
    var tinyMceEditor = null;

    var $htmlTextarea = $('#tts-html-content', element);
    var $editor = $(element).closest('.tts-studio-editor');
    var baseAssetUrl = $editor.data('base-asset-url') || '';
    var courseKey = $editor.data('course-key') || '';

    // Upload image to Studio's content store, return asset URL
    function uploadImageToStudio(file, callback) {
        var formData = new FormData();
        formData.append('file', file);

        $.ajax({
            type: 'POST',
            url: '/assets/' + courseKey + '/',
            data: formData,
            processData: false,
            contentType: false,
            headers: {
                'X-CSRFToken': $.cookie('csrftoken')
            },
            success: function(response) {
                var assetUrl = response.asset && response.asset.url;
                if (!assetUrl && response.url) {
                    assetUrl = response.url;
                }
                if (assetUrl) {
                    callback(assetUrl);
                }
            },
            error: function() {
                alert('Image upload failed. Please try again.');
            }
        });
    }

    // TinyMCE file picker: opens native file dialog, uploads to Studio
    function filePicker(callback, value, meta) {
        if (meta.filetype !== 'image') return;

        var input = document.createElement('input');
        input.type = 'file';
        input.accept = 'image/*';

        input.addEventListener('change', function() {
            var file = input.files[0];
            if (!file) return;

            if (courseKey) {
                uploadImageToStudio(file, function(url) {
                    callback(url, { alt: file.name });
                });
            } else {
                var reader = new FileReader();
                reader.onload = function() {
                    callback(reader.result, { alt: file.name });
                };
                reader.readAsDataURL(file);
            }
        });

        input.click();
    }

    // Initialize TinyMCE
    function initTinyMCE(tinymce) {
        tinymce.init({
            target: $htmlTextarea[0],
            theme: "silver",
            skin: "studio-tmce5",
            schema: "html5",
            entity_encoding: "raw",
            convert_urls: false,
            valid_children: "+body[style]",
            valid_elements: "*[*]",
            extended_valid_elements: "*[*]",
            invalid_elements: "",
            plugins: "lists link image code",
            toolbar: "formatselect | bold italic underline | " +
                "alignleft aligncenter alignright | " +
                "bullist numlist outdent indent | link unlink image | code",
            block_formats: "Paragraph=p;Preformatted=pre;Heading 2=h2;Heading 3=h3;Heading 4=h4",
            width: '100%',
            height: '100%',
            menubar: false,
            statusbar: false,
            branding: false,
            browser_spellcheck: true,
            image_advtab: true,
            file_picker_types: 'image',
            file_picker_callback: filePicker,
            init_instance_callback: function(editor) {
                tinyMceEditor = editor;
            }
        });
    }

    // Load TinyMCE via require.js (same as edx-platform does)
    if (typeof require !== 'undefined') {
        require(['tinymce'], function(tinymce) {
            initTinyMCE(tinymce);
        });
    } else if (typeof tinyMCE !== 'undefined') {
        initTinyMCE(tinyMCE);
    }

    // Load voices, optionally filtered by language
    function loadVoices(lang) {
        var currentVoice = $voiceSelect.val();
        var data = {};
        if (lang) {
            data.lang = lang;
        }
        $.ajax({
            type: "POST",
            url: voicesUrl,
            data: JSON.stringify(data),
            success: function(response) {
                if (response.voices) {
                    $voiceSelect.empty();
                    response.voices.forEach(function(voice) {
                        var id = voice.id || voice;
                        var name = voice.name || voice;
                        var $option = $('<option>').val(id).text(name);
                        if (id === currentVoice) {
                            $option.prop('selected', true);
                        }
                        $voiceSelect.append($option);
                    });
                }
            },
            error: function() {}
        });
    }

    // Load languages on init
    $.ajax({
        type: "POST",
        url: languagesUrl,
        data: JSON.stringify({}),
        success: function(response) {
            if (response.languages) {
                response.languages.forEach(function(lang) {
                    var $option = $('<option>').val(lang.code).text(lang.name);
                    $langSelect.append($option);
                });
            }
        },
        error: function() {}
    });

    // Filter voices when language changes
    $langSelect.on('change', function() {
        var lang = $(this).val();
        loadVoices(lang || null);
    });

    // Load all voices on init
    loadVoices(null);

    // Generate Audio button
    $generateBtn.on('click', function() {
        var text = $('#tts-text', element).val().trim();
        if (!text) {
            $errorMsg.text('Please enter text for speech generation.').show();
            return;
        }

        $errorMsg.hide();
        $generateBtn.prop('disabled', true);
        $generateBtn.html('Generating... <span class="spinner"></span>');

        $.ajax({
            type: "POST",
            url: generateUrl,
            data: JSON.stringify({
                text: text,
                voice: $voiceSelect.val()
            }),
            success: function(response) {
                $generateBtn.prop('disabled', false);
                $generateBtn.text('Generate Audio');

                if (response.status === 'ok') {
                    $audioPlayer.attr('src', 'data:audio/ogg;base64,' + response.audio_data);
                    $preview.show();
                    $audioPlayer[0].load();
                } else {
                    $errorMsg.text(response.message || 'Audio generation failed.').show();
                }
            },
            error: function() {
                $generateBtn.prop('disabled', false);
                $generateBtn.text('Generate Audio');
                $errorMsg.text('Request failed. Check TTS service availability.').show();
            }
        });
    });

    // Helper: get HTML content from TinyMCE or fallback to textarea
    function getHtmlContent() {
        if (tinyMceEditor) {
            return tinyMceEditor.getContent();
        }
        return $htmlTextarea.val();
    }

    // Save button
    $('.tts-studio-save', element).on('click', function() {
        runtime.notify('save', {state: 'start'});

        var data = {
            display_name: $('#tts-display-name', element).val(),
            html_content: getHtmlContent(),
            tts_text: $('#tts-text', element).val(),
            voice: $voiceSelect.val()
        };

        $.ajax({
            type: "POST",
            url: saveUrl,
            data: JSON.stringify(data),
            success: function(response) {
                if (response.status === 'ok') {
                    runtime.notify('save', {state: 'end'});
                }
            },
            error: function() {
                runtime.notify('error', {msg: 'Error saving settings.'});
            }
        });
    });

    // Cancel button
    $('.tts-studio-cancel', element).on('click', function() {
        if (tinyMceEditor) {
            tinyMceEditor.remove();
        }
        runtime.notify('cancel', {});
    });
}
```

- [ ] **Step 4: Run all tests**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/ -v`
Expected: All passed

- [ ] **Step 5: Commit**

```bash
cd /Users/maclad/projects/tts-xblock
git add tts/static/html/tts.html tts/static/html/tts_studio.html tts/static/js/src/tts_studio.js
git commit -m "feat: update templates to OGG format, add language selector in Studio"
```

---

### Task 6: Update setup.py

**Files:**
- Modify: `setup.py`

- [ ] **Step 1: Update setup.py**

In `setup.py`, apply these changes:

Change description (line 28):
```python
    description='Text-to-Speech XBlock with Kokoro-82M narration',
```
to:
```python
    description='Text-to-Speech XBlock with pluggable TTS backend',
```

Change packages (line 30):
```python
    packages=['tts'],
```
to:
```python
    packages=['tts', 'tts.backends'],
```

- [ ] **Step 2: Verify package installs**

Run: `cd /Users/maclad/projects/tts-xblock && pip install -e . 2>&1 | tail -3`
Expected: `Successfully installed tts-xblock`

- [ ] **Step 3: Run all tests one final time**

Run: `cd /Users/maclad/projects/tts-xblock && python -m pytest tests/ -v`
Expected: All passed

- [ ] **Step 4: Commit**

```bash
cd /Users/maclad/projects/tts-xblock
git add setup.py
git commit -m "chore: update setup.py for pluggable TTS backend"
```
