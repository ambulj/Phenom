"""
voice_schemas.py
Pydantic schemas for Phenom Local Voice Cloning & Dynamic Emotion Prosody Weaver (Milestone 64).
"""

from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class EmotionState(str, Enum):
    """Categorical emotional and conversational demeanor profiles."""
    WITTY_JARVIS = "witty_jarvis"
    URGENT_CRITICAL = "urgent_critical"
    CALM_REASSURING = "calm_reassuring"
    EXCITED_TRIUMPH = "excited_triumph"
    CONCISE_FOCUSED = "concise_focused"
    WHISPER_STEALTH = "whisper_stealth"


class AcousticFeatures(BaseModel):
    """Acoustic feature representation extracted from local voice reference."""
    fundamental_freq_hz: float = Field(ge=50.0, le=600.0, description="Estimated F0 fundamental pitch")
    spectral_centroid_hz: float = Field(ge=0.0, description="Center of mass of frequency spectrum")
    spectral_rolloff_hz: float = Field(ge=0.0, description="Frequency below which 85% of energy lies")
    energy_rms: float = Field(ge=0.0, description="Root mean square energy")
    formant_ratios: List[float] = Field(default_factory=list, description="Ratios of F1, F2, F3 formant peaks")
    mfcc_bands: List[float] = Field(default_factory=list, description="Acoustic cepstral band energies")


class VoiceprintProfile(BaseModel):
    """Persistent voiceprint definition representing cloned speaker timbre."""
    profile_id: str
    name: str
    created_at: float
    sample_duration_s: float = Field(ge=3.0, description="Must be at least 3.0s reference duration")
    sample_rate: int = Field(default=22050, description="Audio sample rate in Hz")
    features: AcousticFeatures
    embedding_vector: List[float] = Field(default_factory=list, description="Normalized dense speaker timbre vector")
    is_active: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ProsodyConfig(BaseModel):
    """Fine-grained dynamic acoustic prosody parameters for synthesis."""
    pitch_shift_hz: float = Field(default=0.0, ge=-100.0, le=100.0, description="Relative pitch shift in Hz")
    rate_multiplier: float = Field(default=1.0, ge=0.5, le=2.0, description="Speaking tempo multiplier")
    volume: float = Field(default=1.0, ge=0.0, le=1.0, description="Audio amplitude gain")
    warmth: float = Field(default=0.5, ge=0.0, le=1.0, description="Lower harmonic resonance factor")
    breathiness: float = Field(default=0.2, ge=0.0, le=1.0, description="Aspiration / high-frequency air texture")
    emphasis_level: float = Field(default=0.5, ge=0.0, le=1.0, description="Dynamic pitch peak inflection factor")


class SSMLCompilationResult(BaseModel):
    """Result of SSML compilation containing W3C markup, normalized text, and stats."""
    raw_text: str
    normalized_text: str
    ssml_markup: str
    pause_count: int
    emphasis_count: int
    compilation_time_ms: float
    prosody: ProsodyConfig

