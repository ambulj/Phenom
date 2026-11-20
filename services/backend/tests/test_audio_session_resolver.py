"""
Unit Tests for Windows Audio Session & Active Endpoint Resolver (Milestone 58.0 - Phase 1).
Verifies:
- Hardware audio input and output endpoint enumeration
- Application audio session resolution (processes, volume, mute)
- Sub-50ms execution performance SLA
- Safety Engine Tier 0 tool registration and Guardian kill switch compliance
"""

import time
import pytest

from services.backend.schemas.audio_environment import (
    AudioEndpointType,
    AudioSessionInfo,
)
from services.backend.acoustic.audio_session_resolver import (
    AudioSessionResolver,
    KNOWN_AUDIO_PROCESSES,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.audio_session_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_test_sessions():
    """Ensure mock sessions are cleared after each test."""
    AudioSessionResolver.clear_test_sessions()
    yield
    AudioSessionResolver.clear_test_sessions()


def test_enumerate_endpoints():
    """Verify endpoint resolution returns valid inputs and outputs."""
    result = AudioSessionResolver.enumerate_endpoints()
    assert result is not None
    assert result.total_devices > 0
    assert len(result.input_endpoints) > 0 or len(result.output_endpoints) > 0

    if result.output_endpoints:
        first_out = result.output_endpoints[0]
        assert first_out.endpoint_type == AudioEndpointType.OUTPUT
        assert first_out.channels > 0
        assert first_out.default_sample_rate > 0
        assert 0.0 <= first_out.volume_level <= 1.0

    if result.default_output:
        assert result.default_output.endpoint_type == AudioEndpointType.OUTPUT


def test_enumerate_sessions_with_simulated_app():
    """Verify session enumeration detects simulated and live audio applications."""
    # Register synthetic session
    sim = AudioSessionInfo(
        session_id="sess_spotify_test_99",
        process_name="spotify.exe",
        process_id=1234,
        display_name="Spotify Music",
        volume_level=0.85,
        is_muted=False,
        is_active=True,
    )
    AudioSessionResolver.register_test_session(sim)

    result = AudioSessionResolver.enumerate_sessions()
    assert result is not None
    assert result.total_count >= 1

    spotify_sess = next((s for s in result.sessions if s.process_name == "spotify.exe"), None)
    assert spotify_sess is not None
    assert spotify_sess.volume_level == 0.85
    assert spotify_sess.display_name == "Spotify Music"
    assert spotify_sess.is_active is True


def test_sub_50ms_performance_sla():
    """Verify endpoint and session resolution completes within 50ms SLA."""
    t0 = time.perf_counter()
    AudioSessionResolver.enumerate_endpoints()
    t_endpoints_ms = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    AudioSessionResolver.enumerate_sessions()
    t_sessions_ms = (time.perf_counter() - t1) * 1000.0

    print(f"\n[SLA Benchmark] Endpoints: {t_endpoints_ms:.2f}ms | Sessions: {t_sessions_ms:.2f}ms (Target: < 50ms)")
    assert t_endpoints_ms < 50.0, f"Endpoints enumeration {t_endpoints_ms:.2f}ms exceeded 50ms SLA"
    assert t_sessions_ms < 50.0, f"Sessions enumeration {t_sessions_ms:.2f}ms exceeded 50ms SLA"


def test_registered_audio_session_tools():
    """Verify Tier 0 tools are correctly registered with preview functions."""
    t_end = registry.get("get_audio_endpoint_status")
    assert t_end is not None
    assert t_end.tier == 0
    assert "Enumerate system audio input" in t_end.description
    prev_end = t_end.preview_fn({})
    assert "[Tier 0]" in prev_end

    t_sess = registry.get("get_active_audio_sessions")
    assert t_sess is not None
    assert t_sess.tier == 0
    assert "Enumerate active Windows application" in t_sess.description
    prev_sess = t_sess.preview_fn({})
    assert "[Tier 0]" in prev_sess


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution returns expected data and respects Guardian kill switch."""
    t_end = registry.get("get_audio_endpoint_status")
    res_end = await t_end.handler_fn()
    assert res_end["status"] == "success"
    assert "result" in res_end
    assert "total_devices" in res_end["result"]

    t_sess = registry.get("get_active_audio_sessions")
    res_sess = await t_sess.handler_fn()
    assert res_sess["status"] == "success"
    assert "result" in res_sess
    assert "sessions" in res_sess["result"]

    # Under Guardian halt
    guardian.trigger(reason="Test audio session emergency halt")
    try:
        with pytest.raises(RuntimeError) as exc_info:
            await t_end.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)

        with pytest.raises(RuntimeError) as exc_info2:
            await t_sess.handler_fn()
        assert "halted by Guardian Kill Switch" in str(exc_info2.value)
    finally:
        guardian.resume()
