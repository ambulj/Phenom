"""Core Logs, Goals, Copilot & Semantic Macros Router (Phase 72-02)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Body, HTTPException

from services.backend.safety.action_log import action_log

router = APIRouter(tags=["core_ops"])


@router.get("/api/logs")
async def get_logs(limit: int = 50):
    return action_log.list_entries(limit=limit)


@router.get("/api/goals/{goal_id}/steps")
@router.get("/goals/{goal_id}/steps")
async def get_goal_steps_endpoint(goal_id: str):
    from services.backend.goals.goal_memory import goal_memory_manager
    from services.backend.goals.goal_ws_router import get_goal_step_history

    db_steps = goal_memory_manager.get_goal_steps(goal_id)
    if db_steps:
        return db_steps
    return get_goal_step_history(goal_id)


@router.get("/api/goals")
async def list_goals_endpoint(limit: int = 50):
    from services.backend.goals.goal_memory import goal_memory_manager

    return goal_memory_manager.list_goals(limit=limit)


@router.get("/api/copilot/active")
async def get_active_copilot_suggestion():
    from services.backend.copilot.copilot_ws_router import get_active_suggestion

    return get_active_suggestion()


@router.post("/api/copilot/accept")
@router.post("/copilot/accept")
async def accept_copilot_suggestion_endpoint(body: Dict[str, Any] = Body(...)):
    from services.backend.copilot.handoff_manager import handoff_manager

    target_sug_id = body.get("suggestion_id", "")
    res = await handoff_manager.accept_suggestion(target_sug_id)
    return res.model_dump()


@router.get("/api/macros")
async def list_semantic_macros_endpoint():
    from services.backend.automation.macro_storage import macro_storage

    return macro_storage.list_macros()


@router.get("/api/macros/{name}")
async def get_semantic_macro_endpoint(name: str):
    from services.backend.automation.macro_storage import macro_storage

    m = macro_storage.get_macro_by_name(name)
    if not m:
        raise HTTPException(status_code=404, detail=f"Macro '{name}' not found")
    return m.model_dump()


@router.post("/api/macros/play")
async def play_semantic_macro_endpoint(body: Dict[str, Any] = Body(...)):
    from services.backend.automation.macro_ws_router import handle_play_request

    name = body.get("name", "")
    speed = float(body.get("speed", 1.0))
    params = body.get("params")
    res = await handle_play_request(name, speed=speed, params=params)
    return res.model_dump()
