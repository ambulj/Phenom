"""
Phenom Cross-Goal Context Recall & Privacy Firewall Injector
Retrieves relevant prior goal execution histories from encrypted SQLite storage
and injects them as contextual guidance for new goal loops.
Enforces the Privacy Firewall: any recalled context containing private data or credentials
is strictly blocked from reaching cloud models (Cloud Nemotron 70B).
"""

from __future__ import annotations

import re
import logging
from typing import List, Dict, Any, Optional

from services.backend.goals.goal_memory import GoalMemoryManager, goal_memory_manager
from services.backend.router.privacy import privacy_classifier
from services.backend.goals.model_router import MODEL_LOCAL_8B, MODEL_CLOUD_NEMOTRON
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "because", "as", "what",
    "which", "this", "that", "these", "those", "then", "just", "so", "than",
    "such", "both", "through", "about", "for", "is", "of", "while", "during",
    "to", "from", "in", "out", "on", "off", "again", "further", "once", "here",
    "there", "when", "where", "why", "how", "all", "any", "both", "each", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "can", "will", "just", "should", "now"
}


class CrossGoalContextInjector:
    """Manages keyword recall and privacy-gated context injection across goals."""

    def __init__(self, memory: Optional[GoalMemoryManager] = None):
        self.memory = memory or goal_memory_manager

    def extract_keywords(self, goal_text: str) -> List[str]:
        """Extracts significant keywords from goal text, stripping punctuation and stopwords."""
        clean = re.sub(r"[^\w\s]", " ", goal_text.lower())
        tokens = [t.strip() for t in clean.split() if len(t.strip()) >= 3]
        return [t for t in tokens if t not in STOPWORDS]

    def recall_context(
        self,
        current_goal: str,
        target_model: str = MODEL_LOCAL_8B,
        max_goals: int = 5,
        source: str = "desktop"
    ) -> Dict[str, Any]:
        """
        Queries top relevant prior goals and applies the Privacy Firewall.
        If target_model is Cloud Nemotron and recalled data is private, blocks injection.
        """
        keywords = self.extract_keywords(current_goal)
        recalled = self.memory.search_goals_by_keywords(keywords, limit=max_goals)

        if not recalled:
            return {
                "recalled_goals": [],
                "context_prefix": "",
                "is_private": False,
                "cloud_blocked": False,
                "rationale": "No relevant prior goals found."
            }

        # Build raw contextual text
        lines = ["[PRIOR RELEVANT GOAL EXECUTION CONTEXT]"]
        lines.append("The following goals were executed previously and may contain relevant patterns:")
        for idx, g in enumerate(recalled, start=1):
            steps = self.memory.get_goal_steps(g["id"])
            lines.append(
                f"{idx}. Goal: \"{g['goal_text']}\" | Status: {g['status']} | "
                f"Model: {g.get('model_used', 'unknown')} | Steps: {len(steps)}"
            )

        context_str = "\n".join(lines)

        # Apply Privacy Firewall
        is_private = privacy_classifier.is_private(context_str)

        if is_private and target_model == MODEL_CLOUD_NEMOTRON:
            # Strictly block private prior memory from transiting to Cloud
            action_log.log_action(
                tool="context_injector",
                tier=0,
                args={"goal": current_goal[:80], "privacy": "blocked_from_cloud", "recalled_count": len(recalled)},
                decision="denied",
                result_status="BLOCKED",
                source=source,
                error="Recalled goal history contains private data. Blocked from Cloud Nemotron."
            )
            return {
                "recalled_goals": recalled,
                "context_prefix": "",
                "is_private": True,
                "cloud_blocked": True,
                "rationale": "Privacy Firewall blocked private recalled context from cloud model."
            }

        # Safe to inject (either local model or verified non-private context)
        action_log.log_action(
            tool="context_injector",
            tier=0,
            args={"goal": current_goal[:80], "recalled_count": len(recalled), "target_model": target_model},
            decision="approved",
            result_status="SUCCESS",
            source=source
        )

        return {
            "recalled_goals": recalled,
            "context_prefix": context_str,
            "is_private": is_private,
            "cloud_blocked": False,
            "rationale": f"Successfully injected {len(recalled)} prior goal(s) context."
        }


context_injector = CrossGoalContextInjector()
