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
        audio_src = "data:audio/mpeg;base64," + self.audio_data if self.audio_data else ""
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
            ("TTS: Introduction to Machine Learning",
             """<tts html_content="&lt;div style='font-family: Georgia, serif; max-width: 720px; margin: 0 auto;'&gt;&lt;h2 style='color: #1a365d; border-bottom: 3px solid #3182ce; padding-bottom: 8px;'&gt;Introduction to Machine Learning&lt;/h2&gt;&lt;p style='color: #4a5568; font-size: 16px; line-height: 1.8;'&gt;Machine learning is a subset of artificial intelligence that enables systems to &lt;strong&gt;learn and improve from experience&lt;/strong&gt; without being explicitly programmed.&lt;/p&gt;&lt;div style='background: linear-gradient(135deg, #ebf8ff, #e9d8fd); border-radius: 12px; padding: 20px; margin: 16px 0;'&gt;&lt;h3 style='color: #2d3748; margin-top: 0;'&gt;Three Types of ML&lt;/h3&gt;&lt;ul style='color: #4a5568; line-height: 2;'&gt;&lt;li&gt;&lt;strong style='color: #2b6cb0;'&gt;Supervised Learning&lt;/strong&gt; &amp;mdash; learns from labeled data&lt;/li&gt;&lt;li&gt;&lt;strong style='color: #6b46c1;'&gt;Unsupervised Learning&lt;/strong&gt; &amp;mdash; finds patterns in unlabeled data&lt;/li&gt;&lt;li&gt;&lt;strong style='color: #2f855a;'&gt;Reinforcement Learning&lt;/strong&gt; &amp;mdash; learns through trial and reward&lt;/li&gt;&lt;/ul&gt;&lt;/div&gt;&lt;blockquote style='border-left: 4px solid #3182ce; margin: 16px 0; padding: 12px 20px; background: #f7fafc; color: #2d3748; font-style: italic;'&gt;&amp;ldquo;A computer program is said to learn from experience E, if its performance at task T improves with experience E.&amp;rdquo; &amp;mdash; Tom Mitchell&lt;/blockquote&gt;&lt;/div&gt;"
                  tts_text="Introduction to Machine Learning. Machine learning is a subset of artificial intelligence that enables systems to learn and improve from experience without being explicitly programmed. There are three main types. First, Supervised Learning, which learns from labeled data. Second, Unsupervised Learning, which finds patterns in unlabeled data. And third, Reinforcement Learning, which learns through trial and reward. As Tom Mitchell said: A computer program is said to learn from experience E, if its performance at task T improves with experience E." />
             """),
            ("TTS: History of the Internet",
             """<tts html_content="&lt;div style='font-family: -apple-system, BlinkMacSystemFont, sans-serif; max-width: 720px; margin: 0 auto;'&gt;&lt;h2 style='color: #c53030; margin-bottom: 4px;'&gt;A Brief History of the Internet&lt;/h2&gt;&lt;p style='color: #718096; font-size: 14px; margin-top: 0;'&gt;Module 2 &amp;bull; Lesson 3&lt;/p&gt;&lt;div style='display: flex; gap: 12px; margin: 20px 0;'&gt;&lt;div style='flex: 1; background: #fff5f5; border-radius: 10px; padding: 16px; border: 1px solid #fed7d7;'&gt;&lt;div style='font-size: 28px; margin-bottom: 6px;'&gt;1969&lt;/div&gt;&lt;div style='font-size: 13px; color: #e53e3e; font-weight: bold;'&gt;ARPANET&lt;/div&gt;&lt;div style='font-size: 12px; color: #718096;'&gt;First message sent between UCLA and Stanford&lt;/div&gt;&lt;/div&gt;&lt;div style='flex: 1; background: #fffff0; border-radius: 10px; padding: 16px; border: 1px solid #fefcbf;'&gt;&lt;div style='font-size: 28px; margin-bottom: 6px;'&gt;1983&lt;/div&gt;&lt;div style='font-size: 13px; color: #d69e2e; font-weight: bold;'&gt;TCP/IP&lt;/div&gt;&lt;div style='font-size: 12px; color: #718096;'&gt;Standard protocol adopted across networks&lt;/div&gt;&lt;/div&gt;&lt;div style='flex: 1; background: #f0fff4; border-radius: 10px; padding: 16px; border: 1px solid #c6f6d5;'&gt;&lt;div style='font-size: 28px; margin-bottom: 6px;'&gt;1991&lt;/div&gt;&lt;div style='font-size: 13px; color: #38a169; font-weight: bold;'&gt;World Wide Web&lt;/div&gt;&lt;div style='font-size: 12px; color: #718096;'&gt;Tim Berners-Lee launches the first website&lt;/div&gt;&lt;/div&gt;&lt;/div&gt;&lt;p style='color: #4a5568; font-size: 15px; line-height: 1.8;'&gt;The internet as we know it evolved over decades of research and collaboration. What began as a military project became the backbone of modern civilization, connecting billions of people worldwide.&lt;/p&gt;&lt;/div&gt;"
                  tts_text="A Brief History of the Internet. The story begins in 1969 with ARPANET, when the first message was sent between UCLA and Stanford. In 1983, the TCP/IP protocol was adopted as the standard across networks, unifying communication. Then in 1991, Tim Berners-Lee launched the first website, giving birth to the World Wide Web. The internet as we know it evolved over decades of research and collaboration. What began as a military project became the backbone of modern civilization, connecting billions of people worldwide." />
             """),
            ("Multiple TTS slides",
             """<vertical_demo>
                <tts/>
                <tts/>
                </vertical_demo>
             """),
        ]
