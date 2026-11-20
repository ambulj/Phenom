"""
Phenom Zero-Latency Streaming VAD & Acoustic Noise Suppression Tools (Milestone 52 Phase 1).

Registers:
- inspect_acoustic_stream_state (Tier 0)
- process_audio_stream_frame (Tier 0)
- configure_streaming_vad (Tier 1)
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.voice.streaming_vad_filter import streaming_vad
from services.backend.schemas.neural_audio import NoiseGateConfig


class InspectAcousticStreamStateArgs(BaseModel):
    include_profile: bool = Field(default=True, description="Whether to include ambient noise profile")


class ProcessAudioStreamFrameArgs(BaseModel):
    samples: List[float] = Field(description="PCM audio samples in range [-1.0, 1.0]")
    is_audio_playing: bool = Field(default=False, description="Whether speech playback is active")


class ConfigureStreamingVADArgs(BaseModel):
    threshold_db: Optional[float] = Field(default=None, description="Energy threshold dB")
    attack_ms: Optional[float] = Field(default=None, description="Attack time in ms")
    release_ms: Optional[float] = Field(default=None, description="Release time in ms")
    hold_ms: Optional[float] = Field(default=None, description="Hold duration in ms")
    spectral_subtraction_gain: Optional[float] = Field(default=None, description="Spectral noise reduction gain")


@registry.register(
    name="inspect_acoustic_stream_state",
    tier=0,
    description="Inspects active VAD state, speech energy, ambient noise floor, and processing latency.",
    args_schema=InspectAcousticStreamStateArgs,
    preview_fn=lambda a: "Inspect active streaming VAD and acoustic noise filter telemetry"
)
def inspect_acoustic_stream_state(include_profile: bool = True) -> Dict[str, Any]:
    status = streaming_vad.get_status().model_dump()
    if include_profile:
        status["acoustic_profile"] = streaming_vad.get_acoustic_profile().model_dump()
    return status


@registry.register(
    name="process_audio_stream_frame",
    tier=0,
    description="Processes a raw audio sample chunk, calculates RMS energy, applies noise gate, and checks barge-in.",
    args_schema=ProcessAudioStreamFrameArgs,
    preview_fn=lambda a: f"Process {len(a.get('samples', []))} audio samples through streaming VAD filter"
)
def process_audio_stream_frame(
    samples: List[float],
    is_audio_playing: bool = False
) -> Dict[str, Any]:
    frame, gated, barge_in = streaming_vad.process_frame(
        samples=samples,
        is_audio_playing=is_audio_playing,
    )
    return {
        "frame": frame.model_dump(),
        "is_speech": frame.is_speech,
        "energy_db": frame.energy_db,
        "barge_in_triggered": barge_in is not None,
        "barge_in": barge_in.model_dump() if barge_in else None,
    }


@registry.register(
    name="configure_streaming_vad",
    tier=1,
    description="Configures dynamic acoustic noise gate threshold, attack, release, and hold parameters.",
    args_schema=ConfigureStreamingVADArgs,
    preview_fn=lambda a: "Configure streaming VAD threshold and noise gate parameters"
)
def configure_streaming_vad(
    threshold_db: Optional[float] = None,
    attack_ms: Optional[float] = None,
    release_ms: Optional[float] = None,
    hold_ms: Optional[float] = None,
    spectral_subtraction_gain: Optional[float] = None,
) -> Dict[str, Any]:
    cfg = streaming_vad.config
    if threshold_db is not None:
        cfg.threshold_db = threshold_db
    if attack_ms is not None:
        cfg.attack_ms = max(1.0, attack_ms)
    if release_ms is not None:
        cfg.release_ms = max(10.0, release_ms)
    if hold_ms is not None:
        cfg.hold_ms = max(10.0, hold_ms)
    if spectral_subtraction_gain is not None:
        cfg.spectral_subtraction_gain = min(1.0, max(0.0, spectral_subtraction_gain))

    return {
        "success": True,
        "updated_config": cfg.model_dump(),
    }
