# TTS XBlock

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg?style=flat-square)](https://www.gnu.org/licenses/agpl-3.0)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg?style=flat-square)](https://www.python.org/)
[![Open edX](https://img.shields.io/badge/Open%20edX-Sumac+-orange.svg?style=flat-square)](https://openedx.org/)
[![Tests](https://img.shields.io/badge/tests-41%20passed-brightgreen.svg?style=flat-square)](#development)

**TTS XBlock** is a Text-to-Speech component for
[Open edX](https://openedx.org/) that provides narrated slides — instructors create
rich HTML content and generate audio narration using a pluggable TTS backend.

Ships with [Kokoro-82M](https://github.com/hexgrad/kokoro) support via
[kokoro-fastapi](https://github.com/remsky/kokoro-fastapi), but any TTS provider
can be used by implementing a custom backend.

## Features

**Studio (Instructor view):**
- Two-column editor: WYSIWYG HTML editor (TinyMCE) on the left, TTS controls on the right
- Image upload via Studio's content store
- Language filter and voice selection
- One-click audio generation with preview
- Audio stored as base64 OGG (Opus) within the XBlock (travels with course export/import)

**LMS (Student view):**
- Formatted HTML content
- Custom frosted-glass audio player with autoplay
- Play/pause, progress seek, mute controls

## Architecture

```
┌───────────────┐         ┌─────────────────────┐
│   Open edX    │         │    TTS Backend      │
│   LMS / CMS   │         │   (configurable)    │
│               │         │                     │
│   TTS XBlock  │────────▶│  e.g. Kokoro-82M    │
│               │   OGG   │ via kokoro-fastapi  │
└───────────────┘         └─────────────────────┘
        │
   get_backend()
```

- XBlock delegates to a pluggable `TTSBackend` resolved via Django settings
- Audio stored as base64 OGG in `Scope.content` field
- No ML dependencies in the XBlock itself — backends handle provider-specific logic

## Requirements

- Open edX (Sumac or later)
- A TTS backend (default: [kokoro-fastapi](https://github.com/remsky/kokoro-fastapi))

## Installation

```bash
pip install -e /path/to/tts-xblock
```

Or in Tutor:

```bash
tutor config save --set 'OPENEDX_EXTRA_PIP_REQUIREMENTS=["git+https://your-repo/tts-xblock.git"]'
tutor images build openedx
```

## Configuration

Configure the TTS backend in Django settings:

```python
# Dotted path to backend class (default: Kokoro)
TTS_BACKEND = "tts.backends.kokoro.KokoroBackend"

# Backend-specific options passed to __init__(**options)
TTS_BACKEND_OPTIONS = {
    "api_url": "http://kokoro:8880",
}
```

Default backend is `KokoroBackend` with `api_url` defaulting to `http://localhost:8880`.

### Running kokoro-fastapi

CPU:
```bash
docker run -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:v0.3.0
```

GPU:
```bash
docker run --gpus all -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-gpu:v0.3.0
```

### Custom Backends

Create a class extending `TTSBackend` and implement 4 methods:

```python
from tts.backends.base import TTSBackend, TTSBackendError

class MyTTSBackend(TTSBackend):
    def generate_audio(self, text: str, voice: str) -> bytes:
        """Return OGG audio bytes."""
        ...

    def get_voices(self, lang: str | None = None) -> list[dict]:
        """Return [{"id": "...", "name": "..."}]."""
        ...

    def get_supported_languages(self) -> list[dict]:
        """Return [{"code": "en", "name": "English"}]."""
        ...

    def get_default_voice(self) -> str:
        """Return default voice ID."""
        ...
```

Then set `TTS_BACKEND = "mypackage.MyTTSBackend"` in Django settings.

## Development

### Setup

```bash
cd tts-xblock
source /path/to/xblock-sdk/venv/bin/activate
pip install -e .
```

### Run tests

```bash
python -m pytest tests/ -v
```

### Workbench

```bash
workbench-make-scenarios
django-admin runserver 0.0.0.0:8881 --settings=workbench.settings
```

Open http://localhost:8881 to see demo scenarios.

## Project Structure

```
tts-xblock/
├── setup.py                         # Package config
├── conftest.py                      # Django test configuration
├── tts/
│   ├── __init__.py
│   ├── tts.py                       # TTSXBlock class
│   ├── backends/
│   │   ├── __init__.py              # get_backend() resolution + caching
│   │   ├── base.py                  # TTSBackend ABC + TTSBackendError
│   │   └── kokoro.py                # KokoroBackend (Kokoro-82M)
│   └── static/
│       ├── html/
│       │   ├── tts.html             # Student view (content + player)
│       │   └── tts_studio.html      # Studio view (two-column editor)
│       ├── js/src/
│       │   ├── tts.js               # Custom audio player JS
│       │   └── tts_studio.js        # TinyMCE, language/voice loading, save/generate
│       └── css/
│           └── tts.css              # Player + Studio styles
├── tests/
│   ├── test_tts.py                  # 21 XBlock tests
│   └── test_backends.py             # 20 backend tests
└── samples/                         # Example HTML slides
```

## Supported Voices (Kokoro)

Voices are fetched dynamically from the backend. Kokoro naming convention: `{lang}{gender}_{name}`

| Code | Language | Examples |
|------|----------|----------|
| `a` | American English | af_heart, af_bella, am_adam |
| `b` | British English | bf_emma, bm_george |
| `e` | Spanish | ef_dora, em_alex |
| `f` | French | ff_siwis |
| `h` | Hindi | hf_alpha |
| `i` | Italian | if_sara |
| `j` | Japanese | jf_alpha |
| `p` | Brazilian Portuguese | pf_dora |
| `z` | Mandarin Chinese | zf_xiaobei |

## License

AGPL v3
