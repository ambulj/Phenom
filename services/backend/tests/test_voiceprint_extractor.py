"""
test_voiceprint_extractor.py
Unit tests for Phase 64-01: Voiceprint Embedding Extraction & Sovereign Timbre Cloner.
Verifies acoustic feature extraction, Rule 8 anti-checkout enforcement, encrypted storage,
Guardian halt SLA, and ActionLog auditing.
"""

import time
import numpy as np
import pytest
from services.backend.schemas.voice_schemas import (
    VoiceprintProfile,
    AcousticFeatures,
    EmotionState,
)
from services.backend.voice.voiceprint_extractor import (
    VoiceprintExtractor,
    Rule8ViolationError,
)
from services.backend.voice.voiceprint_storage import VoiceprintStorage
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


def generate_synthetic_audio(duration_s: float, freq_hz: float = 130.0, sample_rate: int = 22050) -> np.ndarray:
    """Generates synthetic harmonic audio PCM buffer for testing."""
    t = np.linspace(0, duration_s, int(duration_s * sample_rate), endpoint=False)
    # Fundamental + 2 harmonics
    audio = (
        0.6 * np.sin(2 * np.pi * freq_hz * t)
        + 0.3 * np.sin(2 * np.pi * 2 * freq_hz * t)
        + 0.1 * np.sin(2 * np.pi * 3 * freq_hz * t)
    )
    return audio.astype(np.float32)


def test_voice_schemas_serialization():
    features = AcousticFeatures(
        fundamental_freq_hz=125.5,
        spectral_centroid_hz=1450.0,
        spectral_rolloff_hz=2800.0,
        energy_rms=0.15,
        formant_ratios=[0.4, 0.4, 0.2],
        mfcc_bands=[0.1] * 8,
    )
    profile = VoiceprintProfile(
        profile_id="prof-123",
        name="Jarvis_Warm_Baritone",
        created_at=time.time(),
        sample_duration_s=3.5,
        sample_rate=22050,
        features=features,
        embedding_vector=[0.05] * 64,
    )
    dumped = profile.model_dump()
    assert dumped["name"] == "Jarvis_Warm_Baritone"
    assert dumped["features"]["fundamental_freq_hz"] == 125.5
    reconstructed = VoiceprintProfile(**dumped)
    assert reconstructed.profile_id == "prof-123"


def test_voiceprint_extraction_from_pcm(tmp_path):
    storage = VoiceprintStorage(db_path=str(tmp_path / "vp.db"))
    extractor = VoiceprintExtractor(storage=storage)

    # 3.5s synthetic audio with 140 Hz pitch
    audio = generate_synthetic_audio(duration_s=3.5, freq_hz=140.0, sample_rate=22050)

    # 1. Feature extraction latency SLA (< 50ms)
    t0 = time.perf_counter()
    features = extractor.extract_features(audio, sample_rate=22050)
    t_extract_ms = (time.perf_counter() - t0) * 1000.0

    assert features is not None
    assert features.energy_rms > 0.0
    assert 120.0 <= features.fundamental_freq_hz <= 160.0
    assert t_extract_ms < 50.0, f"Extraction took {t_extract_ms:.2f}ms (> 50ms SLA)"

    # 2. Complete profile creation
    profile = extractor.create_profile_from_pcm(
        name="Jarvis_Acoustic_Baseline",
        audio_samples=audio,
        sample_rate=22050,
    )
    assert profile is not None
    assert profile.name == "Jarvis_Acoustic_Baseline"
    assert profile.sample_duration_s == 3.5
    assert len(profile.embedding_vector) == 64


def test_voiceprint_minimum_sample_duration_enforced(tmp_path):
    storage = VoiceprintStorage(db_path=str(tmp_path / "dur.db"))
    extractor = VoiceprintExtractor(storage=storage)

    # 1.5s audio (violates >= 3.0s requirement)
    short_audio = generate_synthetic_audio(duration_s=1.5, freq_hz=130.0)

    with pytest.raises(ValueError) as exc:
        extractor.create_profile_from_pcm("Too_Short_Profile", short_audio)
    assert "below required minimum of 3.0s" in str(exc.value)


def test_rule8_anti_checkout_enforcement(tmp_path):
    storage = VoiceprintStorage(db_path=str(tmp_path / "rule8.db"))
    extractor = VoiceprintExtractor(storage=storage)
    valid_audio = generate_synthetic_audio(duration_s=3.2)

    # Rule 8: Never allow payment / checkout references in voice cloner
    with pytest.raises(Rule8ViolationError) as exc1:
        extractor.create_profile_from_pcm("Stripe_Payment_Cloner", valid_audio)
    assert "Rule 8 Violation" in str(exc1.value)

    with pytest.raises(Rule8ViolationError) as exc2:
        extractor.create_profile_from_pcm("Valid_Name", valid_audio, metadata={"intent": "auto checkout order"})
    assert "Rule 8 Violation" in str(exc2.value)


def test_voiceprint_storage_crud_and_active_toggle(tmp_path):
    storage = VoiceprintStorage(db_path=str(tmp_path / "crud.db"))
    extractor = VoiceprintExtractor(storage=storage)

    audio1 = generate_synthetic_audio(duration_s=3.0, freq_hz=120.0)
    audio2 = generate_synthetic_audio(duration_s=3.0, freq_hz=160.0)

    p1 = extractor.create_profile_from_pcm("Voice_Alpha", audio1)
    p2 = extractor.create_profile_from_pcm("Voice_Beta", audio2)

    assert storage.count_profiles() == 2

    # Toggle active
    assert storage.set_active_profile(p1.profile_id) is True
    active = storage.get_active_profile()
    assert active is not None
    assert active.profile_id == p1.profile_id

    # Switch active
    assert storage.set_active_profile(p2.profile_id) is True
    active_new = storage.get_active_profile()
    assert active_new is not None
    assert active_new.profile_id == p2.profile_id

    # Delete
    assert storage.delete_profile(p1.profile_id) is True
    assert storage.count_profiles() == 1


def test_voiceprint_guardian_kill_switch_halts_extraction(tmp_path):
    storage = VoiceprintStorage(db_path=str(tmp_path / "halt.db"))
    extractor = VoiceprintExtractor(storage=storage)
    audio = generate_synthetic_audio(duration_s=3.1)

    t_start = time.perf_counter()
    guardian.trigger()
    is_halted = guardian.is_halted
    t_halt_ms = (time.perf_counter() - t_start) * 1000.0

    try:
        assert is_halted is True
        assert t_halt_ms < 25.0, f"Guardian halt check took {t_halt_ms:.2f}ms (> 25ms SLA)"

        with pytest.raises(RuntimeError) as exc:
            extractor.create_profile_from_pcm("Halted_Voice", audio)
        assert "Guardian emergency stop engaged" in str(exc.value)
    finally:
        guardian.resume()

    # Allowed after resume
    resumed = extractor.create_profile_from_pcm("Resumed_Voice", audio)
    assert resumed is not None
    assert resumed.name == "Resumed_Voice"


def test_action_log_auditing_omits_audio_bytes(tmp_path):
    storage = VoiceprintStorage(db_path=str(tmp_path / "audit.db"))
    extractor = VoiceprintExtractor(storage=storage)
    audio = generate_synthetic_audio(duration_s=3.2, freq_hz=135.0)

    profile = extractor.create_profile_from_pcm("Audited_Voice", audio)
    assert profile is not None

    recent_entries = action_log.list_entries(limit=10)
    vp_entries = [e for e in recent_entries if e.get("tool") == "voiceprint_extractor"]
    assert len(vp_entries) > 0

    latest = vp_entries[0]
    raw_args = latest.get("arguments_redacted", "{}")
    import json
    details = json.loads(raw_args)

    assert details.get("name") == "Audited_Voice"
    assert details.get("duration_s") == 3.2

    # Check Rule 11: Never log raw audio bytes
    log_dump = str(latest)
    assert "audio_samples" not in log_dump
    assert "pcm_bytes" not in log_dump
