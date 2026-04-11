# TTS Backend Abstraction Layer — Design Spec

## Problem

The TTS XBlock is hardcoded to Kokoro-82M via kokoro-fastapi. The model name, API paths, response format, default voice, and HTTP calls are all baked into `tts.py`. Adding a different TTS provider requires modifying XBlock core code.

## Goal

Add an abstraction layer so any TTS provider can be used without changing the XBlock itself. The provider is configured per Open edX instance via Django settings.

## Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Abstraction pattern | ABC + `import_string` | Standard Django pattern (like `EMAIL_BACKEND`), runtime validation via `abstractmethod` |
| Configuration scope | Per-instance (Django settings) | Admin decides once; authors don't need to know about backends |
| Audio format | Always OGG (Opus) | Best size/quality ratio for speech; backend responsible for conversion |
| Default voice | Defined by backend (`get_default_voice()`) | Each provider has different voice IDs |
| New backend registration | Dotted path in `TTS_BACKEND` setting | No entry points or registry needed |

## Architecture

### File Structure

```
tts/
├── backends/
│   ├── __init__.py        — get_backend() function (import_string + cache)
│   ├── base.py            — TTSBackend ABC + TTSBackendError
│   └── kokoro.py          — KokoroBackend(TTSBackend)
├── __init__.py
├── tts.py                 — XBlock (calls get_backend(), no provider knowledge)
└── static/
    ├── css/tts.css
    ├── html/
    │   ├── tts.html               — audio/ogg MIME type
    │   └── tts_studio.html
    └── js/src/
        ├── tts.js
        └── tts_studio.js          — audio/ogg MIME type + language selector UI
```

### Django Settings

```python
# Dotted path to backend class (default: Kokoro for backward compat)
TTS_BACKEND = "tts.backends.kokoro.KokoroBackend"

# Backend-specific options passed to __init__(**options)
TTS_BACKEND_OPTIONS = {
    "api_url": "http://localhost:8880",
}
```

`KOKORO_API_URL` setting is removed — replaced by universal `TTS_BACKEND_OPTIONS`.

## Backend Contract

```python
from abc import ABC, abstractmethod


class TTSBackendError(Exception):
    """Raised by backends on failure."""


class TTSBackend(ABC):
    """Abstract base class for TTS backends."""

    def __init__(self, **options):
        self.options = options

    @abstractmethod
    def generate_audio(self, text: str, voice: str) -> bytes:
        """Generate audio from text. Returns OGG bytes.

        Backend is responsible for converting to OGG if the
        provider doesn't support it natively.

        Raises TTSBackendError on failure.
        """

    @abstractmethod
    def get_voices(self, lang: str | None = None) -> list[dict]:
        """Return available voices.

        Each element: {"id": "af_heart", "name": "Heart"}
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

## KokoroBackend Implementation

- All Kokoro-specific logic encapsulated: API URL, `/v1/audio/speech` path, `"model": "kokoro"`, voice prefix-based language filtering
- Hardcoded values extracted to constants: `DEFAULT_API_URL`, `DEFAULT_TIMEOUT`, `DEFAULT_VOICES_TIMEOUT`
- Requests `response_format: "opus"` from kokoro-fastapi (native OGG Opus support)
- Voice language filtering by ID prefix (`a` = American English, `b` = British English) — Kokoro-specific convention, handled inside `get_voices(lang)`
- `get_default_voice()` returns `"af_heart"`

## XBlock Changes

### Removed

- `get_kokoro_api_url()` function
- Direct `requests.post`/`requests.get` calls in handlers
- `import requests` from tts.py
- Hardcoded `"model": "kokoro"`, `/v1/audio/speech`, `/v1/audio/voices` paths

### Modified

- `voice` field default: `"af_heart"` → `""` (empty). Studio fetches `get_default_voice()` when empty.
- `generate_audio` handler: delegates to `get_backend().generate_audio(text, voice)`, catches `TTSBackendError`
- `get_voices` handler: delegates to `get_backend().get_voices(lang)`, accepts optional `lang` param
- `tts.html`: `data:audio/mpeg;base64,...` → `data:audio/ogg;base64,...`
- `tts_studio.js`: same MIME change + language selector UI that filters `get_voices(lang)`

### Added

- `get_languages` handler: delegates to `get_backend().get_supported_languages()`

## `get_backend()` Function

```python
_backend_instance = None

def get_backend():
    global _backend_instance
    if _backend_instance is None:
        from django.conf import settings
        from django.utils.module_loading import import_string

        backend_path = getattr(settings, 'TTS_BACKEND', 'tts.backends.kokoro.KokoroBackend')
        backend_options = getattr(settings, 'TTS_BACKEND_OPTIONS', {})
        backend_class = import_string(backend_path)

        if not issubclass(backend_class, TTSBackend):
            raise ImproperlyConfigured(
                f"TTS_BACKEND '{backend_path}' must be a subclass of TTSBackend"
            )

        _backend_instance = backend_class(**backend_options)
    return _backend_instance
```

Module-level singleton, lazy-initialized on first call. If `import_string` fails (invalid path), Django's `ImportError` propagates — no silent fallback.

## Tests

### Modified

- All existing XBlock handler tests mock `get_backend()` instead of `requests.post`/`requests.get`
- Integration test no longer asserts Kokoro-specific payload

### Added

- `TestTTSBackendBase` — ABC cannot be instantiated without implementing all methods
- `TestKokoroBackend` — unit tests with mocked `requests`:
  - `generate_audio`: success, API error, timeout
  - `get_voices`: success, with `lang` filter, API error
  - `get_supported_languages`: returns language list
  - `get_default_voice`: returns `"af_heart"`
  - Default constants used when options are empty
- `TestGetBackend` — `import_string` resolves correctly, caching works, invalid path raises clear error
- `TestGetLanguagesHandler` — new handler test

## How to Add a New Backend

1. Create a class that extends `TTSBackend`
2. Implement all 4 abstract methods
3. Set `TTS_BACKEND` in Django settings to the dotted path
4. Set `TTS_BACKEND_OPTIONS` with provider-specific config

Example:

```python
# mypackage/tts_backends/openai.py
from tts.backends.base import TTSBackend, TTSBackendError

class OpenAITTSBackend(TTSBackend):
    def __init__(self, **options):
        super().__init__(**options)
        self.api_key = self.options["api_key"]
        ...
```

```python
# Django settings
TTS_BACKEND = "mypackage.tts_backends.openai.OpenAITTSBackend"
TTS_BACKEND_OPTIONS = {"api_key": "sk-..."}
```
