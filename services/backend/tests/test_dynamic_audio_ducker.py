"""
Unit Tests for Sovereign Dynamic Audio Ducking & Media Choreographer (Milestone 58.0 - Phase 4).
Verifies:
- Dynamic audio ducking and unducking state transitions
- Application and endpoint volume leveling within [0.0 - 1.0] bounds
- Mute toggle state persistence
- Safety Engine Tier 1 tool registration and preview functions
- Guardian kill switch emergency halt compliance
"""

import time
import pytest

from services.backend.schemas.audio_environment import VolumeAdjustRequest
from services.backend.acoustic.dynamic_audio_ducker import DynamicAudioDucker
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
import services.backend.tools.audio_control_tools  # Ensure registered


@pytest.fixture(autouse=True)
def cleanup_ducker_state():
    """Ensure ducker state is reset after each test."""
    DynamicAudioDucker.reset_state()
    yield
    DynamicAudioDucker.reset_state()


def test_duck_and_unduck_transitions():
    """Verify ducking attenuates volume and unducking restores full 1.0 multiplier."""
    assert DynamicAudioDucker.is_ducked() is False
    assert DynamicAudioDucker.current_attenuation() == 1.0

    # Duck to 25%
    duck_res = DynamicAudioDucker.duck(target_attenuation=0.25, ramp_ms=100)
    assert duck_res.success is True
    assert duck_res.is_ducked is True
    assert duck_res.current_attenuation == 0.25
    assert DynamicAudioDucker.is_ducked() is True
    assert DynamicAudioDucker.current_attenuation() == 0.25

    # Unduck back to 100%
    unduck_res = DynamicAudioDucker.unduck(ramp_ms=300)
    assert unduck_res.success is True
    assert unduck_res.is_ducked is False
    assert unduck_res.current_attenuation == 1.0
    assert DynamicAudioDucker.is_ducked() is False
    assert DynamicAudioDucker.current_attenuation() == 1.0


def test_adjust_volume_bounds_and_clamping():
    """Verify volume adjustments persist and clamp cleanly between 0.0 and 1.0."""
    req = VolumeAdjustRequest(target_name="spotify.exe", target_volume=0.70)
    res = DynamicAudioDucker.adjust_volume(req)
    assert res.success is True
    assert res.current_volume == 0.70
    assert res.previous_volume == 1.0

    # Second adjustment
    req2 = VolumeAdjustRequest(target_name="spotify.exe", target_volume=0.45)
    res2 = DynamicAudioDucker.adjust_volume(req2)
    assert res2.current_volume == 0.45
    assert res2.previous_volume == 0.70

    # Max and min valid volume
    req_high = VolumeAdjustRequest(target_name="spotify.exe", target_volume=1.0)
    res_high = DynamicAudioDucker.adjust_volume(req_high)
    assert res_high.current_volume == 1.0

    req_low = VolumeAdjustRequest(target_name="spotify.exe", target_volume=0.0)
    res_low = DynamicAudioDucker.adjust_volume(req_low)
    assert res_low.current_volume == 0.0

    # Schema rejects values outside [0.0 - 1.0]
    with pytest.raises(Exception):
        VolumeAdjustRequest(target_name="spotify.exe", target_volume=1.5)


def test_mute_toggling():
    """Verify endpoint mute state toggling."""
    req_mute = VolumeAdjustRequest(target_name="Speakers", toggle_mute=True)
    res_mute = DynamicAudioDucker.adjust_volume(req_mute)
    assert res_mute.is_muted is True

    req_unmute = VolumeAdjustRequest(target_name="Speakers", toggle_mute=False)
    res_unmute = DynamicAudioDucker.adjust_volume(req_unmute)
    assert res_unmute.is_muted is False


def test_registered_audio_control_tools():
    """Verify Tier 1 tool registration and preview formatting."""
    t_vol = registry.get("adjust_application_volume")
    assert t_vol is not None
    assert t_vol.tier == 1
    prev_vol = t_vol.preview_fn({"target_name": "spotify.exe", "target_volume": 0.60})
    assert "[Tier 1]" in prev_vol
    assert "spotify.exe" in prev_vol
    assert "60%" in prev_vol

    t_mute = registry.get("set_endpoint_mute")
    assert t_mute is not None
    assert t_mute.tier == 1
    prev_mute = t_mute.preview_fn({"target_name": "Microphone", "is_muted": True})
    assert "[Tier 1]" in prev_mute
    assert "Mute 'Microphone'" in prev_mute


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution returns result and respects Guardian emergency halt."""
    t_vol = registry.get("adjust_application_volume")
    assert t_vol is not None

    res = await t_vol.handler_fn(target_name="vlc.exe", target_volume=0.80)
    assert res["status"] == "success"
    assert res["result"]["current_volume"] == 0.80

    t_mute = registry.get("set_endpoint_mute")
    assert t_mute is not None

    res_m = await t_mute.handler_fn(target_name="vlc.exe", is_muted=True)
    assert res_m["status"] == "success"
    assert res_m["result"]["is_muted"] is True

    # Under Guardian halt
    guardian.trigger(reason="Test dynamic audio ducker emergency halt")
    try:
        with pytest.raises(RuntimeError) as exc_info:
            await t_vol.handler_fn(target_name="vlc.exe", target_volume=0.50)
        assert "halted by Guardian Kill Switch" in str(exc_info.value)

        with pytest.raises(RuntimeError) as exc_info2:
            await t_mute.handler_fn(target_name="vlc.exe", is_muted=False)
        assert "halted by Guardian Kill Switch" in str(exc_info2.value)
    finally:
        guardian.resume()
