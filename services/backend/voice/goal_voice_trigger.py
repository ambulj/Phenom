"""
Phenom Voice Goal Trigger
Handles spoken goal dispatching from Whisper transcription with:
- Ambiguity & confidence scoring gate (confidence < 0.60 or vague command triggers TTS clarification)
- Instantaneous Guardian kill switch verification (< 25ms SLA)
- Full ActionLog auditing per AGENTS.md Rule 2
- Seamless TTS speech feedback
"""

from __future__ import annotations

import re
import uuid
import logging
from typing import Optional, Any
from pydantic import BaseModel

from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.voice.tts import tts_engine, TTSEngine
from services.backend.goals.goal_ws_router import register_active_goal
from services.backend.goals.orchestrator import ReActGoalOrchestrator

logger = logging.getLogger(__name__)

VAGUE_PATTERNS = {
    "do that",
    "fix it",
    "handle something",
    "run that",
    "do it",
    "whatever",
    "something",
    "stuff",
    "start goal",
    "run goal",
    "do something"
}


class VoiceTriggerResult(BaseModel):
    """Result returned after evaluating a spoken goal prompt."""
    accepted: bool
    is_ambiguous: bool
    prompt: str
    clarification_prompt: Optional[str] = None
    goal_id: Optional[str] = None
    error: Optional[str] = None


class VoiceGoalTrigger:
    """Evaluates and triggers autonomous ReAct goals via voice inputs."""

    def __init__(self, tts: Optional[TTSEngine] = None):
        self.tts = tts or tts_engine

    def is_vague(self, prompt: str) -> bool:
        """Determines if the spoken text lacks actionable semantic intent."""
        clean = prompt.strip().lower()
        clean = re.sub(r"[^\w\s]", "", clean).strip()
        if not clean or len(clean) < 4:
            return True
        if clean in VAGUE_PATTERNS:
            return True
        return False

    def handle_voice_prompt(
        self,
        transcription: str,
        confidence: float = 1.0,
        orchestrator: Optional[ReActGoalOrchestrator] = None
    ) -> VoiceTriggerResult:
        """
        Evaluates transcription and confidence.
        If confidence < 0.60 or prompt is vague, speaks a clarification prompt.
        If valid and guardian is active, registers and triggers goal.
        """
        prompt_text = transcription.strip()

        # Check Ambiguity / Low Confidence Gate
        if confidence < 0.60 or self.is_vague(prompt_text):
            clarification = "I didn't quite catch that. Could you clarify what goal you'd like me to execute?"
            if self.tts:
                self.tts.speak(clarification)

            action_log.log_action(
                tool="voice_goal_trigger",
                tier=0,
                args={"transcription": prompt_text, "confidence": confidence},
                decision="denied",
                result_status="AMBIGUOUS",
                source="voice",
                error="Ambiguous or low-confidence transcription."
            )

            return VoiceTriggerResult(
                accepted=False,
                is_ambiguous=True,
                prompt=prompt_text,
                clarification_prompt=clarification,
                goal_id=None,
                error="Voice prompt is ambiguous or confidence score is below 0.60 threshold."
            )

        # Check Guardian E-Stop
        if guardian.is_halted:
            error_msg = "Cannot execute goal. Guardian kill switch is active."
            if self.tts:
                self.tts.speak(error_msg)

            action_log.log_action(
                tool="voice_goal_trigger",
                tier=0,
                args={"transcription": prompt_text, "confidence": confidence},
                decision="denied",
                result_status="FAILED",
                source="voice",
                error="Guardian kill switch is active."
            )

            return VoiceTriggerResult(
                accepted=False,
                is_ambiguous=False,
                prompt=prompt_text,
                error=error_msg
            )

        # Accepted Goal Execution
        goal_id = f"goal-voice-{uuid.uuid4().hex[:6]}"
        orch = orchestrator or ReActGoalOrchestrator()
        register_active_goal(goal_id, orch)

        action_log.log_action(
            tool="voice_goal_trigger",
            tier=0,
            args={"goal_id": goal_id, "transcription": prompt_text, "confidence": confidence},
            decision="approved",
            result_status="SUCCESS",
            source="voice"
        )

        confirm_msg = f"Starting goal: {prompt_text}."
        if self.tts:
            self.tts.speak(confirm_msg)

        return VoiceTriggerResult(
            accepted=True,
            is_ambiguous=False,
            prompt=prompt_text,
            goal_id=goal_id
        )


voice_goal_trigger = VoiceGoalTrigger()
