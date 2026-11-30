"""
test_dsp_vocoder.py
Unit tests for Phenom Audio Stream Weaver & Real-Time Pitch/Rate DSP Kernel (Milestone 64 Phase 64-04).
"""

import pytest
import time
import numpy as np
from services.backend.voice.dsp_vocoder import DSPVocoder
from services.backend.tools.voice_prosody_tool import (
    synthesize_prosody_speech,
    _preview_prosody_speech,
    SynthesizeProsodySpeechArgs,
)
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.voice.ssml_compiler import Rule8ViolationError


def generate_synthetic_audio(duration_s: float = 1.0, freq_hz: float = 130.0, sample_rate: int = 22050) -> np.ndarray:
    """Generates synthetic harmonic audio PCM buffer."""
    t = np.linspace(0, duration_s, int(duration_s * sample_rate), endpoint=False)
    audio = 0.6 * np.sin(2 * np.pi * freq_hz * t) + 0.3 * np.sin(2 * np.pi * 2 * freq_hz * t)
    return audio.astype(np.float32)


def test_boundary_smoothing_click_prevention():
    """Verify Hann window fade-in/out tapers boundary discontinuities to zero."""
    # DC step pulse: sudden non-zero step
    raw = np.ones(2205, dtype=np.float32)
    smoothed = DSPVocoder.apply_boundary_smoothing(raw, sample_rate=22050, fade_ms=10.0)

    # First and last samples must be near zero
    assert abs(smoothed[0]) < 0.001
    assert abs(smoothed[-1]) < 0.001
    # Center of buffer maintains unity
    mid = len(smoothed) // 2
    assert abs(smoothed[mid] - 1.0) < 0.01


def test_soft_limiter_gain_and_saturation():
    """Verify soft-knee limiter compresses high amplitudes and prevents clipping > 1.0."""
    audio = generate_synthetic_audio(duration_s=0.2)
    # Apply high gain that would normally clip severely
    limited = DSPVocoder.apply_soft_limiter(audio, gain=4.0)

    assert np.max(limited) <= 1.0
    assert np.min(limited) >= -1.0
    assert limited.dtype == np.float32


def test_tempo_stretching():
    """Verify time-stretching alters audio duration inversely to rate_multiplier."""
    audio = generate_synthetic_audio(duration_s=1.0, sample_rate=22050)
    orig_len = len(audio)

    # 1. Faster (1.5x): length should shorten
    faster = DSPVocoder.stretch_tempo(audio, rate_multiplier=1.5, sample_rate=22050)
    assert len(faster) < orig_len
    expected_fast = orig_len / 1.5
    assert abs(len(faster) - expected_fast) / orig_len < 0.15

    # 2. Slower (0.75x): length should extend
    slower = DSPVocoder.stretch_tempo(audio, rate_multiplier=0.75, sample_rate=22050)
    assert len(slower) > orig_len
    expected_slow = orig_len / 0.75
    assert abs(len(slower) - expected_slow) / orig_len < 0.15


def test_pitch_shifting_preserves_duration():
    """Verify pitch shifting by semitones preserves the exact length of the audio buffer."""
    audio = generate_synthetic_audio(duration_s=1.0, sample_rate=22050)
    orig_len = len(audio)

    shifted_up = DSPVocoder.shift_pitch(audio, semitones=4.0, sample_rate=22050)
    assert len(shifted_up) == orig_len

    shifted_down = DSPVocoder.shift_pitch(audio, semitones=-4.0, sample_rate=22050)
    assert len(shifted_down) == orig_len


def test_full_dsp_process_latency_sla():
    """Verify complete DSP pipeline latency is comfortably below 150ms for 2-second audio."""
    guardian.resume()
    audio = generate_synthetic_audio(duration_s=2.0, sample_rate=22050)

    times = []
    for _ in range(10):
        t0 = time.perf_counter()
        processed = DSPVocoder.process_prosody(
            audio=audio,
            semitones=3.0,
            rate_multiplier=1.1,
            volume=0.9,
            sample_rate=22050,
        )
        dt = (time.perf_counter() - t0) * 1000.0
        times.append(dt)
        assert len(processed) > 0

    avg_ms = sum(times) / len(times)
    assert avg_ms < 50.0, f"Average DSP latency {avg_ms:.2f}ms exceeded 50ms (SLA 150ms)"


def test_guardian_halt_blocks_dsp_processing():
    """Verify Guardian emergency halt blocks DSP processing and logs denial."""
    guardian.resume()
    try:
        t_start = time.perf_counter()
        guardian.trigger()
        halt_latency = (time.perf_counter() - t_start) * 1000.0
        assert halt_latency < 25.0

        audio = generate_synthetic_audio(duration_s=0.5)
        with pytest.raises(RuntimeError, match="Guardian emergency halt active"):
            DSPVocoder.process_prosody(audio, semitones=2.0)

        # Verify action log recorded denial
        recent = action_log.list_entries(limit=10)
        denials = [a for a in recent if a.get("tool") == "dsp_vocoder"]
        assert len(denials) > 0
        assert denials[0].get("decision") == "denied"
    finally:
        guardian.resume()


@pytest.mark.asyncio
async def test_tier1_synthesize_prosody_speech_tool():
    """Verify Tier 1 tool registration, preview generator, and execution."""
    guardian.resume()

    # 1. Registry verification
    tool_entry = registry.get("synthesize_prosody_speech")
    assert tool_entry is not None
    assert tool_entry.tier == 1

    # 2. Preview generation
    preview = _preview_prosody_speech({"text": "System operational, sir.", "emotion": "witty_jarvis", "rate_multiplier": 1.1})
    assert "System operational" in preview
    assert "witty_jarvis" in preview

    # 3. Execution
    res = await synthesize_prosody_speech(
        text="All primary diagnostics nominal at v2.0.",
        pitch_shift_hz=10.0,
        rate_multiplier=1.15,
        volume=0.9,
        emotion="witty_jarvis",
    )
    assert res["status"] == "synthesized"
    assert res["sample_rate"] == 22050
    assert res["duration_s"] > 0
    assert "<speak" in res["ssml"]
    assert res["latency_ms"] < 150.0

    # 4. ActionLog auditing
    recent = action_log.list_entries(limit=10)
    audited = [a for a in recent if a.get("tool") == "synthesize_prosody_speech"]
    assert len(audited) > 0
    assert audited[0].get("decision") == "approved"
    # Never log raw audio PCM bytes
    assert "processed_pcm" not in str(audited[0])

    # 5. Rule 8 anti-checkout barrier
    with pytest.raises(Rule8ViolationError, match="Rule 8 Violation"):
        await synthesize_prosody_speech("Please proceed to checkout on stripe.")

    # 6. Guardian emergency halt barrier
    try:
        guardian.trigger()
        with pytest.raises(RuntimeError, match="Guardian emergency halt active"):
            await synthesize_prosody_speech("Valid harmless message.")
    finally:
        guardian.resume()
