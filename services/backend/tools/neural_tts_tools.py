"""
Phenom Zero-Shot Offline Neural Voice Cloning & Style Transfer Tools (Milestone 52 Phase 3).
Requirements: AUDIO-03.1, AUDIO-03.2, AUDIO-03.3

Registers:
- synthesize_neural_speech_stream (Tier 0)
- inspect_neural_tts_profile (Tier 0)
- configure_voice_prosody (Tier 1)
"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.neural_audio import ProsodyModulationConfig, VoiceTimbreStyle
from services.backend.schemas.reflex_events import ReflexSeverity
from services.backend.voice.neural_tts_engine import neural_tts_engine


class SynthesizeNeuralSpeechStreamArgs(BaseModel):
    text: str = Field(description="Utterance text to synthesize")
    severity: Optional[str] = Field(default=None, description="Reflex severity for dynamic emotion/prosody")


class InspectNeuralTTSProfileArgs(BaseModel):
    pass


class ConfigureVoiceProsodyArgs(BaseModel):
    timbre: Optional[VoiceTimbreStyle] = Field(default=None, description="Voice timbre style")
    pitch_scale: Optional[float] = Field(default=None, description="Fundamental pitch multiplier (0.5 to 2.0)")
    tempo_scale: Optional[float] = Field(default=None, description="Speaking rate multiplier (0.5 to 2.0)")
    warmth: Optional[float] = Field(default=None, description="Acoustic warmth factor (0.0 to 1.0)")
    urgency: Optional[float] = Field(default=None, description="Acoustic urgency factor (0.0 to 1.0)")


@registry.register(
    name="synthesize_neural_speech_stream",
    tier=0,
    description="Synthesizes text into streaming neural audio chunks with sub-50ms TTFA using Jarvis British butler timbre.",
    args_schema=SynthesizeNeuralSpeechStreamArgs,
    preview_fn=lambda a: f"Synthesize speech stream offline: '{a.get('text', '')[:30]}...'"
)
def synthesize_neural_speech_stream(
    text: str,
    severity: Optional[str] = None,
) -> Dict[str, Any]:
    ref_sev = None
    if severity:
        try:
            ref_sev = ReflexSeverity(severity.upper())
        except ValueError:
            ref_sev = None

    chunks = list(neural_tts_engine.synthesize_stream(text=text, severity=ref_sev))
    first_chunk = chunks[0] if chunks else None
    ttfa = first_chunk.ttfa_ms if first_chunk else 0.0

    return {
        "text": text,
        "chunks_count": len(chunks),
        "ttfa_ms": ttfa,
        "is_under_50ms_sla": ttfa < 50.0,
        "timbre": neural_tts_engine.config.timbre.value,
        "total_samples": sum(c.samples_count for c in chunks),
        "total_duration_ms": sum(c.duration_ms for c in chunks),
    }


@registry.register(
    name="inspect_neural_tts_profile",
    tier=0,
    description="Inspects active neural voice cloning timbre, prosody modulation settings, and TTFA telemetry.",
    args_schema=InspectNeuralTTSProfileArgs,
    preview_fn=lambda a: "Inspect neural speech synthesis profile and telemetry"
)
def inspect_neural_tts_profile() -> Dict[str, Any]:
    status = neural_tts_engine.get_status().model_dump()
    status["prosody_config"] = neural_tts_engine.config.model_dump()
    return status


@registry.register(
    name="configure_voice_prosody",
    tier=1,
    description="Configures neural voice timbre, fundamental pitch, speaking tempo, and warmth.",
    args_schema=ConfigureVoiceProsodyArgs,
    preview_fn=lambda a: "Configure neural voice timbre and prosody modulation"
)
def configure_voice_prosody(
    timbre: Optional[VoiceTimbreStyle] = None,
    pitch_scale: Optional[float] = None,
    tempo_scale: Optional[float] = None,
    warmth: Optional[float] = None,
    urgency: Optional[float] = None,
) -> Dict[str, Any]:
    cfg = neural_tts_engine.config
    if timbre is not None:
        cfg.timbre = timbre
    if pitch_scale is not None:
        cfg.pitch_scale = max(0.5, min(2.0, pitch_scale))
    if tempo_scale is not None:
        cfg.tempo_scale = max(0.5, min(2.0, tempo_scale))
    if warmth is not None:
        cfg.warmth = max(0.0, min(1.0, warmth))
    if urgency is not None:
        cfg.urgency = max(0.0, min(1.0, urgency))

    neural_tts_engine.update_config(cfg)
    return {
        "success": True,
        "updated_prosody": cfg.model_dump(),
    }
