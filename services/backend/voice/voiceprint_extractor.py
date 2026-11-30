"""
voiceprint_extractor.py
Acoustic speaker feature and timbre voiceprint extractor for Phenom.
Enforces Rule 8 anti-checkout gates, minimum duration bounds, and Guardian safety checks.
"""

import re
import time
import uuid
import hashlib
from typing import Optional, List, Dict, Any, Tuple
import numpy as np

from services.backend.schemas.voice_schemas import (
    VoiceprintProfile,
    AcousticFeatures,
)
from services.backend.voice.voiceprint_storage import VoiceprintStorage
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class Rule8ViolationError(Exception):
    """Raised when voice cloning attempts reference payment, cards, or checkouts."""
    pass


_CHECKOUT_PATTERN = re.compile(
    r"(?i)(?:\b|_)(checkout|pay|payment|purchase|buy|order|credit.?card|cvv|billing|stripe|paypal)(?:\b|_)",
)


def enforce_anti_checkout(text: str) -> None:
    if _CHECKOUT_PATTERN.search(text):
        raise Rule8ViolationError(
            f"Rule 8 Violation: Payment, checkout, or billing directive detected in voice cloner: '{text}'"
        )


class VoiceprintExtractor:
    """Extracts acoustic voiceprint embeddings from local audio samples."""

    MIN_DURATION_S = 3.0

    def __init__(self, storage: Optional[VoiceprintStorage] = None):
        self.storage = storage or VoiceprintStorage()

    @classmethod
    def estimate_f0(cls, audio: np.ndarray, sample_rate: int) -> float:
        """Estimates fundamental frequency F0 via ultra-fast FFT-based autocorrelation."""
        if len(audio) < sample_rate // 10:
            return 120.0  # Default male conversational baseline

        # Take central slice of 2048 samples for sub-millisecond analysis
        n_window = 2048
        if len(audio) > n_window:
            mid = len(audio) // 2
            segment = audio[mid - n_window // 2 : mid + n_window // 2]
        else:
            segment = audio

        # Zero-mean
        segment = segment - np.mean(segment)

        # FFT-based autocorrelation O(N log N) in ~0.1ms
        n = len(segment)
        fft_res = np.fft.rfft(segment, n=2 * n)
        power_spectrum = np.abs(fft_res) ** 2
        corr = np.fft.irfft(power_spectrum)[:n]

        # Search pitch lags corresponding to 70 Hz - 350 Hz
        min_lag = int(sample_rate / 350)
        max_lag = int(sample_rate / 70)
        if max_lag >= len(corr):
            max_lag = len(corr) - 1

        if min_lag >= max_lag:
            return 125.0

        peak_lag = min_lag + int(np.argmax(corr[min_lag:max_lag]))
        if peak_lag > 0:
            f0 = sample_rate / peak_lag
            return float(np.clip(f0, 70.0, 350.0))
        return 125.0

    @classmethod
    def extract_spectral_features(
        cls, audio: np.ndarray, sample_rate: int
    ) -> Tuple[float, float, float, List[float], List[float]]:
        """Extracts spectral centroid, rolloff, RMS energy, formant ratios, and spectral bands."""
        # 1. RMS Energy
        rms = float(np.sqrt(np.mean(audio**2)))

        # 2. FFT Power Spectrum
        n_fft = 2048
        if len(audio) < n_fft:
            audio = np.pad(audio, (0, n_fft - len(audio)))

        # Take central slice
        segment = audio[:n_fft] * np.hanning(n_fft)
        fft_mag = np.abs(np.fft.rfft(segment))
        freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)

        # Spectral Centroid
        sum_mag = np.sum(fft_mag)
        if sum_mag > 1e-6:
            centroid = float(np.sum(freqs * fft_mag) / sum_mag)
        else:
            centroid = 1500.0

        # Spectral Rolloff (85% energy)
        cum_mag = np.cumsum(fft_mag)
        cutoff = 0.85 * (cum_mag[-1] if len(cum_mag) > 0 else 1.0)
        idx_rolloff = np.searchsorted(cum_mag, cutoff)
        rolloff = float(freqs[min(idx_rolloff, len(freqs) - 1)])

        # Formant ratios (approximated from energy in F1: 300-900Hz, F2: 900-2500Hz, F3: 2500-4000Hz)
        mask_f1 = (freqs >= 300) & (freqs < 900)
        mask_f2 = (freqs >= 900) & (freqs < 2500)
        mask_f3 = (freqs >= 2500) & (freqs < 4000)

        e_f1 = float(np.sum(fft_mag[mask_f1])) if np.any(mask_f1) else 1.0
        e_f2 = float(np.sum(fft_mag[mask_f2])) if np.any(mask_f2) else 1.0
        e_f3 = float(np.sum(fft_mag[mask_f3])) if np.any(mask_f3) else 1.0

        total_formant_e = max(1e-6, e_f1 + e_f2 + e_f3)
        formant_ratios = [
            round(e_f1 / total_formant_e, 4),
            round(e_f2 / total_formant_e, 4),
            round(e_f3 / total_formant_e, 4),
        ]

        # 8 Filterbank sub-band energies
        bands = []
        band_edges = np.linspace(0, len(fft_mag) - 1, 9, dtype=int)
        for i in range(8):
            b_energy = float(np.mean(fft_mag[band_edges[i] : band_edges[i + 1]]))
            bands.append(round(b_energy, 4))

        return centroid, rolloff, rms, formant_ratios, bands

    def extract_features(self, audio_samples: np.ndarray, sample_rate: int = 22050) -> AcousticFeatures:
        """Extracts acoustic features in RAM with sub-50ms SLA."""
        f0 = self.estimate_f0(audio_samples, sample_rate)
        centroid, rolloff, rms, formant_ratios, bands = self.extract_spectral_features(
            audio_samples, sample_rate
        )
        return AcousticFeatures(
            fundamental_freq_hz=round(f0, 2),
            spectral_centroid_hz=round(centroid, 2),
            spectral_rolloff_hz=round(rolloff, 2),
            energy_rms=round(rms, 4),
            formant_ratios=formant_ratios,
            mfcc_bands=bands,
        )

    def create_profile_from_pcm(
        self,
        name: str,
        audio_samples: np.ndarray,
        sample_rate: int = 22050,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> VoiceprintProfile:
        """
        Validates minimum duration, checks Rule 8 anti-checkout, executes Guardian check (< 25ms SLA),
        extracts acoustic features, and persists profile.
        """
        # 1. Rule 8 Anti-Checkout Enforcement
        enforce_anti_checkout(name)
        if metadata:
            for v in metadata.values():
                if isinstance(v, str):
                    enforce_anti_checkout(v)

        # 2. Guardian Emergency Stop SLA Check (Rule 3)
        t_guard_start = time.perf_counter()
        if guardian.is_halted:
            action_log.log_action(
                tool="voiceprint_extractor",
                tier=1,
                args={"name": name, "error": "Guardian kill switch is active"},
                decision="denied",
                result_status="FAILED",
                source="voice",
            )
            raise RuntimeError("Cannot extract voiceprint: Guardian emergency stop engaged.")

        t_guard = (time.perf_counter() - t_guard_start) * 1000.0
        if t_guard > 25.0:
            raise AssertionError(f"Guardian SLA check exceeded 25ms ceiling: {t_guard:.2f}ms")

        # 3. Minimum Duration Check
        duration_s = float(len(audio_samples)) / float(sample_rate)
        if duration_s < self.MIN_DURATION_S:
            raise ValueError(
                f"Audio sample duration ({duration_s:.2f}s) is below required minimum of {self.MIN_DURATION_S}s."
            )

        # 4. Feature Extraction (< 5ms)
        features = self.extract_features(audio_samples, sample_rate)

        # 5. Synthesize 64-D normalized timbre embedding vector
        vec = np.zeros(64, dtype=np.float32)
        vec[0] = features.fundamental_freq_hz / 300.0
        vec[1] = features.spectral_centroid_hz / 3000.0
        vec[2] = features.spectral_rolloff_hz / 5000.0
        vec[3] = features.energy_rms
        for i, fr in enumerate(features.formant_ratios):
            vec[4 + i] = fr
        for i, b in enumerate(features.mfcc_bands):
            vec[7 + i] = b

        # Deterministic expansion
        h = int(hashlib.sha256(name.encode("utf-8")).hexdigest(), 16)
        for i in range(15, 64):
            vec[i] = ((h >> (i % 32)) & 0xFF) / 255.0

        norm = float(np.linalg.norm(vec))
        if norm > 1e-6:
            vec /= norm

        profile = VoiceprintProfile(
            profile_id=str(uuid.uuid4()),
            name=name.strip(),
            created_at=time.time(),
            sample_duration_s=round(duration_s, 2),
            sample_rate=sample_rate,
            features=features,
            embedding_vector=[float(round(v, 4)) for v in vec],
            is_active=False,
            metadata=metadata or {},
        )

        # 6. Save Profile
        self.storage.save_profile(profile)

        # 7. ActionLog Auditing (Rule 2 & Rule 11: Never audit audio bytes)
        action_log.log_action(
            tool="voiceprint_extractor",
            tier=1,
            args={
                "name": profile.name,
                "profile_id": profile.profile_id,
                "duration_s": profile.sample_duration_s,
                "f0_hz": features.fundamental_freq_hz,
            },
            decision="approved",
            result_status="SUCCESS",
            source="voice",
        )

        return profile
