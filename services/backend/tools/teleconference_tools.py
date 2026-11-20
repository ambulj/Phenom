"""
Phenom Teleconference Detection Tools (Milestone 58.0 - Phase 2).
Registers Safety Engine ToolDefinitions for detecting active voice/video meetings:
- detect_teleconference_activity (Tier 0): Check if operator is in an active Teams/Zoom/Discord/Meet call.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.acoustic.teleconference_detector import TeleconferenceDetector


class DetectTeleconferenceActivityArgs(BaseModel):
    pass


def preview_detect_teleconference_activity(args: Dict[str, Any]) -> str:
    return "[Tier 0] Detect Teleconference Activity: Check for active Teams/Zoom/Discord meetings"


@registry.register(
    name="detect_teleconference_activity",
    tier=0,
    description="Check whether the user is in an active teleconference (Teams, Zoom, Discord, Meet) and if it is safe to speak",
    args_schema=DetectTeleconferenceActivityArgs,
    preview_fn=preview_detect_teleconference_activity,
)
async def detect_teleconference_activity() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    status = TeleconferenceDetector.detect_active_call()
    return {
        "status": "success",
        "result": status.model_dump(),
    }
