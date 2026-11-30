"""Unit test suite for Zero-Latency Streaming VAD & Acoustic Noise Suppression (Milestone 52 Phase 1).

Tests:
1. Neural audio schemas validation, serialization, and helper properties.
2. Sub-15ms speech onset detection and VAD state transitions.
3. Dynamic acoustic noise gate and spectral subtraction attenuation.
4. Instantaneous (<10ms) acoustic barge-in trigger under active playback.
5. Speech offset hold-time hysteresis and state recovery.
6. Registered streaming VAD safety tools and configuration.
"""

import math
import time
import pytest

from services.backend.schemas.neural_audio import (
    AudioFrame,
    AcousticProfile,
    BargeInEvent,
    NoiseGateConfig,
    VADState,
)
from services.backend.voice.streaming_vad_filter import StreamingVADFilter
from services.backend.tools.streaming_vad_tools import (
    inspect_acoustic_stream_state,
    process_audio_stream_frame,
    configure_streaming_vad,
)


def _generate_sine_wave(freq_hz: float = 440.0, amplitude: float = 0.5, count: int = 512, sample_rate: int = 16000) -> list[float]:
    """Generates synthetic PCM sine wave samples."""
    return [amplitude * math.sin(2.0 * math.pi * freq_hz * (i / sample_rate)) for i in range(count)]


def _generate_noise(amplitude: float = 0.005, count: int = 512) -> list[float]:
    """Generates synthetic low-level noise floor samples."""
    # Deterministic pseudo-noise
    return [amplitude * (((i * 7 + 13) % 100) / 100.0 - 0.5) for i in range(count)]


def test_vad_schema_validation():
    """Verify neural audio schemas, enums, and properties."""
    frame = AudioFrame(
        sample_rate=16000,
        samples_count=512,
        energy_rms=0.25,
        energy_db=-12.0,
        vad_state=VADState.ACTIVE_SPEECH,
        is_speech=True,
    )
    assert frame.is_speech is True
    assert frame.vad_state == VADState.ACTIVE_SPEECH
    assert frame.frame_id.startswith("frm_")

    dump = frame.model_dump()
    assert dump["vad_state"] == "ACTIVE_SPEECH"
    assert dump["energy_db"] == -12.0


def test_sub_15ms_speech_onset_detection():
    """Verify speech onset is detected within < 15.0ms SLA."""
    filter_engine = StreamingVADFilter(
        config=NoiseGateConfig(threshold_db=-35.0, hold_ms=50.0)
    )

    # 1. Feed silence
    silence = _generate_noise(amplitude=0.001)
    frm_silence, _, _ = filter_engine.process_frame(silence)
    assert frm_silence.vad_state == VADState.SILENCE
    assert frm_silence.is_speech is False

    # 2. Feed voice speech onset
    speech_samples = _generate_sine_wave(amplitude=0.4)  # ~ -10 dBFS
    t0 = time.perf_counter()
    frm_speech, _, _ = filter_engine.process_frame(speech_samples)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Strict SLA verification: frame processing must take < 15.0ms
    assert elapsed_ms < 15.0, f"Speech onset detection took {elapsed_ms:.2f}ms (>15ms)"
    assert frm_speech.vad_state == VADState.SPEECH_ONSET
    assert frm_speech.is_speech is True

    # 3. Feed continued speech -> ACTIVE_SPEECH
    frm_active, _, _ = filter_engine.process_frame(speech_samples)
    assert frm_active.vad_state == VADState.ACTIVE_SPEECH


def test_noise_gate_spectral_subtraction():
    """Verify acoustic noise gate suppresses background noise below threshold."""
    filter_engine = StreamingVADFilter(
        config=NoiseGateConfig(threshold_db=-30.0, spectral_subtraction_gain=0.90)
    )

    # Low-level noise (-50 dBFS)
    noise_samples = _generate_noise(amplitude=0.003)
    frame, gated, _ = filter_engine.process_frame(noise_samples)

    assert frame.vad_state == VADState.SILENCE
    # Gated samples must be attenuated by 90% (spectral_subtraction_gain)
    for orig, g in zip(noise_samples, gated):
        assert abs(g) <= abs(orig) * 0.15


def test_acoustic_barge_in_instant_trigger():
    """Verify speech onset triggers instantaneous (<10ms) barge-in mute."""
    filter_engine = StreamingVADFilter(
        config=NoiseGateConfig(threshold_db=-35.0)
    )

    barge_in_events = []
    filter_engine.register_barge_in_callback(lambda ev: barge_in_events.append(ev))

    # Speech onset while audio is playing
    speech_samples = _generate_sine_wave(amplitude=0.35)
    frame, _, barge_in = filter_engine.process_frame(speech_samples, is_audio_playing=True)

    assert frame.vad_state == VADState.SPEECH_ONSET
    assert barge_in is not None
    assert barge_in.attenuation_factor == 0.0  # Instant hard mute
    assert barge_in.reaction_latency_ms < 10.0  # <10ms trigger SLA
    assert len(barge_in_events) == 1


def test_speech_offset_and_hold_time():
    """Verify speech holds through momentary pauses before transitioning to silence."""
    filter_engine = StreamingVADFilter(
        config=NoiseGateConfig(threshold_db=-35.0, hold_ms=60.0)
    )

    speech_samples = _generate_sine_wave(amplitude=0.4)
    filter_engine.process_frame(speech_samples)  # ONSET
    filter_engine.process_frame(speech_samples)  # ACTIVE

    # First silent frame: should remain ACTIVE due to hold timer
    silence = _generate_noise(amplitude=0.001)
    frm_hold, _, _ = filter_engine.process_frame(silence)
    assert frm_hold.vad_state == VADState.ACTIVE_SPEECH

    # Wait past hold_ms and feed silence again -> SPEECH_OFFSET
    time.sleep(0.08)
    frm_offset, _, _ = filter_engine.process_frame(silence)
    assert frm_offset.vad_state == VADState.SPEECH_OFFSET

    # Next silent frame -> SILENCE
    frm_sil, _, _ = filter_engine.process_frame(silence)
    assert frm_sil.vad_state == VADState.SILENCE


def test_registered_streaming_vad_tools():
    """Verify registered streaming VAD tools operate cleanly."""
    # 1. Inspect state tool
    state = inspect_acoustic_stream_state(include_profile=True)
    assert "current_state" in state
    assert "acoustic_profile" in state
    assert state["acoustic_profile"]["is_calibrated"] is True

    # 2. Process frame tool
    samples = _generate_sine_wave(amplitude=0.3)
    res_proc = process_audio_stream_frame(samples=samples, is_audio_playing=True)
    assert res_proc["is_speech"] is True
    assert "frame" in res_proc

    # 3. Configure VAD tool
    res_cfg = configure_streaming_vad(
        threshold_db=-38.0,
        hold_ms=120.0
    )
    assert res_cfg["success"] is True
    assert res_cfg["updated_config"]["threshold_db"] == -38.0
    assert res_cfg["updated_config"]["hold_ms"] == 120.0
