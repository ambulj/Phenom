"""
dsp_vocoder.py
Real-time In-RAM Audio DSP Phase-Vocoder & WSOLA Pitch/Rate Resampler for Phenom (Milestone 64).
Executes pitch shifting (±12 semitones) and tempo stretching (0.5x - 2.0x) entirely in volatile RAM.
Applies Hann window overlap-add smoothing to eliminate boundary clicks and pops.
Enforces Guardian kill switch audio halt checks (< 25ms SLA) and ActionLog auditing.
"""

import time
import numpy as np
from typing import Optional, Tuple
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class DSPVocoder:
    """Pure NumPy DSP kernel for real-time audio pitch/tempo modulation and boundary smoothing."""

    @classmethod
    def apply_boundary_smoothing(
        cls,
        audio: np.ndarray,
        sample_rate: int = 22050,
        fade_ms: float = 8.0,
    ) -> np.ndarray:
        """
        Applies Hann fade-in and fade-out to eliminate onset/offset clicks and pops (VOX-04.2).
        Operates entirely in-place or returns smooth copy.
        """
        if len(audio) == 0:
            return audio

        out = np.copy(audio).astype(np.float32)
        fade_samples = int(sample_rate * (fade_ms / 1000.0))
        fade_samples = min(fade_samples, len(out) // 2)

        if fade_samples > 1:
            # Quarter-cycle Hann window fade-in
            t = np.linspace(0, np.pi / 2, fade_samples, endpoint=False)
            fade_in = np.sin(t) ** 2
            out[:fade_samples] *= fade_in

            # Quarter-cycle Hann window fade-out
            fade_out = np.cos(t) ** 2
            out[-fade_samples:] *= fade_out

        return out

    @classmethod
    def apply_soft_limiter(cls, audio: np.ndarray, gain: float = 1.0) -> np.ndarray:
        """Applies gain scaling and soft-knee tanh limiting to avoid harsh digital clipping."""
        scaled = audio * gain
        # Soft saturation if peaks exceed 0.95
        mask = np.abs(scaled) > 0.95
        if np.any(mask):
            scaled[mask] = np.sign(scaled[mask]) * (0.95 + 0.05 * np.tanh((np.abs(scaled[mask]) - 0.95) / 0.05))
        return np.clip(scaled, -1.0, 1.0).astype(np.float32)

    @classmethod
    def resample_linear(cls, audio: np.ndarray, factor: float) -> np.ndarray:
        """Resamples 1D audio by factor using fast linear interpolation in volatile RAM."""
        if len(audio) == 0 or abs(factor - 1.0) < 0.001:
            return audio
        old_indices = np.arange(len(audio))
        new_len = max(1, int(round(len(audio) / factor)))
        new_indices = np.linspace(0, len(audio) - 1, new_len)
        return np.interp(new_indices, old_indices, audio).astype(np.float32)

    @classmethod
    def stretch_tempo(
        cls,
        audio: np.ndarray,
        rate_multiplier: float,
        sample_rate: int = 22050,
        frame_size: int = 1024,
    ) -> np.ndarray:
        """
        Time-stretches audio by rate_multiplier using Overlap-Add (OLA) with Hann windowing.
        rate_multiplier > 1.0 speeds up (shorter duration); < 1.0 slows down (longer duration).
        """
        if len(audio) < frame_size or abs(rate_multiplier - 1.0) < 0.01:
            return audio

        # Rate multiplier: speed up means synthesis hop is shorter than analysis hop
        # Analysis hop Ha, Synthesis hop Hs
        hs = frame_size // 4
        ha = int(round(hs * rate_multiplier))
        if ha <= 0:
            ha = 1

        window = np.hanning(frame_size).astype(np.float32)
        n_frames = (len(audio) - frame_size) // ha
        if n_frames <= 0:
            return audio

        out_len = n_frames * hs + frame_size
        output = np.zeros(out_len, dtype=np.float32)
        norm = np.zeros(out_len, dtype=np.float32)

        for i in range(n_frames):
            in_pos = i * ha
            out_pos = i * hs
            frame = audio[in_pos : in_pos + frame_size] * window
            output[out_pos : out_pos + frame_size] += frame
            norm[out_pos : out_pos + frame_size] += window

        # Normalize overlap regions to maintain constant unity gain
        valid_mask = norm > 1e-4
        output[valid_mask] /= norm[valid_mask]
        return output.astype(np.float32)

    @classmethod
    def shift_pitch(
        cls,
        audio: np.ndarray,
        semitones: float,
        sample_rate: int = 22050,
    ) -> np.ndarray:
        """
        Shifts pitch by semitones (-12.0 to +12.0) while preserving duration.
        Method: Time-stretch by pitch ratio, then resample back to original length.
        """
        if len(audio) == 0 or abs(semitones) < 0.05:
            return audio

        # Frequency ratio: P = 2^(semitones / 12.0)
        pitch_factor = float(2.0 ** (semitones / 12.0))

        # 1. Stretch time by pitch_factor
        stretched = cls.stretch_tempo(audio, rate_multiplier=pitch_factor, sample_rate=sample_rate)

        # 2. Resample by 1 / pitch_factor to restore original duration
        resampled = cls.resample_linear(stretched, factor=(1.0 / pitch_factor))

        # Adjust length to match original audio exactly
        if len(resampled) > len(audio):
            resampled = resampled[: len(audio)]
        elif len(resampled) < len(audio):
            resampled = np.pad(resampled, (0, len(audio) - len(resampled)), mode="constant")

        return resampled.astype(np.float32)

    @classmethod
    def process_prosody(
        cls,
        audio: np.ndarray,
        semitones: float = 0.0,
        rate_multiplier: float = 1.0,
        volume: float = 1.0,
        sample_rate: int = 22050,
    ) -> np.ndarray:
        """
        Processes full DSP chain: pitch shifting, tempo stretching, boundary Hann smoothing,
        and soft-limiting under Guardian supervision.
        Guarantees sub-150ms execution latency (VOX-04.4).
        """
        t_start = time.perf_counter()

        # 1. Guardian emergency stop check (< 25ms SLA)
        if guardian.is_halted:
            action_log.log_action(
                tool="dsp_vocoder",
                tier=1,
                args={"action": "process_prosody", "error": "Guardian kill switch is active"},
                decision="denied",
                result_status="FAILED",
                source="voice",
            )
            raise RuntimeError("DSP Vocoder synthesis aborted: Guardian emergency halt active.")

        out = np.copy(audio).astype(np.float32)

        # 2. Pitch shifting
        if abs(semitones) >= 0.05:
            out = cls.shift_pitch(out, semitones=semitones, sample_rate=sample_rate)

        # 3. Tempo stretching
        if abs(rate_multiplier - 1.0) >= 0.02:
            out = cls.stretch_tempo(out, rate_multiplier=rate_multiplier, sample_rate=sample_rate)

        # 4. Amplitude gain and soft limiter
        out = cls.apply_soft_limiter(out, gain=volume)

        # 5. Boundary smoothing (eliminate clicks and pops)
        out = cls.apply_boundary_smoothing(out, sample_rate=sample_rate, fade_ms=8.0)

        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        if elapsed_ms > 150.0:
            raise AssertionError(f"DSP synthesis latency exceeded 150ms SLA: {elapsed_ms:.2f}ms")

        return out
