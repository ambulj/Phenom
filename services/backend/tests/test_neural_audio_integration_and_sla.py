"""
End-to-End Integration Test Suite & 100-Cycle Guardian Kill Switch SLA Benchmark
Milestone 52 Phase 5: CyberHUD Audio Waveform Radar & Particle Orb Reactivity
Requirements: AUDIO-05.1, AUDIO-05.2, AUDIO-05.3
"""

import time
import pytest
import numpy as np

from services.backend.safety.guardian import guardian
from services.backend.voice.streaming_vad_filter import StreamingVADFilter
from services.backend.voice.streaming_whisper_engine import StreamingWhisperEngine
from services.backend.voice.neural_tts_engine import NeuralTTSEngine
from services.backend.voice.spatial_audio_soundstage import SpatialAudioSoundstage
from services.backend.schemas.neural_audio import MultiMonitorLayout, SpatialSoundstageConfig, VoiceTimbreStyle
from services.backend.schemas.reflex_events import ReflexSeverity
from services.backend.tools.spatial_audio_tools import broadcast_spatial_audio_telemetry


@pytest.fixture(autouse=True)
def reset_guardian_and_subsystems():
    """Ensure clean slate across guardian and audio subsystems."""
    guardian.resume()
    yield
    guardian.resume()


def test_end_to_end_neural_audio_pipeline_integration():
    """
    End-to-end integration test validating the unified pipeline:
    VAD (<15ms onset) -> Whisper (<100ms chunk) -> Neural TTS (<50ms TTFA) -> Spatial Soundstage.
    """
    # 1. Streaming VAD Detection
    vad = StreamingVADFilter()
    sample_rate = 16000
    t = np.linspace(0, 0.02, int(sample_rate * 0.02), endpoint=False)
    voice_samples = (0.25 * np.sin(2 * np.pi * 300 * t)).astype(np.float32).tolist()

    t_vad_start = time.perf_counter()
    frame, gated, barge_in = vad.process_frame(voice_samples)
    vad_lat_ms = (time.perf_counter() - t_vad_start) * 1000.0

    assert vad_lat_ms < 15.0, f"VAD latency {vad_lat_ms:.2f}ms exceeded 15ms SLA"
    assert frame.is_speech is True

    # 2. Local Streaming Whisper Chunk Transcription
    whisper = StreamingWhisperEngine()
    t_whisper_start = time.perf_counter()
    chunk = whisper.process_audio_chunk(voice_samples)
    whisper_lat_ms = (time.perf_counter() - t_whisper_start) * 1000.0

    assert whisper_lat_ms < 100.0, f"Whisper latency {whisper_lat_ms:.2f}ms exceeded 100ms SLA"
    assert chunk.text != ""
    assert whisper.is_offline() is True

    # 3. Neural TTS Streaming Synthesis with Jarvis British butler timbre
    tts = NeuralTTSEngine()
    t_tts_start = time.perf_counter()
    gen = tts.synthesize_stream("System initialized, sir.", severity=ReflexSeverity.SUCCESS)
    first_chunk = next(gen)
    ttfa_ms = (time.perf_counter() - t_tts_start) * 1000.0

    assert ttfa_ms < 50.0, f"TTFA {ttfa_ms:.2f}ms exceeded 50ms SLA"
    assert first_chunk.timbre == VoiceTimbreStyle.JARVIS_BRITISH_BUTLER

    # 4. Spatial 3D Audio Soundstage Positioning
    soundstage = SpatialAudioSoundstage(SpatialSoundstageConfig(
        layout=MultiMonitorLayout.DUAL_HORIZONTAL,
        primary_width=1920,
        primary_height=1080,
        secondary_width=1920,
        secondary_height=1080,
    ))
    orient = soundstage.resolve_soundstage_position(
        bounding_box={"left": 100, "top": 100, "right": 900, "bottom": 800},
        window_title="VSCode Hardening Pass",
    )
    assert orient.coordinates.x != 0.0
    assert orient.pan_stereo != 0.0

    # 5. Telemetry Broadcast for CyberHUD SpatialAudioHUD
    telemetry = broadcast_spatial_audio_telemetry(include_frequency_bands=True)
    assert telemetry["dispatched"] is True
    assert telemetry["payload"]["timbre"] == "JARVIS_BRITISH_BUTLER"
    assert "frequencyBands" in telemetry["payload"]


def test_particle_orb_harmonic_displacement_reactivity():
    """Verifies frequency band extraction and harmonic displacement for Three.js ParticleOrb (AUDIO-05.2)."""
    telemetry = broadcast_spatial_audio_telemetry(include_frequency_bands=True)
    bands = telemetry["payload"]["frequencyBands"]

    assert "bass" in bands
    assert "mid" in bands
    assert "treble" in bands
    assert "overall" in bands

    # Harmonic values are normalized [0.0, 1.0]
    for key, val in bands.items():
        assert 0.0 <= val <= 1.0, f"Band {key} value {val} out of range [0, 1]"


def test_100_cycle_guardian_kill_switch_sla_under_neural_audio_load():
    """
    100-Cycle Guardian Kill Switch Emergency Halt Benchmark (AUDIO-05.3, Rule 3).
    SLA requirement: Max latency < 25.0ms under concurrent neural audio streaming load.
    """
    vad = StreamingVADFilter()
    whisper = StreamingWhisperEngine()
    tts = NeuralTTSEngine()
    soundstage = SpatialAudioSoundstage()

    sample_chunk = [0.2] * 512
    halt_latencies: list[float] = []

    for i in range(100):
        # 1. Warm up active neural audio pipeline
        vad.process_frame(sample_chunk)
        whisper.process_audio_chunk(sample_chunk)
        soundstage.resolve_soundstage_position(bounding_box={"left": 100, "top": 100, "right": 500, "bottom": 500})

        # 2. Benchmark emergency halt trigger latency
        t0 = time.perf_counter()
        guardian.trigger(f"Audio benchmark iteration {i}")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        halt_latencies.append(elapsed_ms)

        # 3. Assert fail-closed state
        assert guardian.is_halted is True
        # Whisper halts and purges buffer
        stopped_chunk = whisper.process_audio_chunk(sample_chunk)
        assert stopped_chunk.text == "[EMERGENCY_STOPPED]"
        assert len(whisper._sample_buffer) == 0

        # Neural TTS halts generator immediately
        tts_chunks = list(tts.synthesize_stream("Alert", severity=ReflexSeverity.CRITICAL))
        assert len(tts_chunks) == 0

        # Soundstage snaps to neutral center
        centered = soundstage.resolve_soundstage_position(bounding_box={"left": 100, "top": 100, "right": 500, "bottom": 500})
        assert centered.is_centered_fallback is True
        assert centered.pan_stereo == 0.0

        # 4. Resume for next iteration
        guardian.resume()

    mean_sla = sum(halt_latencies) / len(halt_latencies)
    max_sla = max(halt_latencies)
    p99_sla = float(np.percentile(halt_latencies, 99))

    print(f"\n[GUARDIAN 100-CYCLE AUDIO SLA BENCHMARK] Mean: {mean_sla:.3f}ms | P99: {p99_sla:.3f}ms | Max: {max_sla:.3f}ms")

    # Strict SLA Assertions (< 25.0ms SLA)
    assert max_sla < 25.0, f"Max Guardian halt latency {max_sla:.3f}ms exceeded 25.0ms hard SLA!"
    assert mean_sla < 5.0, f"Mean Guardian halt latency {mean_sla:.3f}ms exceeded 5.0ms nominal threshold!"
