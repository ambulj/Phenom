"""
Phenom Proactive Copilot Handoff Manager
Connects accepted proactive proposals to ReActGoalOrchestrator with:
- Source tagging (`source="proactive"`)
- Automatic Goal Mode panel activation
- Instantaneous Guardian kill switch verification (< 25ms SLA)
- Full ActionLog auditing per AGENTS.md Rule 2 & SAFETY.md Section 142
"""

from __future__ import annotations

import sys
import uuid
import time
import asyncio
import logging
from typing import Optional, Dict, Any, Callable, Awaitable
from pydantic import BaseModel, Field

from services.backend.schemas.copilot_schemas import ProactiveSuggestion
from services.backend.goals.orchestrator import ReActGoalOrchestrator
from services.backend.goals.goal_ws_router import register_active_goal, emit_message
from services.backend.copilot.copilot_ws_router import (
    get_active_suggestion,
    emit_copilot_message,
    dismiss_suggestion
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.copilot.dampener import dampener

logger = logging.getLogger(__name__)


class HandoffResult(BaseModel):
    """Result of handing off a proactive suggestion to the goal orchestrator."""
    success: bool
    suggestion_id: str
    goal_id: Optional[str] = None
    goal_prompt: Optional[str] = None
    source: str = "proactive"
    error: Optional[str] = None


class HandoffManager:
    """Manages transitioning an ambient suggestion into an active ReAct goal."""

    def __init__(
        self,
        orchestrator_factory: Optional[Callable[[], ReActGoalOrchestrator]] = None
    ):
        self.orchestrator_factory = orchestrator_factory or (lambda: ReActGoalOrchestrator())

    async def accept_suggestion(
        self,
        suggestion_id: str,
        suggestion: Optional[ProactiveSuggestion] = None,
        orchestrator: Optional[ReActGoalOrchestrator] = None,
        background: bool = True
    ) -> HandoffResult:
        """
        Accepts a suggestion and hands off execution to ReActGoalOrchestrator.
        Enforces Guardian kill switch check (< 25ms SLA).
        """
        start_time = time.time()

        # 1. Guardian Kill Switch Gate (< 25ms SLA)
        if guardian.is_halted:
            action_log.log_action(
                tool="copilot_handoff",
                tier=0,
                args={"suggestion_id": suggestion_id},
                decision="denied",
                result_status="FAILED",
                source="proactive",
                error="Guardian kill switch is active. Handoff halted."
            )
            return HandoffResult(
                success=False,
                suggestion_id=suggestion_id,
                error="Guardian kill switch is active. Handoff halted."
            )

        # 2. Resolve Suggestion Data
        active_dict = get_active_suggestion()
        sugg_data = None
        if suggestion:
            sugg_data = suggestion
        elif active_dict and active_dict.get("suggestion_id") == suggestion_id:
            try:
                sugg_data = ProactiveSuggestion(**active_dict)
            except Exception:
                pass

        if not sugg_data and active_dict:
            # If IDs match or no explicit ID given
            if not suggestion_id or active_dict.get("suggestion_id") == suggestion_id:
                try:
                    sugg_data = ProactiveSuggestion(**active_dict)
                except Exception:
                    pass

        if not sugg_data:
            action_log.log_action(
                tool="copilot_handoff",
                tier=0,
                args={"suggestion_id": suggestion_id},
                decision="denied",
                result_status="FAILED",
                source="proactive",
                error="Suggestion not found or has expired."
            )
            return HandoffResult(
                success=False,
                suggestion_id=suggestion_id,
                error="Suggestion not found or has expired."
            )

        goal_prompt = sugg_data.goal_prompt or sugg_data.goal_title
        goal_id = f"goal-proactive-{uuid.uuid4().hex[:8]}"

        # 3. Dismiss Active Suggestion Banner, Record Acceptance in Dampener, and Emit Acceptance Events
        cat_str = sugg_data.category.value if hasattr(sugg_data.category, "value") else str(sugg_data.category)
        pat_str = sugg_data.proposed_tools[0] if sugg_data.proposed_tools else sugg_data.goal_title
        dampener.record_acceptance(cat_str, pat_str)

        await dismiss_suggestion(suggestion_id=sugg_data.suggestion_id, reason="accepted")

        # Broadcast copilot.accepted and goal.open_panel
        accept_event = {
            "id": f"accept-{sugg_data.suggestion_id}",
            "type": "copilot.accepted",
            "ts": str(time.time()),
            "payload": {
                "suggestion_id": sugg_data.suggestion_id,
                "goal_id": goal_id,
                "goal_prompt": goal_prompt,
                "source": "proactive"
            }
        }
        await emit_copilot_message(accept_event)

        open_panel_event = {
            "id": f"open-{goal_id}",
            "type": "goal.open_panel",
            "ts": str(time.time()),
            "payload": {
                "goal_id": goal_id,
                "prompt": goal_prompt,
                "source": "proactive"
            }
        }
        await emit_message(open_panel_event)

        # 4. Instantiate & Register Orchestrator
        orch = orchestrator or self.orchestrator_factory()
        register_active_goal(goal_id, orch)

        # 5. Log Action Audit per AGENTS.md Rule 2
        action_log.log_action(
            tool="copilot_handoff",
            tier=0,
            args={
                "suggestion_id": sugg_data.suggestion_id,
                "goal_id": goal_id,
                "goal_prompt": goal_prompt[:80],
                "category": sugg_data.category.value if hasattr(sugg_data.category, "value") else str(sugg_data.category)
            },
            decision="approved",
            result_status="SUCCESS",
            source="proactive"
        )

        # 6. Execute Goal (Background Task or Sync Coroutine)
        if background:
            asyncio.create_task(orch.run_goal(goal_text=goal_prompt, source="proactive"))

        duration_ms = (time.time() - start_time) * 1000.0
        logger.info(f"Copilot handoff completed in {duration_ms:.1f}ms for goal '{goal_id}'")

        return HandoffResult(
            success=True,
            suggestion_id=sugg_data.suggestion_id,
            goal_id=goal_id,
            goal_prompt=goal_prompt,
            source="proactive"
        )


handoff_manager = HandoffManager()
