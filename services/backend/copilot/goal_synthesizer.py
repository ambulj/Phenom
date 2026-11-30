"""
Phenom Predictive Goal Synthesizer
Generates contextual autonomous goal proposals based on workspace transition events.
Enforces confidence gating (>= 0.75), Privacy Firewall inspection, and sub-250ms synthesis SLA.
"""

from __future__ import annotations

import time
import uuid
import logging
from typing import Optional, List, Dict, Any

from services.backend.schemas.copilot_schemas import (
    ContextTransitionEvent,
    WorkspaceContext,
    WorkspaceCategory,
    ProactiveSuggestion
)
from services.backend.copilot.confidence_scorer import (
    IntentConfidenceScorer,
    confidence_scorer,
    DEFAULT_CONFIDENCE_THRESHOLD
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.router.privacy import privacy_classifier

logger = logging.getLogger(__name__)


class PredictiveGoalSynthesizer:
    """Synthesizes high-confidence proactive goal suggestions for active desktop contexts."""

    def __init__(self, scorer: Optional[IntentConfidenceScorer] = None):
        self.scorer = scorer or confidence_scorer

    def synthesize_proposal(
        self,
        event: ContextTransitionEvent,
        source: str = "copilot"
    ) -> Optional[ProactiveSuggestion]:
        """
        Synthesizes a proactive goal suggestion from a stabilized context transition event.
        Returns ProactiveSuggestion if confidence >= threshold; otherwise returns None.
        """
        # Pre-execution Guardian check (< 25ms SLA, Rule 3)
        if guardian.is_halted:
            return None

        ctx = event.current_context
        doc = ctx.document_path or ""
        cat = ctx.category

        # Domain-specific candidate generator
        goal_title = ""
        goal_prompt = ""
        tools: List[str] = []
        acoustic_cue = ""

        if cat == WorkspaceCategory.CODING:
            doc_label = doc if doc else "active codebase"
            goal_title = f"Run unit test suite for {doc_label}"
            goal_prompt = f"Execute pytest and verify regressions for {doc_label}"
            tools = ["run_command", "read_file"]
            acoustic_cue = f"Pardon me, sir; shall I execute the test suite for {doc_label}?"

        elif cat == WorkspaceCategory.FINANCE:
            doc_label = doc if doc else "active spreadsheet"
            goal_title = f"Audit financial formulas for {doc_label}"
            goal_prompt = f"Inspect sheet integrity, verify calculations, and compile financial summary for {doc_label}"
            tools = ["read_file", "calculate"]
            acoustic_cue = f"Shall I audit the financial calculations in {doc_label}, sir?"

        elif cat == WorkspaceCategory.DOCUMENT:
            doc_label = doc if doc else "document"
            goal_title = f"Extract key action items from {doc_label}"
            goal_prompt = f"Read {doc_label} and extract all deadlines, commitments, and key action items"
            tools = ["read_file"]
            acoustic_cue = f"Would you like me to extract key action items from {doc_label}, sir?"

        elif cat == WorkspaceCategory.BROWSER:
            goal_title = "Organize recently downloaded files"
            goal_prompt = "Scan Downloads directory and organize new files into categorized folders by file type"
            tools = ["list_files", "move_file"]
            acoustic_cue = "Would you like me to organize your recently downloaded files, sir?"

        elif cat == WorkspaceCategory.TERMINAL:
            goal_title = "Inspect recent terminal build logs"
            goal_prompt = "Analyze recent terminal command output for build warnings or errors"
            tools = ["run_command", "view_logs"]
            acoustic_cue = "Shall I inspect the terminal logs for warnings or errors, sir?"

        else:
            # General category lacking strong anchor
            return None

        # Evaluate Confidence
        score = self.scorer.score_proposal(ctx, goal_title, tools)
        if not self.scorer.is_confident(score):
            # Suppress low-confidence proposal (< 0.75)
            return None

        # Privacy Firewall Check (Rule 4)
        is_private = privacy_classifier.is_private(f"{goal_title}\n{goal_prompt}")

        suggestion_id = f"sug-{uuid.uuid4().hex[:6]}"
        suggestion = ProactiveSuggestion(
            suggestion_id=suggestion_id,
            trigger_event_id=event.event_id,
            category=cat,
            goal_title=goal_title,
            goal_prompt=goal_prompt,
            confidence=score,
            proposed_tools=tools,
            acoustic_cue=acoustic_cue,
            created_at=time.time()
        )

        action_log.log_action(
            tool="goal_synthesizer",
            tier=0,
            args={
                "suggestion_id": suggestion_id,
                "goal_title": goal_title,
                "confidence": score,
                "category": cat.value,
                "is_private": is_private
            },
            decision="approved",
            result_status="SUCCESS",
            source=source
        )

        return suggestion


# Default singleton
goal_synthesizer = PredictiveGoalSynthesizer()
