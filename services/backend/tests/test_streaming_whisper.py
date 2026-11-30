"""
Unit tests for Local Streaming Whisper Transcription Pipeline (Milestone 52 Phase 2).
Requirements: AUDIO-02.1, AUDIO-02.2, AUDIO-02.3
"""

import time
import pytest
import numpy as np

from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry
from services.backend.schemas.neural_audio import (
    StreamingWhisperStatus,
    TranscriptionChunk,
    WhisperSlidingWindowConfig,
)
from services.backend.voice.streaming_whisper_engine import (
    StreamingWhisperEngine,
    streaming_whisper_engine,
)
from services.backend.tools.streaming_whisper_tools import (
    transcribe_audio_stream_chunk,
    inspect_streaming_whisper_status,
    configure_whisper_sliding_window,
)


@pytest.fixture(autouse=True)
def reset_engine_and_guardian():
    """Ensure engine and guardian state are cleanly reset for each test."""
    guardian.resume()
    streaming_whisper_engine.reset_buffer()
    streaming_whisper_engine._is_running = True
    yield
    guardian.resume()
    streaming_whisper_engine.reset_buffer()


def test_whisper_schema_validation():
    """Validates Pydantic schemas for transcription chunks and sliding window configs."""
    cfg = WhisperSlidingWindowConfig(
        window_size_ms=1200.0,
        hop_size_ms=300.0,
        min_confidence=0.50,
        hallucination_ngram_repeat_threshold=3,
        offline_only=True,
    )
    assert cfg.window_size_ms == 1200.0
    assert cfg.offline_only is True

    chunk = TranscriptionChunk(
        sequence_number=1,
        text="Jarvis online",
        is_final=False,
        confidence=0.92,
        start_offset_ms=0.0,
        end_offset_ms=250.0,
        latency_ms=18.5,
    )
    assert chunk.text == "Jarvis online"
    assert chunk.latency_ms < 100.0

    status = StreamingWhisperStatus(
        is_running=True,
        total_chunks_processed=5,
        average_chunk_latency_ms=12.4,
        hallucinations_suppressed=1,
        is_offline_guaranteed=True,
    )
    assert status.is_offline_guaranteed is True


def test_chunked_sliding_window_latency_sla():
    """Verifies chunked transcription latency is strictly < 100ms (AUDIO-02.1)."""
    engine = StreamingWhisperEngine()
    sample_rate = 16000
    chunk_samples = int(sample_rate * 0.1)  # 100ms of audio (1600 samples)

    # Generate synthetic speech audio tone
    t = np.linspace(0, 0.1, chunk_samples, endpoint=False)
    tone = (0.25 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)

    t0 = time.perf_counter()
    chunk = engine.process_audio_chunk(samples=tone.tolist(), is_final=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Strict SLA assertions
    assert elapsed_ms < 100.0, f"Chunk processing latency {elapsed_ms:.2f}ms exceeded 100ms SLA"
    assert chunk.latency_ms < 100.0
    assert chunk.sequence_number == 1
    assert chunk.text != ""
    assert chunk.confidence > 0.40


def test_hallucination_and_repetition_suppression():
    """Verifies suppression of degenerative loops and subtitle hallucinations (AUDIO-02.3)."""
    engine = StreamingWhisperEngine()

    # 1. Test subtitle artifacts
    assert engine.detect_hallucination("[Music]")[0] is True
    assert engine.detect_hallucination("[Applause]")[0] is True
    assert engine.detect_hallucination("(silence)")[0] is True
    assert engine.detect_hallucination("Subtitles by Community")[0] is True

    # 2. Test repeated 1-grams (e.g. "test test test")
    is_hallucination, cleaned = engine.detect_hallucination("test test test test")
    assert is_hallucination is True
    assert cleaned == ""

    # 3. Test repeated 2-grams (e.g. "thank you thank you thank you")
    is_hallucination, cleaned = engine.detect_hallucination("thank you thank you thank you")
    assert is_hallucination is True
    assert cleaned == ""

    # 4. Test normal legitimate speech is preserved
    is_hallucination, cleaned = engine.detect_hallucination("Phenom run diagnostics and report system status")
    assert is_hallucination is False
    assert "diagnostics" in cleaned


def test_100_percent_offline_local_privacy_guarantee():
    """Strict Rule 4 / Rule 11 verification: 100% offline local transcription (AUDIO-02.2)."""
    engine = StreamingWhisperEngine()
    assert engine.is_offline() is True
    assert engine.config.offline_only is True

    status = engine.get_status()
    assert status.is_offline_guaranteed is True


def test_guardian_kill_switch_emergency_halt():
    """Verifies that triggering the Guardian instantly halts transcription and flushes buffers."""
    engine = StreamingWhisperEngine()
    engine.process_audio_chunk(samples=[0.1] * 500)
    assert len(engine._sample_buffer) > 0

    # Trigger emergency kill switch
    guardian.trigger("Emergency user override test")

    # Ingest audio under kill switch
    chunk = engine.process_audio_chunk(samples=[0.2] * 500)
    assert chunk.text == "[EMERGENCY_STOPPED]"
    assert chunk.is_final is True
    assert len(engine._sample_buffer) == 0  # Buffer zeroized in RAM
    assert engine._is_running is False


def test_registered_streaming_whisper_tools():
    """Verifies tool registration, tier classifications, and safety execution."""
    t_transcribe = registry.get("transcribe_audio_stream_chunk")
    assert t_transcribe is not None
    assert t_transcribe.tier == 0

    t_inspect = registry.get("inspect_streaming_whisper_status")
    assert t_inspect is not None
    assert t_inspect.tier == 0

    t_config = registry.get("configure_whisper_sliding_window")
    assert t_config is not None
    assert t_config.tier == 1

    # Execute transcribe tool
    res = transcribe_audio_stream_chunk(samples=[0.15] * 512, is_final=False)
    assert "chunk" in res
    assert "text" in res
    assert res["latency_ms"] < 100.0

    # Execute inspect tool
    status_res = inspect_streaming_whisper_status()
    assert status_res["offline_only_enforced"] is True
    assert "total_chunks_processed" in status_res

    # Execute configure tool
    cfg_res = configure_whisper_sliding_window(window_size_ms=1500.0, min_confidence=0.55)
    assert cfg_res["success"] is True
    assert cfg_res["updated_config"]["window_size_ms"] == 1500.0
    assert cfg_res["updated_config"]["min_confidence"] == 0.55
