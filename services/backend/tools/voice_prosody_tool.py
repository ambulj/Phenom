"""
voice_prosody_tool.py
Safety Tier 1 tool for synthesizing prosody-modulated speech.
Registered in Safety Registry with human preview, Guardian interlocks, and ActionLog auditing.
"""

from __future__ import annotations

import time
import math
import logging
from typing import Dict, Any, Optional
import numpy as np
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.schemas.voice_schemas import ProsodyConfig, EmotionState
from services.backend.voice.ssml_compiler import SSMLCompiler, Rule8ViolationError
from services.backend.voice.dsp_vocoder import DSPVocoder

logger = logging.getLogger(__name__)


class SynthesizeProsodySpeechArgs(BaseModel):
    """Arguments for synthesizing speech with dynamic prosody."""
    text: str = Field(description="The text to synthesize into spoken audio")
    pitch_shift_hz: Optional[float] = Field(default=0.0, description="Relative pitch shift in Hz (-50 to +60)")
    rate_multiplier: Optional[float] = Field(default=1.0, description="Speaking tempo multiplier (0.75 to 1.5)")
    volume: Optional[float] = Field(default=1.0, description="Audio amplitude gain (0.1 to 1.0)")
    emotion: Optional[str] = Field(default="witty_jarvis", description="Emotional demeanor profile name")


def _preview_prosody_speech(args: Dict[str, Any]) -> str:
    text = args.get("text", "")
    preview_text = text if len(text) <= 60 else text[:57] + "..."
    emotion = args.get("emotion", "witty_jarvis")
    rate = args.get("rate_multiplier", 1.0)
    return f"Synthesize spoken speech ({emotion}, {rate:.2f}x): '{preview_text}'"


@registry.register(
    name="synthesize_prosody_speech",
    tier=1,
    description="Synthesizes speech audio with fine-grained prosody (pitch shift, rate multiplier, emotional coloring) and W3C SSML markup.",
    args_schema=SynthesizeProsodySpeechArgs,
    preview_fn=_preview_prosody_speech,
)
async def synthesize_prosody_speech(
    text: str,
    pitch_shift_hz: Optional[float] = 0.0,
    rate_multiplier: Optional[float] = 1.0,
    volume: Optional[float] = 1.0,
    emotion: Optional[str] = "witty_jarvis",
) -> Dict[str, Any]:
    """
    Tier 1 audio synthesis with human preview, Guardian kill switch, and ActionLog auditing.
    """
    t_start = time.perf_counter()

    # 1. Guardian Check (< 25ms SLA)
    if guardian.is_halted:
        action_log.log_action(
            tool="synthesize_prosody_speech",
            tier=1,
            args={"text": text[:60], "emotion": emotion, "error": "Guardian kill switch is active"},
            decision="denied",
            result_status="FAILED",
            source="tool",
        )
        raise RuntimeError("Cannot synthesize speech: Guardian emergency halt active.")

    # 2. Rule 8 Check
    # Triggers Rule8ViolationError if payment/checkout keywords appear
    from services.backend.voice.ssml_compiler import enforce_anti_checkout
    enforce_anti_checkout(text)

    # 3. Prosody Configuration & SSML Compilation
    pitch_val = float(pitch_shift_hz or 0.0)
    rate_val = float(rate_multiplier or 1.0)
    vol_val = float(volume if volume is not None else 1.0)

    prosody_cfg = ProsodyConfig(
        pitch_shift_hz=pitch_val,
        rate_multiplier=rate_val,
        volume=vol_val,
    )

    ssml_res = SSMLCompiler.compile_ssml(text, prosody=prosody_cfg)

    # 4. Generate local synthetic carrier and process through DSP Vocoder
    sample_rate = 22050
    # Base estimated duration from text length and rate
    estimated_duration_s = max(0.5, (len(text.split()) * 0.35) / rate_val)
    t = np.linspace(0, estimated_duration_s, int(sample_rate * estimated_duration_s), endpoint=False)
    # Jarvis male fundamental ~130 Hz with harmonics
    base_carrier = (
        0.55 * np.sin(2 * np.pi * 130.0 * t)
        + 0.30 * np.sin(2 * np.pi * 260.0 * t)
        + 0.15 * np.sin(2 * np.pi * 390.0 * t)
    ).astype(np.float32)

    # Convert pitch shift Hz to semitones relative to 130Hz baseline
    f_target = max(60.0, 130.0 + pitch_val)
    semitones = 12.0 * math.log2(f_target / 130.0)

    processed_pcm = DSPVocoder.process_prosody(
        audio=base_carrier,
        semitones=semitones,
        rate_multiplier=rate_val,
        volume=vol_val,
        sample_rate=sample_rate,
    )

    latency_ms = (time.perf_counter() - t_start) * 1000.0

    # 5. ActionLog Auditing (Rule 2 & Rule 11: omit raw audio bytes)
    action_log.log_action(
        tool="synthesize_prosody_speech",
        tier=1,
        args={
            "text_length": len(text),
            "emotion": emotion,
            "pitch_shift_hz": pitch_val,
            "rate_multiplier": rate_val,
            "volume": vol_val,
            "duration_s": round(float(len(processed_pcm)) / sample_rate, 2),
            "latency_ms": round(latency_ms, 2),
        },
        decision="approved",
        result_status="SUCCESS",
        source="tool",
    )

    return {
        "status": "synthesized",
        "emotion": emotion,
        "sample_rate": sample_rate,
        "sample_count": len(processed_pcm),
        "duration_s": round(float(len(processed_pcm)) / sample_rate, 2),
        "ssml": ssml_res.ssml_markup,
        "latency_ms": round(latency_ms, 2),
    }
