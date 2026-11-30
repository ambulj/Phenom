"""
urgency_estimator.py
Contextual emotion and conversational urgency state estimator for Phenom.
Fuses linguistic cues, user acoustic energy, and active workspace events.
"""

import re
from typing import Optional, Dict, Any, Tuple
from services.backend.schemas.voice_schemas import EmotionState

# Linguistic pattern dictionaries
URGENT_PATTERNS = re.compile(
    r"(?i)\b(urgent|critical|emergency|failed|error|broken|crash|fatal|asap|alert|halt|threat|danger|alarm)\b"
)
CALM_PATTERNS = re.compile(
    r"(?i)\b(relax|calm|breathe|slowly|confused|frustrated|stressed|overwhelmed|step by step|no rush)\b"
)
TRIUMPH_PATTERNS = re.compile(
    r"(?i)\b(congratulations|victory|success|passed|awesome|great job|won|solved|fixed|hooray|perfect)\b"
)
STEALTH_PATTERNS = re.compile(
    r"(?i)\b(whisper|quiet|shh|late night|secret|private|silent|softly)\b"
)
CONCISE_PATTERNS = re.compile(
    r"(?i)\b(brief|tldr|quick|summary|short|concise|bullet points|fast)\b"
)


class UrgencyEstimator:
    """Estimates conversational urgency and emotional state from multi-modal cues."""

    @classmethod
    def estimate_urgency(
        cls,
        text: str,
        user_acoustic_energy: Optional[float] = None,
        workspace_event: Optional[str] = None,
    ) -> float:
        """
        Calculates urgency score [0.0, 1.0].
        Linguistic matches provide strong baseline; high user acoustic energy or build failure escalates score.
        """
        urgency = 0.15  # Default conversational baseline

        # 1. Linguistic keywords
        if text:
            matches = len(URGENT_PATTERNS.findall(text))
            if matches > 0:
                urgency += min(0.60, matches * 0.25)

        # 2. Workspace Event escalation
        if workspace_event:
            ev_lower = workspace_event.strip().lower()
            if any(k in ev_lower for k in ["fail", "error", "security", "breach", "crash"]):
                urgency += 0.40
            elif "warning" in ev_lower:
                urgency += 0.20

        # 3. Acoustic energy boost
        if user_acoustic_energy is not None and user_acoustic_energy > 0.40:
            urgency += 0.20

        return round(float(min(1.0, max(0.0, urgency))), 3)

    @classmethod
    def classify_emotion(
        cls,
        text: str,
        urgency: Optional[float] = None,
        user_acoustic_energy: Optional[float] = None,
        workspace_event: Optional[str] = None,
    ) -> Tuple[EmotionState, float]:
        """
        Classifies interaction into one of 6 EmotionStates and returns (EmotionState, confidence).
        """
        if urgency is None:
            urgency = cls.estimate_urgency(text, user_acoustic_energy, workspace_event)

        # High urgency override
        if urgency >= 0.65:
            return EmotionState.URGENT_CRITICAL, min(1.0, urgency + 0.1)

        # Linguistic matching
        if text:
            if STEALTH_PATTERNS.search(text):
                return EmotionState.WHISPER_STEALTH, 0.85
            if TRIUMPH_PATTERNS.search(text):
                return EmotionState.EXCITED_TRIUMPH, 0.85
            if CALM_PATTERNS.search(text):
                return EmotionState.CALM_REASSURING, 0.80
            if CONCISE_PATTERNS.search(text):
                return EmotionState.CONCISE_FOCUSED, 0.75

        # Workspace context fallback
        if workspace_event:
            ev = workspace_event.lower()
            if "success" in ev or "passed" in ev:
                return EmotionState.EXCITED_TRIUMPH, 0.80
            if "warning" in ev or "review" in ev:
                return EmotionState.CONCISE_FOCUSED, 0.70

        # Default Phenom signature persona
        return EmotionState.WITTY_JARVIS, 0.90
