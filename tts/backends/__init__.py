"""TTS backend resolution."""

import threading

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from tts.backends.base import TTSBackend

_backend_instance = None
_backend_lock = threading.Lock()


def get_backend():
    """Resolve, validate, and return the configured TTS backend.

    Uses TTS_BACKEND setting (dotted path) and TTS_BACKEND_OPTIONS (kwargs).
    Caches the instance as a module-level singleton.
    """
    global _backend_instance
    if _backend_instance is None:
        with _backend_lock:
            if _backend_instance is None:
                backend_path = getattr(
                    settings, 'TTS_BACKEND', 'tts.backends.kokoro.KokoroBackend'
                )
                backend_options = getattr(settings, 'TTS_BACKEND_OPTIONS', {})

                try:
                    backend_class = import_string(backend_path)
                except ImportError as exc:
                    raise ImportError(
                        f"Could not import TTS_BACKEND '{backend_path}': {exc}"
                    ) from exc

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
