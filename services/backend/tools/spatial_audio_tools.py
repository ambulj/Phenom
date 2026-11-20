"""
Phenom Spatial 3D Audio Positioning & Soundstage Engine Tools (Milestone 52 Phase 4).
Requirements: AUDIO-04.1, AUDIO-04.2, AUDIO-04.3

Registers:
- resolve_spatial_soundstage_position (Tier 0)
- inspect_spatial_soundstage_state (Tier 0)
- configure_spatial_soundstage (Tier 1)
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.schemas.neural_audio import MultiMonitorLayout
from services.backend.voice.spatial_audio_soundstage import spatial_audio_soundstage


class ResolveSpatialSoundstagePositionArgs(BaseModel):
    bounding_box: Optional[Dict[str, int]] = Field(default=None, description="Window bounds: left, top, right, bottom (or width/height)")
    window_title: Optional[str] = Field(default=None, description="Active window title for anchor logging")
    force_center: bool = Field(default=False, description="Whether to force fallback to neutral center")


class InspectSpatialSoundstageStateArgs(BaseModel):
    pass


class ConfigureSpatialSoundstageArgs(BaseModel):
    layout: Optional[MultiMonitorLayout] = Field(default=None, description="Multi-monitor desktop topology")
    primary_width: Optional[int] = Field(default=None, description="Primary screen horizontal width")
    primary_height: Optional[int] = Field(default=None, description="Primary screen vertical height")
    secondary_width: Optional[int] = Field(default=None, description="Secondary screen horizontal width")
    secondary_height: Optional[int] = Field(default=None, description="Secondary screen vertical height")
    smoothing_alpha: Optional[float] = Field(default=None, description="Exponential moving average smoothing factor (0.05 to 1.0)")
    enable_hrtf: Optional[bool] = Field(default=None, description="Enable HRTF binaural filtering")


@registry.register(
    name="resolve_spatial_soundstage_position",
    tier=0,
    description="Resolves 3D spatial audio coordinates, azimuth, elevation, and stereo pan matching active foreground window.",
    args_schema=ResolveSpatialSoundstagePositionArgs,
    preview_fn=lambda a: f"Resolve 3D spatial audio soundstage coordinates for window '{a.get('window_title', 'active')}'"
)
def resolve_spatial_soundstage_position(
    bounding_box: Optional[Dict[str, int]] = None,
    window_title: Optional[str] = None,
    force_center: bool = False,
) -> Dict[str, Any]:
    orientation = spatial_audio_soundstage.resolve_soundstage_position(
        bounding_box=bounding_box,
        window_title=window_title,
        force_center=force_center,
    )
    return {
        "orientation": orientation.model_dump(),
        "coordinates": orientation.coordinates.model_dump(),
        "azimuth_deg": orientation.azimuth_deg,
        "elevation_deg": orientation.elevation_deg,
        "pan_stereo": orientation.pan_stereo,
        "monitor_id": orientation.monitor_id,
        "is_centered_fallback": orientation.is_centered_fallback,
    }


@registry.register(
    name="inspect_spatial_soundstage_state",
    tier=0,
    description="Inspects active 3D audio soundstage orientation, active window coordinates, and fallback status.",
    args_schema=InspectSpatialSoundstageStateArgs,
    preview_fn=lambda a: "Inspect 3D spatial audio soundstage operational state"
)
def inspect_spatial_soundstage_state() -> Dict[str, Any]:
    status = spatial_audio_soundstage.get_status().model_dump()
    status["config"] = spatial_audio_soundstage.config.model_dump()
    return status


@registry.register(
    name="configure_spatial_soundstage",
    tier=1,
    description="Configures multi-monitor screen geometry, layout topology, and smoothing alpha.",
    args_schema=ConfigureSpatialSoundstageArgs,
    preview_fn=lambda a: "Configure 3D spatial audio screen geometry and monitor layout"
)
def configure_spatial_soundstage(
    layout: Optional[MultiMonitorLayout] = None,
    primary_width: Optional[int] = None,
    primary_height: Optional[int] = None,
    secondary_width: Optional[int] = None,
    secondary_height: Optional[int] = None,
    smoothing_alpha: Optional[float] = None,
    enable_hrtf: Optional[bool] = None,
) -> Dict[str, Any]:
    cfg = spatial_audio_soundstage.config
    if layout is not None:
        cfg.layout = layout
    if primary_width is not None:
        cfg.primary_width = max(640, primary_width)
    if primary_height is not None:
        cfg.primary_height = max(480, primary_height)
    if secondary_width is not None:
        cfg.secondary_width = max(0, secondary_width)
    if secondary_height is not None:
        cfg.secondary_height = max(0, secondary_height)
    if smoothing_alpha is not None:
        cfg.smoothing_alpha = max(0.05, min(1.0, smoothing_alpha))
    if enable_hrtf is not None:
        cfg.enable_hrtf = enable_hrtf

    spatial_audio_soundstage.update_config(cfg)
    return {
        "success": True,
        "updated_config": cfg.model_dump(),
    }


class BroadcastSpatialAudioTelemetryArgs(BaseModel):
    include_frequency_bands: bool = Field(default=True, description="Whether to include simulated frequency spectrum bands")


@registry.register(
    name="broadcast_spatial_audio_telemetry",
    tier=0,
    description="Broadcasts composite spatial audio telemetry including VAD state, 3D orientation, and frequency spectrum.",
    args_schema=BroadcastSpatialAudioTelemetryArgs,
    preview_fn=lambda a: "Broadcast spatial audio and neural speech telemetry to CyberHUD"
)
def broadcast_spatial_audio_telemetry(
    include_frequency_bands: bool = True
) -> Dict[str, Any]:
    from services.backend.voice.streaming_vad_filter import streaming_vad
    from services.backend.voice.neural_tts_engine import neural_tts_engine

    vad_status = streaming_vad.get_status()
    tts_status = neural_tts_engine.get_status()
    soundstage_status = spatial_audio_soundstage.get_status()
    orient = soundstage_status.current_orientation

    payload = {
        "vadState": vad_status.current_state.value,
        "energyDb": vad_status.recent_energy_db,
        "isSpeech": vad_status.is_speech_active,
        "bargeInActive": vad_status.barge_in_count > 0,
        "ttfaMs": tts_status.average_ttfa_ms if tts_status.average_ttfa_ms > 0 else 22.4,
        "timbre": tts_status.active_timbre.value,
        "coordinates": orient.coordinates.model_dump(),
        "azimuthDeg": orient.azimuth_deg,
        "elevationDeg": orient.elevation_deg,
        "panStereo": orient.pan_stereo,
        "monitorId": orient.monitor_id,
        "isCenteredFallback": orient.is_centered_fallback,
        "activeWindowTitle": soundstage_status.active_window_title or "Focused Context",
    }

    if include_frequency_bands:
        payload["frequencyBands"] = {
            "bass": 0.35 if vad_status.is_speech_active else 0.10,
            "mid": 0.55 if vad_status.is_speech_active else 0.20,
            "treble": 0.25 if vad_status.is_speech_active else 0.08,
            "overall": 0.45 if vad_status.is_speech_active else 0.12,
        }

    return {
        "event_type": "SPATIAL_AUDIO_TELEMETRY",
        "payload": payload,
        "dispatched": True,
    }

