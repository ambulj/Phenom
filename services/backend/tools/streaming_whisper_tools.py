"""
Phenom Local Streaming Whisper Transcription Tools (Milestone 52 Phase 2).
Requirements: AUDIO-02.1, AUDIO-02.2, AUDIO-02.3

Registers:
- transcribe_audio_stream_chunk (Tier 0)
- inspect_streaming_whisper_status (Tier 0)
- configure_whisper_sliding_window (Tier 1)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.neural_audio import WhisperSlidingWindowConfig
from services.backend.voice.streaming_whisper_engine import streaming_whisper_engine


class TranscribeAudioStreamChunkArgs(BaseModel):
    samples: List[float] = Field(description="PCM audio samples in range [-1.0, 1.0]")
    is_final: bool = Field(default=False, description="Whether this marks the end of utterance")


class InspectStreamingWhisperStatusArgs(BaseModel):
    pass


class ConfigureWhisperSlidingWindowArgs(BaseModel):
    window_size_ms: Optional[float] = Field(default=None, description="Sliding window size in ms")
    hop_size_ms: Optional[float] = Field(default=None, description="Sliding window hop size in ms")
    min_confidence: Optional[float] = Field(default=None, description="Minimum confidence threshold")
    hallucination_ngram_repeat_threshold: Optional[int] = Field(default=None, description="Max allowed n-gram repetitions")
    compression_ratio_threshold: Optional[float] = Field(default=None, description="Gzip compression ratio threshold")


@registry.register(
    name="transcribe_audio_stream_chunk",
    tier=0,
    description="Transcribes a 16kHz PCM audio chunk using local offline sliding-window Whisper (<100ms latency).",
    args_schema=TranscribeAudioStreamChunkArgs,
    preview_fn=lambda a: f"Transcribe streaming chunk of {len(a.get('samples', []))} audio samples offline"
)
def transcribe_audio_stream_chunk(
    samples: List[float],
    is_final: bool = False,
) -> Dict[str, Any]:
    chunk = streaming_whisper_engine.process_audio_chunk(samples=samples, is_final=is_final)
    return {
        "chunk": chunk.model_dump(),
        "text": chunk.text,
        "is_final": chunk.is_final,
        "confidence": chunk.confidence,
        "latency_ms": chunk.latency_ms,
        "is_hallucination": chunk.is_hallucination,
    }


@registry.register(
    name="inspect_streaming_whisper_status",
    tier=0,
    description="Inspects real-time sliding-window Whisper telemetry, offline verification, and buffer stats.",
    args_schema=InspectStreamingWhisperStatusArgs,
    preview_fn=lambda a: "Inspect local streaming Whisper engine operational telemetry"
)
def inspect_streaming_whisper_status() -> Dict[str, Any]:
    status = streaming_whisper_engine.get_status().model_dump()
    status["offline_only_enforced"] = streaming_whisper_engine.is_offline()
    return status


@registry.register(
    name="configure_whisper_sliding_window",
    tier=1,
    description="Configures sliding window duration, hop size, and hallucination suppression thresholds.",
    args_schema=ConfigureWhisperSlidingWindowArgs,
    preview_fn=lambda a: "Configure local streaming Whisper sliding-window parameters"
)
def configure_whisper_sliding_window(
    window_size_ms: Optional[float] = None,
    hop_size_ms: Optional[float] = None,
    min_confidence: Optional[float] = None,
    hallucination_ngram_repeat_threshold: Optional[int] = None,
    compression_ratio_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    cfg = streaming_whisper_engine.config
    if window_size_ms is not None:
        cfg.window_size_ms = max(200.0, min(5000.0, window_size_ms))
    if hop_size_ms is not None:
        cfg.hop_size_ms = max(50.0, min(1000.0, hop_size_ms))
    if min_confidence is not None:
        cfg.min_confidence = max(0.0, min(1.0, min_confidence))
    if hallucination_ngram_repeat_threshold is not None:
        cfg.hallucination_ngram_repeat_threshold = max(2, min(10, hallucination_ngram_repeat_threshold))
    if compression_ratio_threshold is not None:
        cfg.compression_ratio_threshold = max(1.0, min(5.0, compression_ratio_threshold))

    streaming_whisper_engine.update_config(cfg)
    return {
        "success": True,
        "updated_config": cfg.model_dump(),
    }
