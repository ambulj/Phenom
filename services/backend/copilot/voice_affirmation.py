"""
Phenom Proactive Copilot Voice Affirmation Handler
Evaluates spoken voice inputs when an ambient suggestion banner is active with:
- Spoken affirmation detection ("yes", "accept", "proceed", "do it", "please do")
- Spoken rejection / dismissal detection ("no", "dismiss", "cancel", "never mind")
- Ambiguity & confidence scoring gate (confidence < 0.60 ignored or clarified)
- Guardian kill switch verification (< 25ms SLA)
- Full ActionLog auditing per AGENTS.md Rule 2 & SAFETY.md Section 142
"""

from __future__ import annotations

import re
import time
import logging
from typing import Optional, Dict, Any, Set
from pydantic import BaseModel

from services.backend.copilot.copilot_ws_router import (
    get_active_suggestion,
    dismiss_suggestion
)
from services.backend.copilot.handoff_manager import HandoffManager, handoff_manager as default_handoff_mgr, HandoffResult
from services.backend.voice.tts import tts_engine, TTSEngine
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)

AFFIRMATIVE_KEYWORDS: Set[str] = {
    "yes", "yeah", "yep", "sure", "accept", "proceed", "do it",
    "please do", "confirm", "go ahead", "run it", "start it",
    "sounds good", "lets do it", "let's do it", "execute", "start goal", "okay", "ok"
}

REJECTION_KEYWORDS: Set[str] = {
    "no", "nah", "nope", "dismiss", "cancel", "stop", "never mind",
    "nevermind", "ignore", "dont do that", "don't do that", "leave it"
}


class VoiceAffirmationResult(BaseModel):
    """Result returned after evaluating spoken affirmation or rejection."""
    handled: bool
    action: str  # "accepted", "rejected", "ignored", "low_confidence", "guardian_halted"
    suggestion_id: Optional[str] = None
    transcript: str
    confidence: float
    handoff_result: Optional[HandoffResult] = None
    error: Optional[str] = None


class VoiceAffirmationHandler:
    """Evaluates verbal affirmation or rejection while proactive banner is active."""

    def __init__(
        self,
        handoff_mgr: Optional[HandoffManager] = None,
        tts: Optional[TTSEngine] = None
    ):
        self.handoff_manager = handoff_mgr or default_handoff_mgr
        self.tts = tts or tts_engine

    def is_affirmation(self, transcript: str) -> bool:
        """Determines if the spoken transcript conveys affirmation."""
        clean = transcript.strip().lower()
        clean = re.sub(r"[^\w\s]", "", clean).strip()
        if not clean:
            return False
        if clean in AFFIRMATIVE_KEYWORDS:
            return True
        tokens = set(clean.split())
        return bool(tokens.intersection(AFFIRMATIVE_KEYWORDS))

    def is_rejection(self, transcript: str) -> bool:
        """Determines if the spoken transcript conveys rejection or dismissal."""
        clean = transcript.strip().lower()
        clean = re.sub(r"[^\w\s]", "", clean).strip()
        if not clean:
            return False
        if clean in REJECTION_KEYWORDS:
            return True
        tokens = set(clean.split())
        return bool(tokens.intersection(REJECTION_KEYWORDS))

    async def handle_voice_input(
        self,
        transcript: str,
        confidence: float = 1.0,
        speak_feedback: bool = False
    ) -> VoiceAffirmationResult:
        """
        Processes voice transcript when a suggestion banner is actively displayed.
        """
        # 1. Guardian Check (< 25ms SLA)
        if guardian.is_halted:
            action_log.log_action(
                tool="voice_affirmation",
                tier=0,
                args={"transcript": transcript[:80], "confidence": confidence},
                decision="denied",
                result_status="FAILED",
                source="voice",
                error="Guardian kill switch is active."
            )
            return VoiceAffirmationResult(
                handled=False,
                action="guardian_halted",
                transcript=transcript,
                confidence=confidence,
                error="Guardian kill switch is active."
            )

        # 2. Check Active Suggestion
        active = get_active_suggestion()
        if not active:
            return VoiceAffirmationResult(
                handled=False,
                action="ignored",
                transcript=transcript,
                confidence=confidence,
                error="No active proactive suggestion."
            )

        suggestion_id = active.get("suggestion_id", "")
        goal_title = active.get("goal_title", "proactive goal")

        # 3. Ambiguity & Confidence Gate (< 0.60 ignored)
        if confidence < 0.60:
            logger.debug(f"Voice affirmation confidence {confidence:.2f} < 0.60 threshold. Ignored.")
            return VoiceAffirmationResult(
                handled=False,
                action="low_confidence",
                suggestion_id=suggestion_id,
                transcript=transcript,
                confidence=confidence
            )

        # 4. Check for Affirmation
        if self.is_affirmation(transcript):
            handoff_res = await self.handoff_manager.accept_suggestion(
                suggestion_id=suggestion_id,
                background=True
            )
            if speak_feedback and self.tts:
                self.tts.speak(f"Starting {goal_title}.")

            action_log.log_action(
                tool="voice_affirmation",
                tier=0,
                args={"transcript": transcript, "suggestion_id": suggestion_id, "action": "accepted"},
                decision="approved",
                result_status="SUCCESS",
                source="voice"
            )
            return VoiceAffirmationResult(
                handled=True,
                action="accepted",
                suggestion_id=suggestion_id,
                transcript=transcript,
                confidence=confidence,
                handoff_result=handoff_res
            )

        # 5. Check for Rejection
        if self.is_rejection(transcript):
            await dismiss_suggestion(suggestion_id=suggestion_id, reason="voice_rejected")
            if speak_feedback and self.tts:
                self.tts.speak("Dismissed.")

            action_log.log_action(
                tool="voice_affirmation",
                tier=0,
                args={"transcript": transcript, "suggestion_id": suggestion_id, "action": "rejected"},
                decision="approved",
                result_status="SUCCESS",
                source="voice"
            )
            return VoiceAffirmationResult(
                handled=True,
                action="rejected",
                suggestion_id=suggestion_id,
                transcript=transcript,
                confidence=confidence
            )

        # 6. Unrelated speech: Ignored
        return VoiceAffirmationResult(
            handled=False,
            action="ignored",
            suggestion_id=suggestion_id,
            transcript=transcript,
            confidence=confidence
        )


voice_affirmation_handler = VoiceAffirmationHandler()
