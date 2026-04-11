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
