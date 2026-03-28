"""Text-to-Speech XBlock with Kokoro-82M narration."""

import base64
import logging

import requests
from importlib.resources import files

from web_fragments.fragment import Fragment
from xblock.core import XBlock
from xblock.fields import String, Scope

log = logging.getLogger(__name__)


def get_kokoro_api_url():
    """Get Kokoro API URL from Django settings with fallback."""
    try:
        from django.conf import settings
        return getattr(settings, 'KOKORO_API_URL', 'http://localhost:8880')
    except Exception:
        return 'http://localhost:8880'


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
        default="af_heart",
        scope=Scope.content,
        help="Kokoro voice ID for TTS generation",
    )
    audio_data = String(
        default="",
        scope=Scope.content,
        help="Base64-encoded MP3 audio data",
    )

    def resource_string(self, path):
        """Handy helper for getting resources from our kit."""
        return files(__package__).joinpath(path).read_text(encoding="utf-8")

    @XBlock.json_handler
    def generate_audio(self, data, suffix=''):
        """Generate audio via kokoro-fastapi and store as base64 MP3."""
        text = data.get('text', '')
        voice = data.get('voice', 'af_heart')

        try:
            response = requests.post(
                f"{get_kokoro_api_url()}/v1/audio/speech",
                json={
                    "model": "kokoro",
                    "input": text,
                    "voice": voice,
                    "response_format": "mp3",
                    "stream": False,
                },
                timeout=30,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as exc:
            log.error("Kokoro API error: %s", exc)
            return {"status": "error", "message": str(exc)}

        self.audio_data = base64.b64encode(response.content).decode('utf-8')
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
        """Fetch available voices from kokoro-fastapi."""
        try:
            response = requests.get(
                f"{get_kokoro_api_url()}/v1/audio/voices",
                timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as exc:
            log.error("Kokoro API error fetching voices: %s", exc)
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

    def studio_view(self, context=None):
        """The Studio editing view."""
        html = self.resource_string("static/html/tts_studio.html")
        audio_display = "block" if self.audio_data else "none"
        audio_src = "data:audio/mpeg;base64," + self.audio_data if self.audio_data else ""
        frag = Fragment(html.format(self=self, audio_display=audio_display, audio_src=audio_src))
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
            ("TTS with content",
             """<tts html_content="&lt;h2&gt;Welcome&lt;/h2&gt;&lt;p&gt;This is a lesson.&lt;/p&gt;" tts_text="Welcome. This is a lesson." />
             """),
            ("Multiple TTS slides",
             """<vertical_demo>
                <tts/>
                <tts/>
                </vertical_demo>
             """),
        ]
