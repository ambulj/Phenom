"""
Phenom Macro WebSocket Router & Real-Time Telemetry Dispatcher
Fans out real-time step execution, adaptive healing, and status events
to connected Electron HUD clients with sub-50ms latency.
"""

from __future__ import annotations

import sys
import time
import uuid
import asyncio
import logging
from typing import Dict, Any, Optional, Callable, Awaitable

from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.automation.macro_playback_sentinel import macro_playback_sentinel, PlaybackResult

logger = logging.getLogger(__name__)

_BROADCASTER: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None


def set_macro_ws_broadcaster(broadcaster: Callable[[Dict[str, Any]], Awaitable[None]]) -> None:
    """Sets the WebSocket broadcast callback."""
    global _BROADCASTER
    _BROADCASTER = broadcaster


async def emit_macro_ws_message(msg_dict: Dict[str, Any]) -> None:
    """Emits message to all connected desktop WebSocket clients."""
    broadcaster = _BROADCASTER
    if not broadcaster:
        main_mod = sys.modules.get("services.backend.main")
        if main_mod and hasattr(main_mod, "broadcast_message"):
            broadcaster = main_mod.broadcast_message
    if broadcaster:
        try:
            res = broadcaster(msg_dict)
            if asyncio.iscoroutine(res):
                await res
        except Exception as ex:
            logger.debug(f"Macro broadcast error: {ex}")


async def broadcast_playback_step(
    macro_name: str,
    step_index: int,
    total_steps: int,
    step_data: Dict[str, Any],
    status: str = "success"
) -> None:
    """Broadcasts single step execution telemetry (< 50ms latency)."""
    msg = {
        "id": f"macro-step-{uuid.uuid4().hex[:6]}",
        "type": "macro.playback_step",
        "ts": str(time.time()),
        "payload": {
            "macro_name": macro_name,
            "step_index": step_index,
            "total_steps": total_steps,
            "status": status,
            "step": step_data
        }
    }
    await emit_macro_ws_message(msg)


async def broadcast_playback_status(
    macro_name: str,
    status: str,
    error: Optional[str] = None
) -> None:
    """Broadcasts macro status change (started, completed, halted, failed)."""
    msg = {
        "id": f"macro-status-{uuid.uuid4().hex[:6]}",
        "type": "macro.playback_status",
        "ts": str(time.time()),
        "payload": {
            "macro_name": macro_name,
            "status": status,
            "error": error
        }
    }
    await emit_macro_ws_message(msg)


async def handle_play_request(
    macro_name: str,
    speed: float = 1.0,
    params: Optional[Dict[str, Any]] = None
) -> PlaybackResult:
    """Handles an interactive or socket request to play a macro."""
    await broadcast_playback_status(macro_name, "started")

    async def _on_step(evt: Dict[str, Any]):
        await broadcast_playback_step(
            macro_name=evt["macro_name"],
            step_index=evt["step_index"],
            total_steps=evt["total_steps"],
            step_data=evt["step"],
            status=evt["status"]
        )

    res = await macro_playback_sentinel.play_macro(
        macro_name=macro_name,
        speed=speed,
        step_callback=_on_step
    )

    await broadcast_playback_status(macro_name, res.status, res.error)
    return res
