"""
Comprehensive End-to-End Integration & 100-Cycle Guardian SLA Benchmark for Milestone 58.0.
Verifies complete audio environment & acoustic intelligence pipeline:
- Audio hardware endpoint discovery & session enumeration (Phase 58-01)
- Teleconference call state & meeting detection (Phase 58-02)
- In-memory volatile acoustic scene classification & interruption risk (Phase 58-03)
- Dynamic audio ducking & volume/mute leveling (Phase 58-04)
- CyberHUD audio environment telemetry broadcast (Phase 58-05)
- 100-Cycle Guardian Kill Switch Emergency Halt SLA Benchmark (< 25.0ms)
"""

import time
import statistics
import pytest
import numpy as np

from services.backend.schemas.audio_environment import (
    CallState,
    AcousticScene,
    VolumeAdjustRequest,
)
from services.backend.acoustic.audio_session_resolver import AudioSessionResolver
from services.backend.acoustic.teleconference_detector import TeleconferenceDetector
from services.backend.acoustic.acoustic_scene_classifier import AcousticSceneClassifier
from services.backend.acoustic.dynamic_audio_ducker import DynamicAudioDucker
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.audio_environment_telemetry_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_e2e_state():
    """Ensure mock states are reset for isolated testing."""
    AudioSessionResolver.clear_test_sessions()
    TeleconferenceDetector.clear_test_meeting()
    AcousticSceneClassifier.clear_test_snapshot()
    DynamicAudioDucker.reset_state()
    yield
    AudioSessionResolver.clear_test_sessions()
    TeleconferenceDetector.clear_test_meeting()
    AcousticSceneClassifier.clear_test_snapshot()
    DynamicAudioDucker.reset_state()


@pytest.mark.asyncio
async def test_end_to_end_audio_environment_pipeline():
    """
    Complete E2E integration test exercising every layer of Milestone 58.0:
    1. Endpoint enumeration
    2. Session resolution
    3. Teleconference detection
    4. Volatile acoustic scene classification & risk scoring
    5. Dynamic audio ducking
    6. Volume leveling & mute toggling
    7. CyberHUD telemetry broadcasting
    """
    # 1. Enumerate endpoints
    endpoints = AudioSessionResolver.enumerate_endpoints()
    assert endpoints is not None
    assert endpoints.total_devices > 0

    # 2. Session resolution
    sessions = AudioSessionResolver.enumerate_sessions()
    assert sessions is not None

    # 3. Teleconference detection with simulated meeting
    TeleconferenceDetector.set_test_meeting(
        is_in_call=True,
        call_state=CallState.IN_CALL,
        app_name="Zoom",
        meeting_title="Global Engineering Sync",
        mic_active=True,
    )
    call_status = TeleconferenceDetector.detect_active_call()
    assert call_status.is_in_call is True
    assert call_status.call_state == CallState.IN_CALL
    assert call_status.interruption_safe is False

    # 4. Volatile acoustic scene classification
    scene_snap = AcousticSceneClassifier.classify_ambient_environment()
    assert scene_snap is not None
    # Because call is active, risk must escalate to >= 0.95
    assert scene_snap.interruption_risk_score >= 0.95

    # 5. Dynamic audio ducking & unducking
    duck_res = DynamicAudioDucker.duck(target_attenuation=0.20, ramp_ms=100)
    assert duck_res.success is True
    assert duck_res.is_ducked is True
    assert duck_res.current_attenuation == 0.20

    unduck_res = DynamicAudioDucker.unduck(ramp_ms=300)
    assert unduck_res.success is True
    assert unduck_res.is_ducked is False
    assert unduck_res.current_attenuation == 1.0

    # 6. Volume leveling & mute control
    vol_res = DynamicAudioDucker.adjust_volume(
        VolumeAdjustRequest(target_name="spotify.exe", target_volume=0.65, toggle_mute=False)
    )
    assert vol_res.success is True
    assert vol_res.current_volume == 0.65
    assert vol_res.is_muted is False

    # 7. CyberHUD Telemetry Tool Broadcast
    telemetry_tool = registry.get("broadcast_audio_environment_telemetry")
    assert telemetry_tool is not None
    res = await telemetry_tool.handler_fn()
    assert res["status"] == "success"
    telemetry = res["telemetry"]
    assert "teleconference" in telemetry
    assert "acousticScene" in telemetry
    assert "endpoints" in telemetry
    assert "duckingState" in telemetry
    assert telemetry["isGuardianHalted"] is False


def test_guardian_kill_switch_acoustic_halt_benchmark():
    """
    100-cycle Guardian Kill Switch Emergency Halt SLA Benchmark.
    Verifies that triggering the Guardian Kill Switch halts all operations
    with Mean < 25.0ms and Max < 25.0ms hard SLA.
    """
    guardian._tracked_pids.clear()
    latencies_ms = []

    for _ in range(100):
        t0 = time.perf_counter()
        guardian.trigger(reason="Acoustic environment synthetic emergency halt benchmark")
        elapsed = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed)

        assert guardian.is_halted is True

        # Test that acoustic methods fail immediately under halt
        with pytest.raises(RuntimeError) as exc_info:
            AudioSessionResolver.enumerate_endpoints()
        assert "halted by Guardian Kill Switch" in str(exc_info.value)

        with pytest.raises(RuntimeError) as exc_info2:
            DynamicAudioDucker.duck()
        assert "halted by Guardian Kill Switch" in str(exc_info2.value)

        guardian.resume()
        time.sleep(0.001)  # Micro-yield

    mean_ms = statistics.mean(latencies_ms)
    median_ms = statistics.median(latencies_ms)
    p95_ms = statistics.quantiles(latencies_ms, n=20)[18]
    max_ms = max(latencies_ms)

    print(
        f"\n[Guardian SLA Benchmark] 100 Cycles: "
        f"Mean: {mean_ms:.4f}ms | Median: {median_ms:.4f}ms | "
        f"P95: {p95_ms:.4f}ms | Max: {max_ms:.4f}ms (Target: < 25.0ms)"
    )

    assert mean_ms < 25.0, f"Mean latency {mean_ms}ms exceeded 25.0ms SLA"
    assert max_ms < 25.0, f"Max latency {max_ms}ms exceeded 25.0ms SLA"
