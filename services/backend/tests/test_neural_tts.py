"""
Unit test suite for Zero-Shot Offline Neural Voice Cloning & Style Transfer (Milestone 52 Phase 3).
Requirements: AUDIO-03.1, AUDIO-03.2, AUDIO-03.3
"""

import time
import pytest

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.neural_audio import (
    NeuralTTSStatus,
    ProsodyModulationConfig,
    SynthesizedAudioStreamChunk,
    VoiceTimbreStyle,
)
from services.backend.schemas.reflex_events import ReflexSeverity
from services.backend.voice.neural_tts_engine import (
    NeuralTTSEngine,
    neural_tts_engine,
)
from services.backend.tools.neural_tts_tools import (
    synthesize_neural_speech_stream,
    inspect_neural_tts_profile,
    configure_voice_prosody,
)


@pytest.fixture(autouse=True)
def reset_engine_and_guardian():
    """Ensure engine and guardian state are cleanly reset for each test."""
    guardian.resume()
    neural_tts_engine.update_config(ProsodyModulationConfig())
    neural_tts_engine._is_active = True
    yield
    guardian.resume()
    neural_tts_engine.update_config(ProsodyModulationConfig())


def test_neural_tts_schema_validation():
    """Validates schemas for voice timbres, prosody configurations, and streaming chunks."""
    cfg = ProsodyModulationConfig(
        timbre=VoiceTimbreStyle.JARVIS_BRITISH_BUTLER,
        pitch_scale=1.02,
        tempo_scale=1.05,
        warmth=0.90,
        urgency=0.10,
        accent="en-GB",
    )
    assert cfg.timbre == VoiceTimbreStyle.JARVIS_BRITISH_BUTLER
    assert cfg.pitch_scale == 1.02

    chunk = SynthesizedAudioStreamChunk(
        chunk_index=0,
        samples=[0.05, 0.10, -0.05],
        samples_count=3,
        sample_rate=24000,
        duration_ms=40.0,
        ttfa_ms=18.4,
        is_first_chunk=True,
        is_last_chunk=False,
        timbre=VoiceTimbreStyle.JARVIS_BRITISH_BUTLER,
    )
    assert chunk.ttfa_ms == 18.4
    assert chunk.duration_ms == 40.0

    status = NeuralTTSStatus(
        is_active=True,
        active_timbre=VoiceTimbreStyle.JARVIS_BRITISH_BUTLER,
        average_ttfa_ms=22.1,
        total_chunks_streamed=10,
        total_utterances_synthesized=1,
        is_offline_guaranteed=True,
    )
    assert status.is_offline_guaranteed is True


def test_sub_50ms_ttfa_benchmark():
    """Verifies that Time-to-First-Audio (TTFA) strictly satisfies < 50ms SLA (AUDIO-03.1)."""
    engine = NeuralTTSEngine()
    text = "Good afternoon, sir. All neural audio sub-systems are operating within optimal tolerances."

    t0 = time.perf_counter()
    gen = engine.synthesize_stream(text=text)
    first_chunk = next(gen)
    measured_ttfa_ms = (time.perf_counter() - t0) * 1000.0

    assert first_chunk is not None
    assert first_chunk.is_first_chunk is True
    assert first_chunk.ttfa_ms < 50.0, f"TTFA {first_chunk.ttfa_ms:.2f}ms exceeded 50ms SLA"
    assert measured_ttfa_ms < 50.0, f"Generator first yield latency {measured_ttfa_ms:.2f}ms exceeded 50ms SLA"
    assert len(first_chunk.samples) > 0


def test_jarvis_timbre_conditioning():
    """Verifies reference acoustic profile conditions output to British witty butler (AUDIO-03.2)."""
    engine = NeuralTTSEngine()
    timbre = engine.config.timbre
    assert timbre == VoiceTimbreStyle.JARVIS_BRITISH_BUTLER

    # Verify Jarvis timbre parameters in acoustic vectors
    params = engine._timbre_vectors[VoiceTimbreStyle.JARVIS_BRITISH_BUTLER]
    assert params["base_f0"] == 120.0  # Baritone butler frequency
    assert params["accent"] == "en-GB"
    assert params["warmth_weight"] == 0.85

    # Check generated waveform characteristics
    gen = engine.synthesize_stream(text="At your command.")
    chunks = list(gen)
    assert len(chunks) > 0
    assert chunks[0].timbre == VoiceTimbreStyle.JARVIS_BRITISH_BUTLER


def test_reflex_severity_prosody_modulation():
    """Verifies reflex severity dynamically modulates pitch, tempo, and urgency (AUDIO-03.3)."""
    engine = NeuralTTSEngine()

    # 1. Success severity: calm, high warmth, zero urgency
    success_cfg = engine.derive_prosody_for_severity(ReflexSeverity.SUCCESS)
    assert success_cfg.warmth >= 0.90
    assert success_cfg.urgency == 0.00
    assert success_cfg.tempo_scale == 1.00

    # 2. Warning severity: elevated pitch, moderate urgency
    warning_cfg = engine.derive_prosody_for_severity(ReflexSeverity.WARNING)
    assert warning_cfg.pitch_scale > 1.00
    assert warning_cfg.tempo_scale > 1.00
    assert warning_cfg.urgency > 0.20

    # 3. Critical severity: high urgency, sharp pitch, rapid tempo
    critical_cfg = engine.derive_prosody_for_severity(ReflexSeverity.CRITICAL)
    assert critical_cfg.pitch_scale >= 1.15
    assert critical_cfg.tempo_scale >= 1.20
    assert critical_cfg.urgency >= 0.80

    # Test synthesis with critical severity
    gen = engine.synthesize_stream(text="Critical memory alert detected, sir.", severity=ReflexSeverity.CRITICAL)
    chunks = list(gen)
    assert len(chunks) > 0
    assert chunks[0].samples_count > 0


def test_guardian_kill_switch_streaming_halt():
    """Verifies that triggering the Guardian immediately terminates audio generation (Rule 3)."""
    engine = NeuralTTSEngine()

    # Trigger kill switch before synthesis
    guardian.trigger("Emergency stop test")
    chunks = list(engine.synthesize_stream(text="Initiating quantum drive."))
    assert len(chunks) == 0

    # Resume and trigger mid-stream
    guardian.resume()
    gen = engine.synthesize_stream(text="A long detailed report containing many words to produce multiple streaming audio chunks.")
    first_chunk = next(gen)
    assert first_chunk is not None

    # Trigger kill switch during streaming
    guardian.trigger("Mid-stream killswitch")
    remaining_chunks = list(gen)
    # The next chunk iteration sees guardian.is_halted and halts
    assert len(remaining_chunks) == 0


def test_registered_neural_tts_tools():
    """Verifies tool registration, tier classifications, and safety execution."""
    t_synth = registry.get("synthesize_neural_speech_stream")
    assert t_synth is not None
    assert t_synth.tier == 0

    t_inspect = registry.get("inspect_neural_tts_profile")
    assert t_inspect is not None
    assert t_inspect.tier == 0

    t_config = registry.get("configure_voice_prosody")
    assert t_config is not None
    assert t_config.tier == 1

    # Execute synthesize tool
    res = synthesize_neural_speech_stream(text="Good evening, sir.", severity="SUCCESS")
    assert res["is_under_50ms_sla"] is True
    assert res["ttfa_ms"] < 50.0
    assert res["timbre"] == "JARVIS_BRITISH_BUTLER"
    assert res["chunks_count"] > 0

    # Execute inspect tool
    prof_res = inspect_neural_tts_profile()
    assert prof_res["is_offline_guaranteed"] is True
    assert prof_res["active_timbre"] == "JARVIS_BRITISH_BUTLER"

    # Execute configure tool
    cfg_res = configure_voice_prosody(pitch_scale=1.05, warmth=0.92)
    assert cfg_res["success"] is True
    assert cfg_res["updated_prosody"]["pitch_scale"] == 1.05
    assert cfg_res["updated_prosody"]["warmth"] == 0.92
