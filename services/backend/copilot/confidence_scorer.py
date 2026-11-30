"""
Phenom Proactive Intent Confidence Scorer
Evaluates proactive goal candidate relevance and enforces a strict >= 0.75 confidence gate
to ensure only high-fidelity, context-anchored proposals reach the user.
"""

from __future__ import annotations

import logging
from typing import List, Optional

from services.backend.schemas.copilot_schemas import WorkspaceContext, WorkspaceCategory

logger = logging.getLogger(__name__)

DEFAULT_CONFIDENCE_THRESHOLD = 0.75

CATEGORY_TOOLS_MAP = {
    WorkspaceCategory.CODING: {"run_command", "read_file", "search_code", "git_status", "test_runner"},
    WorkspaceCategory.FINANCE: {"read_file", "calculate", "export_pdf", "format_sheet"},
    WorkspaceCategory.BROWSER: {"list_files", "move_file", "download_helper", "read_web_page"},
    WorkspaceCategory.DOCUMENT: {"read_file", "extract_text", "summarize_doc", "proofread_doc"},
    WorkspaceCategory.TERMINAL: {"run_command", "view_logs", "check_status"}
}


class IntentConfidenceScorer:
    """Scores proposal relevance and filters low-confidence suggestions."""

    def __init__(self, threshold: float = DEFAULT_CONFIDENCE_THRESHOLD):
        self.threshold = threshold

    def score_proposal(
        self,
        context: WorkspaceContext,
        goal_title: str,
        proposed_tools: List[str]
    ) -> float:
        """
        Calculates confidence score in range [0.0, 1.0].
        Considers document specificity, category alignment, tool relevance, and prompt clarity.
        """
        score = 0.50  # Neutral base

        # 1. Recognized Domain Category (+0.10)
        if context.category != WorkspaceCategory.GENERAL:
            score += 0.10

        # 2. Specific Active Document Anchoring (+0.20)
        if context.document_path and len(context.document_path.strip()) >= 3:
            score += 0.20
            # Document explicitly referenced in proposal title (+0.05)
            if context.document_path.lower() in goal_title.lower():
                score += 0.05

        # 3. Tool Alignment with Category (+0.10)
        valid_tools = CATEGORY_TOOLS_MAP.get(context.category, set())
        if proposed_tools and any(t in valid_tools for t in proposed_tools):
            score += 0.10

        # 4. Vagueness / Generic Context Penalties
        if not context.window_title or context.process_name in ("explorer.exe", "unknown"):
            score -= 0.20

        if len(goal_title.strip().split()) < 3:
            score -= 0.25

        # Clamp between 0.0 and 1.0
        return max(0.0, min(1.0, round(score, 3)))

    def is_confident(self, score: float) -> bool:
        """Returns True if score meets or exceeds the confidence threshold."""
        return score >= self.threshold


# Default singleton
confidence_scorer = IntentConfidenceScorer()
