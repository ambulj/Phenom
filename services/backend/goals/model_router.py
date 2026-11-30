"""
Phenom Goal Model Router & Privacy Firewall
Routes autonomous goals between Local 8B and Cloud Nemotron based on goal complexity,
strictly enforced by the high-precision Privacy Firewall (AGENTS.md Rule 4 & SAFETY.md Section 7).
"""

import os
import re
from typing import Dict, Any, Optional, Tuple
from services.backend.router.privacy import privacy_classifier, PrivacyViolationError
from services.backend.safety.action_log import action_log

MODEL_LOCAL_8B = "local-llama-8b"
MODEL_CLOUD_NEMOTRON = "cloud-nemotron-70b"

COMPLEX_INDICATORS = [
    r"\bresearch\b",
    r"\banalyze\b",
    r"\bstrategy\b",
    r"\bsynthesize\b",
    r"\bcompare\b",
    r"\bmulti-step\b",
    r"\bevaluate\b",
    r"\bplan\b",
    r"\barchitect\b",
    r"\bcross-reference\b",
    r"\btradeoffs?\b"
]


class GoalModelRouter:
    def __init__(self, force_local_only: bool = False):
        self.force_local_only = force_local_only

    def evaluate_complexity(self, goal_text: str) -> str:
        """
        Classifies complexity as 'simple' (local 8B) or 'complex' (cloud Nemotron candidate).
        """
        text_lower = goal_text.lower()
        for pattern in COMPLEX_INDICATORS:
            if re.search(pattern, text_lower):
                return "complex"
        # Word count heuristic: long, detailed prompts suggest deep multi-hop reasoning
        if len(text_lower.split()) > 25:
            return "complex"
        return "simple"

    def select_model(
        self,
        goal_text: str,
        context: Optional[Dict[str, Any]] = None,
        source: str = "desktop"
    ) -> Tuple[str, str]:
        """
        Selects model: returns (model_name, rationale).
        Enforces Privacy Firewall: any detected PII, credentials, or private paths CANNOT be routed to cloud.
        """
        if self.force_local_only or os.environ.get("PHENOM_OFFLINE_LOCAL") == "1":
            action_log.log_action(
                tool="goal_model_router",
                tier=0,
                args={"goal": goal_text[:80], "offline_mode": True},
                decision="approved",
                result_status="SUCCESS",
                source=source
            )
            return MODEL_LOCAL_8B, "Offline/local-only mode enforced."

        # Step 1: Privacy Firewall Check
        context_str = str(context) if context else ""
        combined_text = f"{goal_text}\n{context_str}"
        is_private = privacy_classifier.is_private(combined_text)

        if is_private:
            # Private data detected - hard block on cloud dispatch
            action_log.log_action(
                tool="goal_model_router",
                tier=0,
                args={"goal": goal_text[:80], "privacy": "private", "routed_to": MODEL_LOCAL_8B},
                decision="approved",
                result_status="SUCCESS",
                source=source
            )
            return MODEL_LOCAL_8B, "Privacy Firewall active: private data/PII detected, strictly confined to Local 8B."

        # Step 2: Complexity Evaluation
        complexity = self.evaluate_complexity(goal_text)
        if complexity == "complex":
            action_log.log_action(
                tool="goal_model_router",
                tier=0,
                args={"goal": goal_text[:80], "complexity": "complex", "routed_to": MODEL_CLOUD_NEMOTRON},
                decision="approved",
                result_status="SUCCESS",
                source=source
            )
            return MODEL_CLOUD_NEMOTRON, "Complex multi-step reasoning goal routed to Cloud Nemotron."

        # Step 3: Default Simple Goal -> Local 8B
        action_log.log_action(
            tool="goal_model_router",
            tier=0,
            args={"goal": goal_text[:80], "complexity": "simple", "routed_to": MODEL_LOCAL_8B},
            decision="approved",
            result_status="SUCCESS",
            source=source
        )
        return MODEL_LOCAL_8B, "Direct single-domain or simple task routed to Local 8B."
