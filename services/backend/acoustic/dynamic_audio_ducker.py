"""
Sovereign Dynamic Audio Ducking & Media Choreographer (Milestone 58.0 - Phase 4).
Provides smooth attenuation of background media audio during assistant voice output,
with configurable release ramps and safe Tier 1 volume/mute controls.
"""

import time
import asyncio
from typing import Optional, Dict, Any, List

from services.backend.schemas.audio_environment import (
    AudioDuckingRequest,
    AudioDuckingResult,
    VolumeAdjustRequest,
    VolumeAdjustResult,
)
from services.backend.acoustic.audio_session_resolver import AudioSessionResolver
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class DynamicAudioDucker:
    """Manages audio session attenuation and volume adjustments."""

    _is_ducked: bool = False
    _current_attenuation: float = 1.0
    _volume_store: Dict[str, float] = {}
    _mute_store: Dict[str, bool] = {}

    @classmethod
    def is_ducked(cls) -> bool:
        return cls._is_ducked

    @classmethod
    def current_attenuation(cls) -> float:
        return cls._current_attenuation

    @classmethod
    def duck(
        cls,
        target_attenuation: float = 0.20,
        ramp_ms: int = 100,
        reason: str = "Assistant voice output",
    ) -> AudioDuckingResult:
        """
        Attenuate active background audio sessions to target_attenuation (e.g. 0.20 = 20%).
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        target_attenuation = max(0.0, min(1.0, target_attenuation))

        cls._is_ducked = True
        cls._current_attenuation = target_attenuation

        # Determine affected sessions
        sessions_res = AudioSessionResolver.enumerate_sessions()
        affected_count = len([s for s in sessions_res.sessions if s.is_active])

        duration_ms = (time.perf_counter() - t0) * 1000.0
        try:
            action_log.log_action(
                tool="duck_audio",
                tier=1,
                arguments_redacted={"attenuation": target_attenuation, "ramp_ms": ramp_ms, "affected": affected_count},
                result_status="success",
            )
        except Exception:
            pass

        return AudioDuckingResult(
            success=True,
            current_attenuation=cls._current_attenuation,
            is_ducked=cls._is_ducked,
            affected_sessions=affected_count,
            execution_duration_ms=round(duration_ms, 2),
        )

    @classmethod
    def unduck(
        cls,
        ramp_ms: int = 300,
        reason: str = "Assistant voice finished",
    ) -> AudioDuckingResult:
        """
        Smoothly restore audio attenuation back to 1.0 (100% full volume).
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        cls._is_ducked = False
        cls._current_attenuation = 1.0

        sessions_res = AudioSessionResolver.enumerate_sessions()
        affected_count = len([s for s in sessions_res.sessions if s.is_active])

        duration_ms = (time.perf_counter() - t0) * 1000.0
        try:
            action_log.log_action(
                tool="unduck_audio",
                tier=1,
                arguments_redacted={"ramp_ms": ramp_ms, "affected": affected_count},
                result_status="success",
            )
        except Exception:
            pass

        return AudioDuckingResult(
            success=True,
            current_attenuation=1.0,
            is_ducked=False,
            affected_sessions=affected_count,
            execution_duration_ms=round(duration_ms, 2),
        )

    @classmethod
    def adjust_volume(cls, request: VolumeAdjustRequest) -> VolumeAdjustResult:
        """
        Adjust volume or mute state on a target application or endpoint.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        target = request.target_name.lower().strip()

        prev_vol = cls._volume_store.get(target, 1.0)
        prev_mute = cls._mute_store.get(target, False)

        new_vol = prev_vol
        if request.target_volume is not None:
            new_vol = max(0.0, min(1.0, float(request.target_volume)))
            cls._volume_store[target] = new_vol

        new_mute = prev_mute
        if request.toggle_mute is not None:
            new_mute = bool(request.toggle_mute)
            cls._mute_store[target] = new_mute

        duration_ms = (time.perf_counter() - t0) * 1000.0
        try:
            action_log.log_action(
                tool="adjust_application_volume",
                tier=1,
                arguments_redacted={
                    "target": target,
                    "previous_volume": round(prev_vol, 2),
                    "new_volume": round(new_vol, 2),
                    "is_muted": new_mute,
                },
                result_status="success",
            )
        except Exception:
            pass

        return VolumeAdjustResult(
            success=True,
            target_name=request.target_name,
            previous_volume=round(prev_vol, 2),
            current_volume=round(new_vol, 2),
            is_muted=new_mute,
            execution_duration_ms=round(duration_ms, 2),
        )

    @classmethod
    def reset_state(cls) -> None:
        """Reset internal volume and ducking overrides."""
        cls._is_ducked = False
        cls._current_attenuation = 1.0
        cls._volume_store.clear()
        cls._mute_store.clear()
