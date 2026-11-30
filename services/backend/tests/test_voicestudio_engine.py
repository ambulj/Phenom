"""
test_voicestudio_engine.py
Verification suite for VoiceStudio Engine (debpalash/voicestudio integration).
Tests speech synthesis, voice cloning, Rule 8 anti-checkout enforcement, and Guardian SLA (<25ms).
"""

import os
import time
import tempfile
import pytest

from services.backend.voice.voicestudio_engine import (
    voicestudio_engine,
    Rule8ViolationError,
)
from services.backend.tools.voice_cloning_tools import (
    handle_voicestudio_synthesize,
    handle_voicestudio_status,
    handle_voicestudio_clone_voice,
)
from services.backend.safety.guardian import guardian


@pytest.fixture(autouse=True)
def reset_guardian():
    """Ensure Guardian is reset before and after every test."""
    guardian.resume()
    yield
    guardian.resume()


def test_voicestudio_health_check():
    """Verify health check query and graceful offline fallback detection."""
    health = voicestudio_engine.check_health()
    assert health["status"] in ("ONLINE", "OFFLINE")
    assert health["latency_ms"] >= 0.0
    assert "fallback_active" in health
    assert "server_info" in health


def test_voicestudio_synthesize_offline_fallback(monkeypatch):
    """Verify speech synthesis returns valid audio metadata via fallback."""
    monkeypatch.setattr(voicestudio_engine, "_is_daemon_listening", lambda: False)
    res = voicestudio_engine.synthesize(
        text="All systems operational and ready for deployment.",
        voice_id="jarvis_butler",
        speed=1.1,
        emotion="witty",
        pitch_shift_pct=5.0,
    )
    assert res["status"] == "SUCCESS"
    assert res["backend"] == "phenom_internal_fallback"
    assert res["voice_id"] == "jarvis_butler"
    assert res["duration_sec"] > 0.0
    assert res["audio_bytes_length"] > 0
    assert res["sample_rate"] == 24000
    assert res["latency_ms"] < 250.0


def test_voicestudio_rule8_anti_checkout_synthesis():
    """Verify Rule 8 blocks speech synthesis requests with payment or checkout terms."""
    with pytest.raises(Rule8ViolationError) as exc_info:
        voicestudio_engine.synthesize(
            text="Please enter your credit card number for payment checkout.",
            voice_id="jarvis_butler",
        )
    assert "Rule 8 Violation" in str(exc_info.value)


def test_voicestudio_rule8_anti_checkout_cloning():
    """Verify Rule 8 blocks voice cloning requests with payment terms in title or description."""
    with pytest.raises(Rule8ViolationError) as exc_info:
        voicestudio_engine.clone_voice(
            reference_audio_path="dummy.wav",
            voice_name="Stripe Billing Assistant",
            description="Processes checkout payments",
        )
    assert "Rule 8 Violation" in str(exc_info.value)


def test_voicestudio_guardian_kill_switch_sla():
    """Verify Guardian emergency halt halts VoiceStudio synthesis within < 25ms SLA."""
    guardian.trigger("Emergency acoustic halt")

    latencies = []
    for _ in range(10):
        t0 = time.perf_counter()
        with pytest.raises(RuntimeError, match="Guardian emergency stop engaged"):
            voicestudio_engine.synthesize(
                text="Emergency broadcast in progress.",
                voice_id="jarvis_butler",
            )
        latencies.append((time.perf_counter() - t0) * 1000.0)

    max_lat = max(latencies)
    avg_lat = sum(latencies) / len(latencies)
    assert max_lat < 25.0, f"Guardian halt latency {max_lat:.2f}ms exceeded 25.0ms SLA"
    assert avg_lat < 5.0, f"Guardian avg halt latency {avg_lat:.2f}ms exceeded 5.0ms threshold"


def test_voicestudio_tools_integration():
    """Verify ToolRegistry handler functions for VoiceStudio."""
    status_res = handle_voicestudio_status()
    assert "health" in status_res
    assert status_res["voices_count"] >= 3

    synth_res = handle_voicestudio_synthesize(
        text="Awaiting your next directive, Commander.",
        voice_id="tactical_brief",
        speed=1.0,
    )
    assert synth_res["status"] == "SUCCESS"

    # Test cloning tool with temporary 16kHz PCM audio file (>= 3.0s requirement)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        # Write 3.5 seconds of 16kHz PCM audio bytes (16000 samples/sec * 2 bytes/sample * 3.5 sec)
        tmp.write(bytes([128] * int(16000 * 3.5 * 2)))
        tmp_path = tmp.name

    try:
        clone_res = handle_voicestudio_clone_voice(
            reference_audio_path=tmp_path,
            voice_name="Tactical Operative",
            description="Deep baritone briefing voice",
        )
        assert clone_res["status"] == "CLONED"
        assert clone_res["voice_name"] == "Tactical Operative"
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
