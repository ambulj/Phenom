"""
test_prosody_weaver.py
Unit tests for Phase 64-02: Conversational Urgency & Contextual Emotion Prosody Weaver.
Verifies urgency scoring, emotion classification, dynamic prosody mapping, and smooth interpolation.
"""

import pytest
from services.backend.schemas.voice_schemas import EmotionState, ProsodyConfig
from services.backend.voice.urgency_estimator import UrgencyEstimator
from services.backend.voice.prosody_weaver import ProsodyWeaver, EMOTION_TARGET_CONFIGS


def test_urgency_estimator_linguistic_and_workspace_scoring():
    # Casual baseline
    u_casual = UrgencyEstimator.estimate_urgency("Good morning, Jarvis. What's on the schedule?")
    assert u_casual < 0.30

    # Urgent keywords
    u_urgent = UrgencyEstimator.estimate_urgency("Critical error! The database server failed and crashed!")
    assert u_urgent >= 0.65

    # Workspace event build failure
    u_build_fail = UrgencyEstimator.estimate_urgency(
        "Build finished.",
        workspace_event="backend_build_failure",
    )
    assert u_build_fail >= 0.50

    # High acoustic energy
    u_loud = UrgencyEstimator.estimate_urgency("Hey Jarvis!", user_acoustic_energy=0.65)
    assert u_loud > u_casual


def test_emotion_classifier_profiles():
    # 1. Urgent Critical
    state1, conf1 = UrgencyEstimator.classify_emotion("Emergency! Fatal crash on production server!")
    assert state1 == EmotionState.URGENT_CRITICAL
    assert conf1 >= 0.70

    # 2. Excited Triumph
    state2, conf2 = UrgencyEstimator.classify_emotion("Awesome! We won the deal, all tests passed!")
    assert state2 == EmotionState.EXCITED_TRIUMPH
    assert conf2 >= 0.75

    # 3. Calm Reassuring
    state3, conf3 = UrgencyEstimator.classify_emotion("I'm feeling really stressed and overwhelmed, slow down.")
    assert state3 == EmotionState.CALM_REASSURING
    assert conf3 >= 0.75

    # 4. Whisper Stealth
    state4, conf4 = UrgencyEstimator.classify_emotion("Quiet now, whisper softly, it's late night.")
    assert state4 == EmotionState.WHISPER_STEALTH
    assert conf4 >= 0.80

    # 5. Concise Focused
    state5, conf5 = UrgencyEstimator.classify_emotion("Give me the quick tldr bullet points summary.")
    assert state5 == EmotionState.CONCISE_FOCUSED
    assert conf5 >= 0.70

    # 6. Default Witty Jarvis
    state6, conf6 = UrgencyEstimator.classify_emotion("Jarvis, what do you think about quantum entanglement?")
    assert state6 == EmotionState.WITTY_JARVIS
    assert conf6 >= 0.80


def test_prosody_weaver_target_configs():
    # Verify baseline Jarvis is crisp with slightly elevated rate
    jarvis_cfg = EMOTION_TARGET_CONFIGS[EmotionState.WITTY_JARVIS]
    assert jarvis_cfg.rate_multiplier >= 1.0
    assert jarvis_cfg.pitch_shift_hz >= 0.0

    # Urgent should have fast rate and high pitch shift
    urgent_cfg = EMOTION_TARGET_CONFIGS[EmotionState.URGENT_CRITICAL]
    assert urgent_cfg.rate_multiplier > jarvis_cfg.rate_multiplier
    assert urgent_cfg.pitch_shift_hz > jarvis_cfg.pitch_shift_hz

    # Calm should have lower pitch and slower rate
    calm_cfg = EMOTION_TARGET_CONFIGS[EmotionState.CALM_REASSURING]
    assert calm_cfg.rate_multiplier < 1.0
    assert calm_cfg.pitch_shift_hz < 0.0
    assert calm_cfg.warmth >= 0.8


def test_prosody_weaver_smooth_interpolation():
    c1 = ProsodyConfig(pitch_shift_hz=0.0, rate_multiplier=1.0, volume=0.8)
    c2 = ProsodyConfig(pitch_shift_hz=30.0, rate_multiplier=1.4, volume=1.0)

    # 50% interpolation
    mid = ProsodyWeaver.interpolate_prosody(c1, c2, alpha=0.5)
    assert mid.pitch_shift_hz == 15.0
    assert abs(mid.rate_multiplier - 1.2) < 0.01
    assert abs(mid.volume - 0.9) < 0.01


def test_prosody_weaver_explicit_state_override():
    weaver = ProsodyWeaver()
    cfg, state, urg = weaver.weave_prosody(
        "Normal neutral prompt",
        explicit_state=EmotionState.WHISPER_STEALTH,
        smooth=False,
    )
    assert state == EmotionState.WHISPER_STEALTH
    assert cfg.volume <= 0.5
    assert cfg.breathiness >= 0.7


def test_consecutive_utterance_state_tracking():
    weaver = ProsodyWeaver()

    # Utterance 1: Calm conversation
    cfg1, s1, _ = weaver.weave_prosody("Take your time, breathe and relax.")
    assert s1 == EmotionState.CALM_REASSURING
    assert cfg1.pitch_shift_hz < 0.0

    # Utterance 2: Sudden emergency
    cfg2, s2, _ = weaver.weave_prosody("Security breach alert! Threat detected!")
    assert s2 == EmotionState.URGENT_CRITICAL
    # Thanks to smooth interpolation, pitch rises towards +25 but doesn't instantly snap discontinuously
    assert cfg2.pitch_shift_hz > cfg1.pitch_shift_hz
    assert cfg2.rate_multiplier > cfg1.rate_multiplier
