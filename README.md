# TTS XBlock

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg?style=flat-square)](https://www.gnu.org/licenses/agpl-3.0)
[![Python](https://img.shields.io/badge/python-3.11+-blue.svg?style=flat-square)](https://www.python.org/)
[![Open edX](https://img.shields.io/badge/Open%20edX-Sumac+-orange.svg?style=flat-square)](https://openedx.org/)
[![Kokoro-82M](https://img.shields.io/badge/TTS-Kokoro--82M-green.svg?style=flat-square)](https://github.com/hexgrad/kokoro)
[![Tests](https://img.shields.io/badge/tests-17%20passed-brightgreen.svg?style=flat-square)](#development)

**TTS XBlock** is a Text-to-Speech component for
[Open edX](https://openedx.org/) that provides narrated slides — instructors create
rich HTML content and generate audio narration using the
[Kokoro-82M](https://github.com/hexgrad/kokoro) model via
[kokoro-fastapi](https://github.com/remsky/kokoro-fastapi) microservice.

Turn your course content into engaging audio-visual experiences!

## Features

**Studio (Instructor view):**
- Two-column editor: WYSIWYG HTML editor (TinyMCE) on the left, TTS controls on the right
- Image upload via Studio's content store
- Voice selection from kokoro-fastapi API
- One-click audio generation with preview
- Audio stored as base64 MP3 within the XBlock (travels with course export/import)

**LMS (Student view):**
- Formatted HTML content
- Custom frosted-glass audio player with autoplay
- Play/pause, progress seek, mute controls

## Architecture

```
┌─────────────┐       ┌────────────────────┐
│  Open edX   │       │  kokoro-fastapi    │
│  LMS / CMS  │──────▶│  (Docker)          │
│             │  HTTP │  Kokoro-82M model  │
│  TTS XBlock │◀──────│  /v1/audio/speech  │
└─────────────┘  MP3  └────────────────────┘
```

- XBlock makes HTTP requests to kokoro-fastapi for TTS generation and voice listing
- Audio stored as base64 MP3 in `Scope.content` field
- No ML dependencies in the XBlock itself — only `requests`

## Requirements

- Open edX (Sumac or later)
- [kokoro-fastapi](https://github.com/remsky/kokoro-fastapi) running and accessible from the LMS/CMS server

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

Set the kokoro-fastapi URL in Django settings:

```python
KOKORO_API_URL = "http://kokoro:8880"
```

Default: `http://localhost:8880`

### Running kokoro-fastapi

CPU:
```bash
docker run -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:v0.3.0
```

GPU:
```bash
docker run --gpus all -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-gpu:v0.3.0
```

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
tts/
├── setup.py                         # Package config (XBlock + requests)
├── tts/
│   ├── __init__.py
│   ├── tts.py                       # TTSXBlock class
│   └── static/
│       ├── html/
│       │   ├── tts.html             # Student view (content + player)
│       │   └── tts_studio.html      # Studio view (two-column editor)
│       ├── js/src/
│       │   ├── tts.js               # Custom audio player JS
│       │   └── tts_studio.js        # TinyMCE, voice loading, save/generate
│       └── css/
│           └── tts.css              # Player + Studio styles
├── tests/
│   └── test_tts.py                  # 17 unit + integration tests
└── samples/                         # Example HTML slides
    ├── ml-intro.html
    ├── internet-history.html
    ├── photosynthesis.html
    ├── supply-demand.html
    └── solar-system.html
```

## Supported Voices

Voices are fetched dynamically from kokoro-fastapi. Naming convention: `{lang}{gender}_{name}`

| Code | Language | Examples |
|------|----------|----------|
| `a` | American English | af_heart, af_bella, am_adam |
| `b` | British English | bf_emma, bm_george |
| `e` | Spanish | ef_dora, em_alex |
| `f` | French | ff_siwis |
| `j` | Japanese | jf_alpha |
| `z` | Mandarin Chinese | zf_xiaobei |

## License

AGPL v3
