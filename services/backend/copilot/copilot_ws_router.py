"""
Phenom Proactive Copilot WebSocket Router
Dispatches copilot.suggestion events with sub-50ms latency to connected Electron desktop clients.
Manages suggestion dismissal, 1-hour global mute timers, and client reconnection recovery.
"""

from __future__ import annotations

import sys
import time
import asyncio
import logging
from typing import Optional, Dict, Any, Callable, Awaitable

from services.backend.schemas.copilot_schemas import ProactiveSuggestion
from services.backend.voice.tts import tts_engine, TTSEngine
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.copilot.dampener import dampener

logger = logging.getLogger(__name__)

_BROADCASTER: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None
_ACTIVE_SUGGESTION: Optional[Dict[str, Any]] = None
_MUTED_UNTIL: float = 0.0


def set_copilot_broadcaster(broadcaster: Optional[Callable[[Dict[str, Any]], Awaitable[None]]]) -> None:
    """Sets the WebSocket broadcast callback."""
    global _BROADCASTER
    _BROADCASTER = broadcaster


def is_muted() -> bool:
    """Returns True if proactive suggestions are temporarily muted."""
    return time.time() < _MUTED_UNTIL


def mute_copilot(duration_sec: float = 3600.0) -> float:
    """Mutes proactive suggestions for specified duration (default 1 hour)."""
    global _MUTED_UNTIL, _ACTIVE_SUGGESTION
    _MUTED_UNTIL = time.time() + duration_sec
    _ACTIVE_SUGGESTION = None

    action_log.log_action(
        tool="copilot_router",
        tier=0,
        args={"action": "mute", "duration_sec": duration_sec, "muted_until": _MUTED_UNTIL},
        decision="approved",
        result_status="SUCCESS",
        source="copilot"
    )
    return _MUTED_UNTIL


def unmute_copilot() -> None:
    """Clears active mute timer."""
    global _MUTED_UNTIL
    _MUTED_UNTIL = 0.0


def get_active_suggestion() -> Optional[Dict[str, Any]]:
    """Returns currently active proposal for client reconnection recovery."""
    if is_muted():
        return None
    return _ACTIVE_SUGGESTION


async def emit_copilot_message(msg_dict: Dict[str, Any]) -> None:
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
            logger.debug(f"Copilot broadcast error: {ex}")


async def broadcast_suggestion(
    suggestion: ProactiveSuggestion,
    speak_cue: bool = False,
    tts: Optional[TTSEngine] = None
) -> bool:
    """
    Broadcasts a proactive proposal to connected Electron HUD clients (< 50ms latency).
    Suppressed if muted, dampened, or if Guardian kill switch is active.
    """
    global _ACTIVE_SUGGESTION

    if is_muted() or guardian.is_halted:
        return False

    # Check 24-hour dismissal dampening
    cat_str = suggestion.category.value if hasattr(suggestion.category, "value") else str(suggestion.category)
    pat_str = suggestion.proposed_tools[0] if suggestion.proposed_tools else suggestion.goal_title
    if dampener.is_dampened(cat_str, pat_str):
        logger.debug(f"Suggestion pattern {cat_str}::{pat_str} is currently dampened. Suppressed.")
        return False

    payload = suggestion.model_dump()
    _ACTIVE_SUGGESTION = payload

    msg = {
        "id": f"copilot-{suggestion.suggestion_id}",
        "type": "copilot.suggestion",
        "ts": str(time.time()),
        "payload": payload
    }
    await emit_copilot_message(msg)

    # Optional polite acoustic speech feedback
    if speak_cue and suggestion.acoustic_cue:
        active_tts = tts or tts_engine
        if active_tts:
            active_tts.speak(suggestion.acoustic_cue)

    return True


async def dismiss_suggestion(suggestion_id: str, reason: str = "user_dismissed") -> bool:
    """Dismisses active suggestion, triggers dampener tracking if user dismissed, and broadcasts dismiss event."""
    global _ACTIVE_SUGGESTION
    if _ACTIVE_SUGGESTION and _ACTIVE_SUGGESTION.get("suggestion_id") == suggestion_id:
        if reason in ("user_dismissed", "voice_rejected"):
            cat_str = str(_ACTIVE_SUGGESTION.get("category", "general"))
            tools = _ACTIVE_SUGGESTION.get("proposed_tools", [])
            pat_str = tools[0] if tools else _ACTIVE_SUGGESTION.get("goal_title", "general")
            dampener.record_dismissal(cat_str, pat_str)
        _ACTIVE_SUGGESTION = None

    msg = {
        "id": f"dismiss-{suggestion_id}",
        "type": "copilot.dismissed",
        "ts": str(time.time()),
        "payload": {"suggestion_id": suggestion_id, "reason": reason}
    }
    await emit_copilot_message(msg)

    action_log.log_action(
        tool="copilot_router",
        tier=0,
        args={"action": "dismiss", "suggestion_id": suggestion_id, "reason": reason},
        decision="approved",
        result_status="SUCCESS",
        source="copilot"
    )
    return True
