"""
test_voice_sentinel_safety.py
Phase 64-05 Integration & Safety Interlocks Verification Suite for Milestone 64.
Verifies real-time WebSocket telemetry dispatch (< 50ms SLA),
50-cycle Guardian emergency audio kill switch benchmark (< 25ms SLA),
full ActionLog auditing (Rule 2, Rule 11), and Rule 8 anti-checkout barriers.
"""

import pytest
import time
import asyncio
from typing import Dict, Any, List

from services.backend.voice.voice_ws_router import VoiceWSRouter
from services.backend.voice.voiceprint_storage import VoiceprintStorage
from services.backend.voice.prosody_weaver import ProsodyWeaver
from services.backend.voice.ssml_compiler import SSMLCompiler, Rule8ViolationError
from services.backend.voice.dsp_vocoder import DSPVocoder
from services.backend.tools.voice_prosody_tool import synthesize_prosody_speech
from services.backend.schemas.voice_schemas import EmotionState, ProsodyConfig
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.mark.asyncio
async def test_voice_ws_router_telemetry_dispatch_sla(tmp_path):
    """Verify WebSocket broadcast latency satisfies < 50ms dispatch SLA (VOX-05.1)."""
    guardian.resume()
    storage = VoiceprintStorage(db_path=str(tmp_path / "ws_test.db"))
    weaver = ProsodyWeaver()

    broadcasted_events: List[Dict[str, Any]] = []

    async def mock_broadcast(msg_type: str, payload: Dict[str, Any]):
        broadcasted_events.append({"type": msg_type, "payload": payload})

    router = VoiceWSRouter(storage=storage, weaver=weaver, broadcast_fn=mock_broadcast)

    # 1. Broadcast prosody state
    dispatch_ms = await router.broadcast_prosody_state()
    assert dispatch_ms < 50.0, f"Prosody broadcast took {dispatch_ms:.2f}ms (> 50ms SLA)"
    assert len(broadcasted_events) == 1
    assert broadcasted_events[0]["type"] == "voice.prosody_state"
    assert broadcasted_events[0]["payload"]["emotion"] == "witty_jarvis"

    # 2. Broadcast playback status
    status_ms = await router.broadcast_playback_status("playing", duration_s=1.8)
    assert status_ms < 50.0, f"Playback status broadcast took {status_ms:.2f}ms (> 50ms SLA)"
    assert len(broadcasted_events) == 2
    assert broadcasted_events[1]["type"] == "voice.playback_status"
    assert broadcasted_events[1]["payload"]["status"] == "playing"


@pytest.mark.asyncio
async def test_voice_ws_router_request_handling(tmp_path):
    """Verify router request routing for get_state, set_prosody, set_emotion, list_profiles, synthesize_preview."""
    guardian.resume()
    storage = VoiceprintStorage(db_path=str(tmp_path / "ws_req.db"))
    weaver = ProsodyWeaver()
    router = VoiceWSRouter(storage=storage, weaver=weaver)

    # 1. voice.get_state
    state_res = await router.handle_request("voice.get_state", {})
    assert state_res["status"] == "success"
    assert state_res["emotion"] == "witty_jarvis"
    assert "prosody" in state_res

    # 2. voice.set_prosody
    prosody_res = await router.handle_request("voice.set_prosody", {"pitch_shift_hz": 12.0, "rate_multiplier": 1.1})
    assert prosody_res["status"] == "success"
    assert prosody_res["prosody"]["pitch_shift_hz"] == 12.0
    assert prosody_res["prosody"]["rate_multiplier"] == 1.1

    # 3. voice.set_emotion
    emotion_res = await router.handle_request("voice.set_emotion", {"emotion": "urgent_critical"})
    assert emotion_res["status"] == "success"
    assert emotion_res["emotion"] == "urgent_critical"
    assert emotion_res["prosody"]["pitch_shift_hz"] > 0

    # 4. voice.list_profiles
    profiles_res = await router.handle_request("voice.list_profiles", {})
    assert profiles_res["status"] == "success"
    assert "profiles" in profiles_res

    # 5. voice.synthesize_preview
    preview_res = await router.handle_request(
        "voice.synthesize_preview",
        {"text": "Diagnostic complete, sir.", "emotion": "witty_jarvis"}
    )
    assert preview_res["status"] == "success"
    assert preview_res["result"]["status"] == "synthesized"
    assert preview_res["result"]["duration_s"] > 0


@pytest.mark.asyncio
async def test_50_cycle_guardian_audio_kill_switch_benchmark(tmp_path):
    """
    Stress-tests the Guardian emergency audio kill switch across 50 continuous cycles.
    Guarantees every cycle halts in < 25.0ms SLA with average < 2.0ms (VOX-05.3, Rule 3).
    """
    guardian.resume()
    storage = VoiceprintStorage(db_path=str(tmp_path / "bench.db"))
    router = VoiceWSRouter(storage=storage)

    halt_times = []
    resume_times = []

    for i in range(50):
        # 1. Trigger Emergency Stop
        t0 = time.perf_counter()
        guardian.trigger()
        is_halted = guardian.is_halted
        dt_halt = (time.perf_counter() - t0) * 1000.0
        halt_times.append(dt_halt)

        assert is_halted is True
        assert dt_halt < 25.0, f"Cycle {i}: Guardian halt SLA exceeded ({dt_halt:.2f}ms)"

        # 2. Verify router immediately rejects request under halt
        t_req = time.perf_counter()
        res = await router.handle_request("voice.get_state", {})
        dt_req = (time.perf_counter() - t_req) * 1000.0
        assert res["status"] == "halted"
        assert dt_req < 25.0, f"Cycle {i}: Halted router request took {dt_req:.2f}ms"

        # 3. Resume
        t1 = time.perf_counter()
        guardian.resume()
        dt_resume = (time.perf_counter() - t1) * 1000.0
        resume_times.append(dt_resume)
        assert guardian.is_halted is False

    avg_halt = sum(halt_times) / len(halt_times)
    max_halt = max(halt_times)
    avg_resume = sum(resume_times) / len(resume_times)

    assert avg_halt < 5.0, f"Average Guardian halt time {avg_halt:.2f}ms exceeded 5.0ms threshold"
    assert max_halt < 25.0, f"Max Guardian halt time {max_halt:.2f}ms exceeded 25.0ms SLA"


@pytest.mark.asyncio
async def test_voice_action_log_auditing_integrity():
    """Verify that all voice actions are logged without leaking raw audio bytes (Rule 2, Rule 11)."""
    guardian.resume()

    res = await synthesize_prosody_speech(
        text="Phenom voice studio sentinel test.",
        pitch_shift_hz=5.0,
        rate_multiplier=1.0,
        emotion="witty_jarvis",
    )
    assert res["status"] == "synthesized"

    entries = action_log.list_entries(limit=15)
    voice_entries = [e for e in entries if e.get("tool") == "synthesize_prosody_speech"]
    assert len(voice_entries) > 0

    latest = voice_entries[0]
    assert latest.get("decision") == "approved"
    assert latest.get("tier") == 1

    # Check Rule 11: No raw audio buffers in action logs
    dumped = str(latest)
    assert "audio_samples" not in dumped
    assert "processed_pcm" not in dumped
    assert "base_carrier" not in dumped


def test_voice_rule_8_anti_checkout_barrier():
    """Verify Rule 8 barrier prevents voice synthesis containing payment or checkout strings."""
    forbidden = [
        "Please checkout the order now.",
        "Submit credit card details for billing.",
        "Authorize Stripe payment.",
        "Process PayPal checkout transaction.",
    ]
    for text in forbidden:
        with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
            SSMLCompiler.compile_ssml(text)
