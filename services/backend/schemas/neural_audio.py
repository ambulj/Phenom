"""Pydantic schemas for Sovereign Embedded Local Speech & Neural Audio Engine (Milestone 52).

Models:
- VADState and AudioFrame for streaming audio chunks and activity detection.
- NoiseGateConfig and AcousticProfile for acoustic noise suppression.
- BargeInEvent for instantaneous playback mute and human takeover.
- StreamingVADStatus for real-time telemetry.
"""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class VADState(str, Enum):
    """Categorical states of voice activity detection."""
    SILENCE = "SILENCE"
    SPEECH_ONSET = "SPEECH_ONSET"
    ACTIVE_SPEECH = "ACTIVE_SPEECH"
    SPEECH_OFFSET = "SPEECH_OFFSET"


class AudioFrame(BaseModel):
    """Normalized audio frame descriptor for streaming pipelines."""
    frame_id: str = Field(default_factory=lambda: f"frm_{uuid.uuid4().hex[:8]}")
    sample_rate: int = Field(default=16000, description="Sampling rate in Hz")
    samples_count: int = Field(default=512, description="Number of PCM samples in frame")
    energy_rms: float = Field(default=0.0, ge=0.0, description="Root Mean Square audio energy")
    energy_db: float = Field(default=-60.0, description="Decibel full scale energy level")
    vad_state: VADState = Field(default=VADState.SILENCE)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    is_speech: bool = False
    timestamp: float = Field(default_factory=time.time)


class NoiseGateConfig(BaseModel):
    """Configuration parameters for dynamic acoustic noise suppression."""
    threshold_db: float = Field(default=-42.0, description="Energy threshold below which noise is gated")
    attack_ms: float = Field(default=5.0, ge=1.0, le=50.0, description="Attack time before opening gate")
    release_ms: float = Field(default=50.0, ge=10.0, le=500.0, description="Release time before closing gate")
    hold_ms: float = Field(default=100.0, ge=10.0, le=500.0, description="Hold duration in speech state")
    spectral_subtraction_gain: float = Field(default=0.85, ge=0.0, le=1.0, description="Noise attenuation factor")


class AcousticProfile(BaseModel):
    """Live ambient noise floor and signal-to-noise ratio estimate."""
    ambient_noise_floor_db: float = Field(default=-55.0, description="Measured ambient noise floor in dB")
    snr_estimate_db: float = Field(default=20.0, description="Estimated Signal-to-Noise Ratio")
    peak_energy_db: float = Field(default=-15.0, description="Observed peak speech energy")
    is_calibrated: bool = True
    calibration_timestamp: float = Field(default_factory=time.time)


class BargeInEvent(BaseModel):
    """Trigger emitted when operator speech interrupts ongoing audio playback."""
    barge_in_id: str = Field(default_factory=lambda: f"barge_{uuid.uuid4().hex[:8]}")
    detected_at: float = Field(default_factory=time.time)
    attenuation_factor: float = Field(default=0.0, description="0.0 = hard mute, 0.1 = soft ducking")
    interrupted_stream_id: Optional[str] = None
    reaction_latency_ms: float = Field(default=0.0, description="Measured latency from onset to mute")


class StreamingVADStatus(BaseModel):
    """Operational telemetry for the streaming VAD filter."""
    current_state: VADState = VADState.SILENCE
    is_speech_active: bool = False
    recent_energy_db: float = -60.0
    speech_duration_ms: float = 0.0
    silence_duration_ms: float = 0.0
    total_frames_processed: int = 0
    barge_in_count: int = 0
    average_process_latency_ms: float = 0.0


class TranscriptionChunk(BaseModel):
    """Streaming transcript segment emitted during sliding-window speech recognition."""
    chunk_id: str = Field(default_factory=lambda: f"chunk_{uuid.uuid4().hex[:8]}")
    sequence_number: int = Field(default=0, ge=0)
    text: str = Field(default="", description="Transcribed speech text")
    is_final: bool = Field(default=False, description="True if end of utterance reached")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score")
    start_offset_ms: float = Field(default=0.0, ge=0.0)
    end_offset_ms: float = Field(default=0.0, ge=0.0)
    latency_ms: float = Field(default=0.0, ge=0.0, description="Processing latency in ms (<100ms)")
    is_hallucination: bool = Field(default=False, description="True if repetitive loop suppressed")
    language: str = Field(default="en")
    tokens: List[str] = Field(default_factory=list)
    timestamp: float = Field(default_factory=time.time)


class WhisperSlidingWindowConfig(BaseModel):
    """Configuration for chunked sliding-window offline speech recognition."""
    window_size_ms: float = Field(default=1000.0, ge=200.0, le=5000.0, description="Sliding window duration")
    hop_size_ms: float = Field(default=250.0, ge=50.0, le=1000.0, description="Window hop stride")
    sample_rate: int = Field(default=16000, description="Required sample rate in Hz")
    min_confidence: float = Field(default=0.40, ge=0.0, le=1.0)
    hallucination_ngram_repeat_threshold: int = Field(default=3, ge=2, le=10, description="Max allowed n-gram repetitions")
    compression_ratio_threshold: float = Field(default=2.4, ge=1.0, le=5.0, description="Gzip compression ratio threshold")
    no_speech_prob_threshold: float = Field(default=0.6, ge=0.0, le=1.0)
    offline_only: bool = Field(default=True, description="Strict Rule 4 privacy enforcement (zero network calls)")


class StreamingWhisperStatus(BaseModel):
    """Operational status and telemetry for the streaming Whisper engine."""
    is_running: bool = True
    total_chunks_processed: int = 0
    average_chunk_latency_ms: float = 0.0
    hallucinations_suppressed: int = 0
    active_window_samples: int = 0
    last_transcript: str = ""
    is_offline_guaranteed: bool = True


class VoiceTimbreStyle(str, Enum):
    """Acoustic persona timbres for zero-shot neural voice cloning."""
    JARVIS_BRITISH_BUTLER = "JARVIS_BRITISH_BUTLER"
    TACTICAL_EXECUTIVE = "TACTICAL_EXECUTIVE"
    CALM_CONCISE = "CALM_CONCISE"


class ProsodyModulationConfig(BaseModel):
    """Dynamic emotion and prosody adjustments matching reflex severity."""
    timbre: VoiceTimbreStyle = Field(default=VoiceTimbreStyle.JARVIS_BRITISH_BUTLER)
    pitch_scale: float = Field(default=1.0, ge=0.5, le=2.0, description="Fundamental frequency multiplier")
    tempo_scale: float = Field(default=1.0, ge=0.5, le=2.0, description="Speaking rate multiplier")
    warmth: float = Field(default=0.85, ge=0.0, le=1.0, description="Harmonic depth / butler warmth")
    urgency: float = Field(default=0.0, ge=0.0, le=1.0, description="Acoustic tension for critical alerts")
    accent: str = Field(default="en-GB", description="British accent code")


class SynthesizedAudioStreamChunk(BaseModel):
    """Streaming audio chunk emitted during neural voice synthesis."""
    chunk_index: int = Field(default=0, ge=0)
    samples: List[float] = Field(default_factory=list, description="PCM float32 samples [-1.0, 1.0]")
    samples_count: int = Field(default=0, ge=0)
    sample_rate: int = Field(default=24000, description="Sample rate in Hz (24kHz studio)")
    duration_ms: float = Field(default=0.0, ge=0.0)
    ttfa_ms: float = Field(default=0.0, ge=0.0, description="Time to first audio in ms (<50ms)")
    is_first_chunk: bool = False
    is_last_chunk: bool = False
    timbre: VoiceTimbreStyle = VoiceTimbreStyle.JARVIS_BRITISH_BUTLER
    timestamp: float = Field(default_factory=time.time)


class NeuralTTSStatus(BaseModel):
    """Operational telemetry for the neural speech synthesizer."""
    is_active: bool = True
    active_timbre: VoiceTimbreStyle = VoiceTimbreStyle.JARVIS_BRITISH_BUTLER
    average_ttfa_ms: float = 0.0
    total_chunks_streamed: int = 0
    total_utterances_synthesized: int = 0
    is_offline_guaranteed: bool = True


class MultiMonitorLayout(str, Enum):
    """Multi-monitor desktop display topology."""
    SINGLE = "SINGLE"
    DUAL_HORIZONTAL = "DUAL_HORIZONTAL"
    DUAL_VERTICAL = "DUAL_VERTICAL"
    TRIPLE_HORIZONTAL = "TRIPLE_HORIZONTAL"


class SpatialCoordinates3D(BaseModel):
    """Normalized 3D coordinates relative to listener origin (0, 0, 0)."""
    x: float = Field(default=0.0, ge=-2.0, le=2.0, description="Lateral position: -1.0 (left) to 1.0 (right)")
    y: float = Field(default=0.0, ge=-2.0, le=2.0, description="Vertical position: -1.0 (bottom) to 1.0 (top)")
    z: float = Field(default=1.0, ge=0.1, le=5.0, description="Depth / forward distance from listener")


class SpatialSoundstageOrientation(BaseModel):
    """Calculated 3D audio soundstage orientation and HRTF parameters."""
    coordinates: SpatialCoordinates3D = Field(default_factory=SpatialCoordinates3D)
    azimuth_deg: float = Field(default=0.0, ge=-180.0, le=180.0, description="Azimuth angle in degrees (-90 left, +90 right)")
    elevation_deg: float = Field(default=0.0, ge=-90.0, le=90.0, description="Elevation angle in degrees (-45 down, +45 up)")
    distance: float = Field(default=1.0, ge=0.1, le=5.0, description="Euclidean distance from listener")
    pan_stereo: float = Field(default=0.0, ge=-1.0, le=1.0, description="Normalized stereo pan: -1.0 (left) to +1.0 (right)")
    hrtf_filtering_enabled: bool = True
    monitor_id: int = Field(default=0, ge=0, description="Display monitor index")
    is_centered_fallback: bool = False
    timestamp: float = Field(default_factory=time.time)


class SpatialSoundstageConfig(BaseModel):
    """Configuration for desktop multi-monitor spatial audio soundstage."""
    layout: MultiMonitorLayout = Field(default=MultiMonitorLayout.DUAL_HORIZONTAL)
    primary_width: int = Field(default=1920, ge=640)
    primary_height: int = Field(default=1080, ge=480)
    secondary_width: int = Field(default=1920, ge=0)
    secondary_height: int = Field(default=1080, ge=0)
    listener_distance_meters: float = Field(default=0.75, ge=0.2, le=3.0, description="Nominal distance from listener to screen")
    smoothing_alpha: float = Field(default=0.30, ge=0.05, le=1.0, description="Exponential moving average interpolation factor")
    enable_hrtf: bool = Field(default=True, description="Enable Head-Related Transfer Function simulation")


class SpatialSoundstageStatus(BaseModel):
    """Operational telemetry for the spatial audio soundstage engine."""
    is_active: bool = True
    current_orientation: SpatialSoundstageOrientation = Field(default_factory=SpatialSoundstageOrientation)
    is_fallback_active: bool = False
    active_window_title: Optional[str] = None
    target_monitor_id: int = 0
    total_repositions: int = 0



