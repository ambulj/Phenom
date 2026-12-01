"""
Pytest configuration and custom marker hooks for Phenom backend tests.
Handles automatic skipping for Windows-only and audio-hardware dependent tests.
"""

import os
import sys
import types
import pytest

os.environ.setdefault("PHENOM_DISABLE_MIC_STREAM", "1")

def has_working_audio() -> bool:
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        return len(devices) > 0
    except Exception:
        return False

AUDIO_AVAILABLE = has_working_audio()
IS_WINDOWS = sys.platform == "win32"

if not AUDIO_AVAILABLE and os.environ.get("CI") == "true":
    class _PortAudioStubError(Exception):
        pass

    _sd_stub = types.SimpleNamespace(
        PortAudioError=_PortAudioStubError,
        query_devices=lambda *a, **kw: [],
        InputStream=object,
        OutputStream=object,
        play=lambda *a, **kw: None,
        stop=lambda *a, **kw: None,
    )
    sys.modules["sounddevice"] = _sd_stub

def pytest_configure(config):
    config.addinivalue_line(
        "markers", "windows_only: Mark test as requiring Windows OS (APIs, registry, win32cred, uiautomation)"
    )
    config.addinivalue_line(
        "markers", "needs_audio: Mark test as requiring PortAudio and working audio hardware"
    )
    config.addinivalue_line(
        "markers", "slow: Mark test as slow-running (heavy models, long timeouts)"
    )
    config.addinivalue_line(
        "markers", "needs_gpu: Mark test as requiring NVIDIA GPU / CUDA"
    )

def pytest_collection_modifyitems(config, items):
    skip_windows = pytest.mark.skip(reason="Test requires Windows OS (sys.platform == 'win32')")
    skip_audio = pytest.mark.skip(reason="Test requires PortAudio and active audio hardware")

    for item in items:
        if "windows_only" in item.keywords and not IS_WINDOWS:
            item.add_marker(skip_windows)
        if "needs_audio" in item.keywords and not AUDIO_AVAILABLE:
            item.add_marker(skip_audio)


@pytest.fixture(autouse=True)
def reset_guardian_state():
    try:
        from services.backend.safety.guardian import guardian
        if guardian.is_halted:
            guardian.resume()
    except Exception:
        pass
    yield
    try:
        from services.backend.safety.guardian import guardian
        if guardian.is_halted:
            guardian.resume()
    except Exception:
        pass

