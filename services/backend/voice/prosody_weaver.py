"""
prosody_weaver.py
Dynamic emotion and prosody synthesis engine for Phenom Voice Studio.
Maps emotional demeanor to acoustic parameters and provides smooth parameter interpolation.
"""

from typing import Dict, Any, Optional, Tuple
from services.backend.schemas.voice_schemas import EmotionState, ProsodyConfig
from services.backend.voice.urgency_estimator import UrgencyEstimator

# Target acoustic profiles per emotion
EMOTION_TARGET_CONFIGS: Dict[EmotionState, ProsodyConfig] = {
    EmotionState.WITTY_JARVIS: ProsodyConfig(
        pitch_shift_hz=5.0,
        rate_multiplier=1.05,
        volume=0.95,
        warmth=0.6,
        breathiness=0.15,
        emphasis_level=0.6,
    ),
    EmotionState.URGENT_CRITICAL: ProsodyConfig(
        pitch_shift_hz=25.0,
        rate_multiplier=1.35,
        volume=1.0,
        warmth=0.2,
        breathiness=0.05,
        emphasis_level=0.85,
    ),
    EmotionState.CALM_REASSURING: ProsodyConfig(
        pitch_shift_hz=-15.0,
        rate_multiplier=0.88,
        volume=0.85,
        warmth=0.9,
        breathiness=0.35,
        emphasis_level=0.3,
    ),
    EmotionState.EXCITED_TRIUMPH: ProsodyConfig(
        pitch_shift_hz=20.0,
        rate_multiplier=1.20,
        volume=1.0,
        warmth=0.7,
        breathiness=0.1,
        emphasis_level=0.9,
    ),
    EmotionState.CONCISE_FOCUSED: ProsodyConfig(
        pitch_shift_hz=0.0,
        rate_multiplier=1.25,
        volume=0.9,
        warmth=0.4,
        breathiness=0.1,
        emphasis_level=0.5,
    ),
    EmotionState.WHISPER_STEALTH: ProsodyConfig(
        pitch_shift_hz=-10.0,
        rate_multiplier=0.90,
        volume=0.4,
        warmth=0.3,
        breathiness=0.85,
        emphasis_level=0.2,
    ),
}


class ProsodyWeaver:
    """Weaves linguistic context and urgency into fine-tuned acoustic prosody configurations."""

    def __init__(self, default_state: EmotionState = EmotionState.WITTY_JARVIS):
        self.current_state = default_state
        self.current_config = EMOTION_TARGET_CONFIGS[default_state].model_copy()
        self.last_urgency = 0.0

    def set_manual_override(self, state: EmotionState, config: ProsodyConfig) -> None:
        """Sets manual prosody config override without running automatic inference."""
        self.current_state = state
        self.current_config = config.model_copy()


    @staticmethod
    def interpolate_prosody(
        current: ProsodyConfig,
        target: ProsodyConfig,
        alpha: float = 0.65,
    ) -> ProsodyConfig:
        """
        Smoothly interpolates acoustic parameters using exponential smoothing factor alpha [0.0, 1.0].
        Eliminates abrupt acoustic jumps between consecutive conversational sentences.
        """
        a = max(0.0, min(1.0, alpha))
        inv_a = 1.0 - a

        return ProsodyConfig(
            pitch_shift_hz=round(current.pitch_shift_hz * inv_a + target.pitch_shift_hz * a, 2),
            rate_multiplier=round(current.rate_multiplier * inv_a + target.rate_multiplier * a, 3),
            volume=round(current.volume * inv_a + target.volume * a, 3),
            warmth=round(current.warmth * inv_a + target.warmth * a, 3),
            breathiness=round(current.breathiness * inv_a + target.breathiness * a, 3),
            emphasis_level=round(current.emphasis_level * inv_a + target.emphasis_level * a, 3),
        )

    def weave_prosody(
        self,
        text: str = "",
        user_acoustic_energy: Optional[float] = None,
        workspace_event: Optional[str] = None,
        explicit_state: Optional[EmotionState] = None,
        smooth: bool = True,
    ) -> Tuple[ProsodyConfig, EmotionState, float]:
        """
        Determines the optimal prosody parameters for an utterance.
        Returns (interpolated_config, emotion_state, urgency_score).
        """
        # 1. Determine State & Urgency
        urgency = UrgencyEstimator.estimate_urgency(
            text,
            user_acoustic_energy=user_acoustic_energy,
            workspace_event=workspace_event,
        )

        if explicit_state:
            state = explicit_state
        else:
            state, _ = UrgencyEstimator.classify_emotion(
                text,
                urgency=urgency,
                user_acoustic_energy=user_acoustic_energy,
                workspace_event=workspace_event,
            )

        # 2. Retrieve Target Config
        target = EMOTION_TARGET_CONFIGS.get(state, EMOTION_TARGET_CONFIGS[EmotionState.WITTY_JARVIS])

        # 3. Dynamic Urgency Pitch/Rate Modifiers (extra micro-boost if urgency > 0.8)
        target_adjusted = target.model_copy()
        if urgency > 0.80 and state == EmotionState.URGENT_CRITICAL:
            target_adjusted.rate_multiplier = min(1.50, target.rate_multiplier + 0.10)
            target_adjusted.pitch_shift_hz = min(50.0, target.pitch_shift_hz + 10.0)

        # 4. Smooth Transition
        if smooth:
            final_config = self.interpolate_prosody(self.current_config, target_adjusted, alpha=0.70)
        else:
            final_config = target_adjusted

        # Update running state
        self.current_state = state
        self.current_config = final_config.model_copy()
        self.last_urgency = urgency
        return final_config, state, urgency

        return final_config, state, urgency
