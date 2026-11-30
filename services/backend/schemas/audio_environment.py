"""
Pydantic Schemas for Phenom Audio Environment & Acoustic Context Engine (Milestone 58.0).
Defines strongly-typed models for:
- System audio input and output endpoints (microphones, speakers)
- Active process audio sessions and volume states
- Teleconference and active call state tracking (Teams, Zoom, Discord, Meet)
- In-memory volatile acoustic scene classification and interruption risk scoring
- Dynamic audio ducking and volume adjustment requests
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class AudioEndpointType(str, Enum):
    """Audio hardware device direction."""
    INPUT = "INPUT"    # Microphones, Line-in
    OUTPUT = "OUTPUT"  # Speakers, Headphones


class AudioEndpointInfo(BaseModel):
    """Information regarding a physical or virtual audio endpoint."""
    device_id: int = Field(description="System device index")
    name: str = Field(description="Friendly device name")
    endpoint_type: AudioEndpointType = Field(description="Input or Output")
    channels: int = Field(default=2, description="Channel count")
    default_sample_rate: float = Field(default=44100.0, description="Native sampling rate in Hz")
    is_default: bool = Field(default=False, description="Whether this is the OS default endpoint")
    volume_level: float = Field(default=1.0, ge=0.0, le=1.0, description="Volume level from 0.0 to 1.0")
    is_muted: bool = Field(default=False, description="Whether device is muted")


class AudioEndpointsResult(BaseModel):
    """Collection of discovered audio endpoints."""
    input_endpoints: List[AudioEndpointInfo] = Field(default_factory=list, description="Available microphones/inputs")
    output_endpoints: List[AudioEndpointInfo] = Field(default_factory=list, description="Available speakers/outputs")
    default_input: Optional[AudioEndpointInfo] = Field(default=None, description="Default system recording device")
    default_output: Optional[AudioEndpointInfo] = Field(default=None, description="Default system playback device")
    total_devices: int = Field(default=0, description="Total enumerated endpoints")


class AudioSessionInfo(BaseModel):
    """Information about an application's active Windows audio session."""
    session_id: str = Field(description="Unique session identifier")
    process_name: str = Field(description="Process name (e.g. 'spotify.exe', 'chrome.exe')")
    process_id: int = Field(default=0, description="Operating system PID")
    display_name: str = Field(description="Session display name or window title")
    volume_level: float = Field(default=1.0, ge=0.0, le=1.0, description="Application volume [0.0 - 1.0]")
    is_muted: bool = Field(default=False, description="Whether the session is muted")
    is_active: bool = Field(default=True, description="Whether the session is actively playing or recording audio")


class AudioSessionsResult(BaseModel):
    """Collection of active application audio sessions."""
    sessions: List[AudioSessionInfo] = Field(default_factory=list, description="Active application audio sessions")
    total_count: int = Field(default=0, description="Total active sessions")
    active_playback_count: int = Field(default=0, description="Count of applications actively emitting audio")


class CallState(str, Enum):
    """Teleconference meeting state."""
    IDLE = "IDLE"                      # No active call detected
    IN_CALL = "IN_CALL"                # User in an active meeting / teleconference
    MUTED_IN_CALL = "MUTED_IN_CALL"    # User in call with microphone muted


class TeleconferenceStatus(BaseModel):
    """Active teleconference communication status."""
    is_in_call: bool = Field(default=False, description="Whether an active call is underway")
    call_state: CallState = Field(default=CallState.IDLE, description="Current call state")
    app_name: Optional[str] = Field(default=None, description="Application hosting call (e.g. 'Teams', 'Zoom')")
    meeting_title: Optional[str] = Field(default=None, description="Sanitized meeting title or window name")
    mic_active: bool = Field(default=False, description="Whether microphone is currently capturing")
    duration_seconds: float = Field(default=0.0, description="Elapsed meeting duration in seconds")
    interruption_safe: bool = Field(default=True, description="Whether assistant voice is safe to speak")


class AcousticScene(str, Enum):
    """Classified acoustic environment scene."""
    SPEECH = "SPEECH"                          # Active human conversation / speech
    MUSIC = "MUSIC"                            # Background music or media playback
    NOTIFICATION = "NOTIFICATION"              # System notification chime / alert
    SILENCE_QUIET = "SILENCE_QUIET"            # Quiet ambient room environment
    NOISY_BACKGROUND = "NOISY_BACKGROUND"      # High background ambient noise / typing


class AcousticEnvironmentSnapshot(BaseModel):
    """Volatile in-memory acoustic perception snapshot."""
    scene: AcousticScene = Field(default=AcousticScene.SILENCE_QUIET, description="Classified scene")
    interruption_risk_score: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Probability that speaking now disrupts user (0.0 = safe, 1.0 = highly disruptive)"
    )
    rms_energy: float = Field(default=0.0, description="Root-mean-square audio energy level")
    zero_crossing_rate: float = Field(default=0.0, description="Zero-crossing rate frequency metric")
    spectral_centroid_hz: float = Field(default=0.0, description="Spectral brightness centroid in Hz")
    timestamp_iso: str = Field(description="Capture timestamp")


class AudioDuckingRequest(BaseModel):
    """Request to attenuate background audio during assistant speech."""
    target_attenuation: float = Field(default=0.20, ge=0.0, le=1.0, description="Volume multiplier [0.0 - 1.0]")
    ramp_ms: int = Field(default=100, ge=10, le=1000, description="Fade duration in milliseconds")
    reason: str = Field(default="Assistant voice output", description="Rationale for ducking")


class AudioDuckingResult(BaseModel):
    """Result of audio ducking or unducking action."""
    success: bool = Field(description="Whether ducking was applied")
    current_attenuation: float = Field(description="Resulting volume multiplier")
    is_ducked: bool = Field(description="Whether attenuation is active")
    affected_sessions: int = Field(default=0, description="Number of sessions ducked")
    execution_duration_ms: float = Field(default=0.0, description="Operation latency")


class VolumeAdjustRequest(BaseModel):
    """Request to adjust volume or toggle mute on an application or endpoint."""
    target_name: str = Field(description="Application process name (e.g. 'spotify.exe') or endpoint name")
    target_volume: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Desired volume [0.0 - 1.0]")
    toggle_mute: Optional[bool] = Field(default=None, description="Set mute status if specified")
    reason: str = Field(default="User volume control", description="Rationale for adjustment")


class VolumeAdjustResult(BaseModel):
    """Result of volume adjustment."""
    success: bool = Field(description="Whether adjustment succeeded")
    target_name: str = Field(description="Target application or endpoint")
    previous_volume: float = Field(description="Volume level prior to change")
    current_volume: float = Field(description="New volume level")
    is_muted: bool = Field(description="Resulting mute status")
    execution_duration_ms: float = Field(default=0.0, description="Operation latency")
