"""
Phase 68-02: Voice Mic Calibration, Full-Duplex Barge-In, Rule 4 & Local Screen Vision Tests
Covers REQ-6802-1, REQ-6802-2, REQ-6802-3, and REQ-6802-4.
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pytest

from services.backend.safety.guardian import guardian
from services.backend.voice.barge_in_controller import BargeInController
from services.backend.voice.voice_vision_pipeline import (
    answer_screen_question,
    detect_hinglish_or_english,
    route_query_with_rule4,
)
from services.backend.voice.wake_word_hey_phenom import (
    HeyPhenomConfig,
    HeyPhenomONNXScorer,
    calibrate_hey_phenom_from_samples,
)


def test_5_sample_hey_phenom_calibration(tmp_path: Path):
    guardian.resume()
    with pytest.raises(ValueError):
        calibrate_hey_phenom_from_samples([[0.1, 0.2]] * 4, output_path=tmp_path / "fail.onnx")

    samples = [[float(i + 1) * 0.25 + (j % 5) * 0.1 for j in range(64)] for i in range(5)]
    onnx_out = tmp_path / "hey_phenom_cal.onnx"
    res = calibrate_hey_phenom_from_samples(samples, output_path=onnx_out, epochs=30)
    assert res["calibrated"] is True
    assert res["sample_count"] == 5
    assert onnx_out.exists()

    scorer = HeyPhenomONNXScorer(HeyPhenomConfig(model_path=str(onnx_out), threshold=0.5))
    tiled = np.resize(np.asarray(samples[0], dtype=np.float32), 16 * 96)
    tiled = tiled / np.linalg.norm(tiled) * 4.0
    score_res = scorer.score_embedding(tiled.reshape(16, 96))
    assert score_res["detected"] is True


def test_barge_in_under_150ms_and_hinglish_matching():
    guardian.resume()
    ctrl = BargeInController()
    elapsed_ms = ctrl.interrupt_now()
    assert elapsed_ms < 150.0

    assert detect_hinglish_or_english("Yaar mera code check karo") == "hinglish"
    assert detect_hinglish_or_english("Please summarize this file") == "english"


def test_rule4_local_ollama_default_and_nemotron_preview_gate():
    guardian.resume()
    local_dec = route_query_with_rule4("Summarize my private notes")
    assert local_dec.provider == "ollama_local"
    assert local_dec.requires_preview_approval is False

    blocked_dec = route_query_with_rule4("Analyze my tax sheet", prefer_cloud=True, cloud_preview_approved=False)
    assert blocked_dec.provider == "blocked_pending_preview"
    assert blocked_dec.requires_preview_approval is True

    approved_dec = route_query_with_rule4("Analyze my tax sheet", prefer_cloud=True, cloud_preview_approved=True)
    assert approved_dec.provider == "nvidia_cloud"
    assert approved_dec.model == "nvidia/nemotron"


def test_local_screen_qa_and_50_cycle_guardian_sla():
    guardian.resume()
    en_ans = answer_screen_question(
        "What's on my screen?",
        ocr_text="VS Code - main.py line 42",
        active_window="Visual Studio Code",
    )
    assert en_ans["provider"] == "local_ocr_vlm"
    assert en_ans["language"] == "english"
    assert "VS Code - main.py" in en_ans["answer"]

    hi_ans = answer_screen_question(
        "Bhai screen par kya hai batao?",
        ocr_text="Terminal pytest 23 passed",
        active_window="Windows Terminal",
    )
    assert hi_ans["language"] == "hinglish"
    assert "Terminal pytest" in hi_ans["answer"]

    guardian.clear_callbacks()
    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("phase68_02_sla")
        res = answer_screen_question("What's on my screen?", ocr_text="secret")
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert res["halted"] is True
        assert elapsed_ms < 25.0
