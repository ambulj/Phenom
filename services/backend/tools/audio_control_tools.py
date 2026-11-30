"""
Phenom Audio Control Tools (Milestone 58.0 - Phase 4).
Registers Safety Engine ToolDefinitions for volume leveling and mute control:
- adjust_application_volume (Tier 1): Change volume level for application or endpoint.
- set_endpoint_mute (Tier 1): Mute or unmute audio endpoint.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.audio_environment import VolumeAdjustRequest
from services.backend.acoustic.dynamic_audio_ducker import DynamicAudioDucker


class AdjustApplicationVolumeArgs(BaseModel):
    target_name: str = Field(description="Target application process (e.g. 'spotify.exe') or endpoint name")
    target_volume: float = Field(ge=0.0, le=1.0, description="Desired volume level between 0.0 and 1.0")
    reason: str = Field(default="User volume control", description="Rationale for change")


def preview_adjust_application_volume(args: Dict[str, Any]) -> str:
    target = args.get("target_name", "Application")
    vol = args.get("target_volume", 1.0)
    return f"[Tier 1] Adjust Application Volume: Set volume of '{target}' to {int(vol * 100)}%"


@registry.register(
    name="adjust_application_volume",
    tier=1,
    description="Adjust volume level of a specific application audio session or endpoint",
    args_schema=AdjustApplicationVolumeArgs,
    preview_fn=preview_adjust_application_volume,
)
async def adjust_application_volume(target_name: str, target_volume: float, reason: str = "User volume control") -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    res = DynamicAudioDucker.adjust_volume(
        VolumeAdjustRequest(
            target_name=target_name,
            target_volume=target_volume,
            reason=reason,
        )
    )
    return {
        "status": "success",
        "result": res.model_dump(),
    }


class SetEndpointMuteArgs(BaseModel):
    target_name: str = Field(description="Target application process or endpoint name")
    is_muted: bool = Field(description="True to mute, False to unmute")
    reason: str = Field(default="User mute toggle", description="Rationale for mute change")


def preview_set_endpoint_mute(args: Dict[str, Any]) -> str:
    target = args.get("target_name", "Endpoint")
    mute = args.get("is_muted", True)
    action = "Mute" if mute else "Unmute"
    return f"[Tier 1] Set Audio Endpoint Mute: {action} '{target}'"


@registry.register(
    name="set_endpoint_mute",
    tier=1,
    description="Mute or unmute a specific application audio session or system endpoint",
    args_schema=SetEndpointMuteArgs,
    preview_fn=preview_set_endpoint_mute,
)
async def set_endpoint_mute(target_name: str, is_muted: bool, reason: str = "User mute toggle") -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    res = DynamicAudioDucker.adjust_volume(
        VolumeAdjustRequest(
            target_name=target_name,
            toggle_mute=is_muted,
            reason=reason,
        )
    )
    return {
        "status": "success",
        "result": res.model_dump(),
    }
