"""
Phenom Audio Session Tools (Milestone 58.0 - Phase 1).
Registers Safety Engine ToolDefinitions for inspecting system audio hardware and process sessions:
- get_audio_endpoint_status (Tier 0): Enumerate system speakers, headphones, and microphones.
- get_active_audio_sessions (Tier 0): Query active audio-producing processes and volume states.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.acoustic.audio_session_resolver import AudioSessionResolver


class GetAudioEndpointStatusArgs(BaseModel):
    pass


def preview_get_audio_endpoint_status(args: Dict[str, Any]) -> str:
    return "[Tier 0] Get Audio Endpoint Status: Enumerate host microphones and speakers"


@registry.register(
    name="get_audio_endpoint_status",
    tier=0,
    description="Enumerate system audio input (microphones) and output (speakers/headphones) hardware endpoints",
    args_schema=GetAudioEndpointStatusArgs,
    preview_fn=preview_get_audio_endpoint_status,
)
async def get_audio_endpoint_status() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    res = AudioSessionResolver.enumerate_endpoints()
    return {
        "status": "success",
        "result": res.model_dump(),
    }


class GetActiveAudioSessionsArgs(BaseModel):
    pass


def preview_get_active_audio_sessions(args: Dict[str, Any]) -> str:
    return "[Tier 0] Get Active Audio Sessions: Query active audio playback and recording applications"


@registry.register(
    name="get_active_audio_sessions",
    tier=0,
    description="Enumerate active Windows application audio sessions (Spotify, Chrome, Teams, Discord)",
    args_schema=GetActiveAudioSessionsArgs,
    preview_fn=preview_get_active_audio_sessions,
)
async def get_active_audio_sessions() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    res = AudioSessionResolver.enumerate_sessions()
    return {
        "status": "success",
        "result": res.model_dump(),
    }
