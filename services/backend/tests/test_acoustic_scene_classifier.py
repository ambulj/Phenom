"""
Unit Tests for Acoustic Scene & Ambient Sound Classifier (Milestone 58.0 - Phase 3).
Verifies:
- Volatile in-memory signal feature extraction (RMS, ZCR, Spectral Centroid)
- Acoustic scene classification (Silence, Speech, Music, Notification, Noise)
- Teleconference contextual interruption risk escalation
- Sub-50ms execution performance SLA
- Safety Engine Tier 0 tool registration and Guardian kill switch compliance
"""

import time
import pytest
import numpy as np

from services.backend.schemas.audio_environment import (
    AcousticScene,
    CallState,
)
from services.backend.acoustic.acoustic_scene_classifier import AcousticSceneClassifier
from services.backend.acoustic.teleconference_detector import TeleconferenceDetector
from services.backend.acoustic.audio_session_resolver import AudioSessionResolver
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.acoustic_scene_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_acoustic_state():
    """Ensure mock acoustic states are cleared after each test."""
    AcousticSceneClassifier.clear_test_snapshot()
    TeleconferenceDetector.clear_test_meeting()
    AudioSessionResolver.clear_test_sessions()
    yield
    AcousticSceneClassifier.clear_test_snapshot()
    TeleconferenceDetector.clear_test_meeting()
    AudioSessionResolver.clear_test_sessions()


def test_feature_extraction_synthetic_signals():
    """Verify in-memory acoustic feature extraction in volatile RAM."""
    sr = 16000
    t = np.linspace(0, 0.5, int(sr * 0.5), endpoint=False)

    # 1. 1000 Hz pure sine tone
    sine_1k = (0.2 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
    rms_sine = AcousticSceneClassifier.calculate_rms(sine_1k)
    zcr_sine = AcousticSceneClassifier.calculate_zcr(sine_1k)
    sc_sine = AcousticSceneClassifier.calculate_spectral_centroid(sine_1k, sr)

    assert 0.12 <= rms_sine <= 0.16
    assert 0.10 <= zcr_sine <= 0.14
    assert 950.0 <= sc_sine <= 1050.0

    # 2. Silence / zero buffer
    silence = np.zeros(1600, dtype=np.float32)
    assert AcousticSceneClassifier.calculate_rms(silence) == 0.0
    assert AcousticSceneClassifier.calculate_zcr(silence) == 0.0
    assert AcousticSceneClassifier.calculate_spectral_centroid(silence, sr) == 0.0


def test_classify_buffer_scenes():
    """Verify scene classification across synthetic silence and speech buffers."""
    sr = 16000
    t = np.linspace(0, 0.5, int(sr * 0.5), endpoint=False)

    # Silence
    quiet_buf = np.zeros(int(sr * 0.5), dtype=np.float32)
    snap_quiet = AcousticSceneClassifier.classify_buffer(quiet_buf, sr)
    assert snap_quiet.scene == AcousticScene.SILENCE_QUIET
    assert snap_quiet.interruption_risk_score <= 0.10

    # Speech-like tone (1500 Hz, moderate energy)
    speech_buf = (0.15 * np.sin(2 * np.pi * 1500 * t)).astype(np.float32)
    snap_speech = AcousticSceneClassifier.classify_buffer(speech_buf, sr)
    assert snap_speech.scene == AcousticScene.SPEECH
    assert snap_speech.interruption_risk_score >= 0.80


def test_teleconference_contextual_risk_escalation():
    """Verify that an active teleconference escalates interruption risk to >= 0.95."""
    TeleconferenceDetector.set_test_meeting(
        is_in_call=True,
        call_state=CallState.IN_CALL,
        app_name="Microsoft Teams",
        meeting_title="Architecture Review",
        mic_active=True,
    )

    snap = AcousticSceneClassifier.classify_ambient_environment()
    assert snap.scene == AcousticScene.SPEECH
    assert snap.interruption_risk_score >= 0.95


def test_sub_50ms_performance_sla():
    """Verify feature extraction and classification complete within 50ms SLA."""
    sr = 16000
    test_buf = np.random.uniform(-0.1, 0.1, int(sr * 0.25)).astype(np.float32)

    t0 = time.perf_counter()
    AcousticSceneClassifier.classify_buffer(test_buf, sr)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    print(f"\n[SLA Benchmark] Acoustic Classification Latency: {elapsed_ms:.2f}ms (Target: < 50ms)")
    assert elapsed_ms < 50.0, f"Acoustic classification {elapsed_ms:.2f}ms exceeded 50ms SLA"


def test_registered_acoustic_scene_tools():
    """Verify Tier 0 tool registration and preview function."""
    tool = registry.get("classify_acoustic_environment")
    assert tool is not None
    assert tool.tier == 0
    assert "interruption risk" in tool.description
    prev = tool.preview_fn({})
    assert "[Tier 0]" in prev


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution returns snapshot and respects Guardian kill switch."""
    tool = registry.get("classify_acoustic_environment")
    assert tool is not None

    res = await tool.handler_fn()
    assert res["status"] == "success"
    assert "result" in res
    assert "interruption_risk_score" in res["result"]
    assert "scene" in res["result"]

    # Under Guardian halt
    guardian.trigger(reason="Test acoustic scene emergency halt")
    try:
        with pytest.raises(RuntimeError) as exc_info:
            await tool.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)
    finally:
        guardian.resume()
