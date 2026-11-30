"""
Phenom Goal WebSocket Router & Real-Time Telemetry Dispatcher
Fans out real-time Thought, Action, and Observation events to connected Electron HUD clients.
Provides cancellation hooks and log recovery for reconnection.
"""

import sys
import time
import asyncio
from typing import Dict, Any, List, Optional, Callable, Awaitable

from services.backend.schemas.goal_schemas import GoalStep, GoalStatus


# Global in-memory cache of recent goal step histories for client reconnection
_GOAL_STEP_HISTORIES: Dict[str, List[Dict[str, Any]]] = {}
_ACTIVE_GOAL_INSTANCES: Dict[str, Any] = {}
_BROADCASTER: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None


def set_goal_broadcaster(broadcaster: Callable[[Dict[str, Any]], Awaitable[None]]) -> None:
    """Sets the WebSocket broadcast callback."""
    global _BROADCASTER
    _BROADCASTER = broadcaster


def register_active_goal(goal_id: str, orchestrator_instance: Any) -> None:
    """Registers an active goal orchestrator instance so it can be cancelled remotely."""
    _ACTIVE_GOAL_INSTANCES[goal_id] = orchestrator_instance
    if goal_id not in _GOAL_STEP_HISTORIES:
        _GOAL_STEP_HISTORIES[goal_id] = []


def unregister_active_goal(goal_id: str) -> None:
    """Unregisters a completed or cancelled goal."""
    _ACTIVE_GOAL_INSTANCES.pop(goal_id, None)


def cancel_goal_by_id(goal_id: str) -> bool:
    """Cancels an active goal by ID. Returns True if found and cancelled."""
    inst = _ACTIVE_GOAL_INSTANCES.get(goal_id)
    if inst and hasattr(inst, "cancel"):
        inst.cancel()
        return True
    return False


def get_active_goals() -> Dict[str, Any]:
    """Returns a snapshot of currently active goal orchestrator/executor instances."""
    return dict(_ACTIVE_GOAL_INSTANCES)


async def emit_message(msg_dict: Dict[str, Any]) -> None:
    """Broadcasts a typed message to all connected frontend clients."""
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
        except Exception:
            pass


async def broadcast_goal_step(goal_id: str, step: GoalStep) -> None:
    """Broadcasts a single ReAct step event (< 50ms latency)."""
    step_data = {
        "goal_id": goal_id,
        "step_id": step.step_id,
        "step_index": step.step_index,
        "sub_goal_name": step.sub_goal_name,
        "step_type": step.step_type.value,
        "tool_name": step.tool_name,
        "tool_args": step.tool_args,
        "thought": step.thought,
        "observation": step.observation,
        "duration_ms": step.duration_ms,
        "timestamp": step.timestamp
    }

    if goal_id not in _GOAL_STEP_HISTORIES:
        _GOAL_STEP_HISTORIES[goal_id] = []
    _GOAL_STEP_HISTORIES[goal_id].append(step_data)

    msg = {
        "id": f"gstep-{step.step_id}",
        "type": "goal.stream",
        "ts": str(time.time()),
        "payload": step_data
    }
    await emit_message(msg)


async def broadcast_goal_status(
    goal_id: str,
    status: GoalStatus,
    summary: Optional[str] = None,
    error: Optional[str] = None
) -> None:
    """Broadcasts high-level goal status transition."""
    msg = {
        "id": f"gstatus-{goal_id}-{int(time.time()*1000)}",
        "type": "goal.status",
        "ts": str(time.time()),
        "payload": {
            "goal_id": goal_id,
            "status": status.value,
            "summary": summary,
            "error": error
        }
    }
    await emit_message(msg)


def get_goal_step_history(goal_id: str) -> List[Dict[str, Any]]:
    """Retrieves full recorded step history for client recovery on reconnect."""
    if goal_id in _GOAL_STEP_HISTORIES and _GOAL_STEP_HISTORIES[goal_id]:
        return list(_GOAL_STEP_HISTORIES[goal_id])
    try:
        from services.backend.goals.goal_memory import goal_memory_manager
        db_steps = goal_memory_manager.get_goal_steps(goal_id)
        if db_steps:
            return db_steps
    except Exception:
        pass
    return []
