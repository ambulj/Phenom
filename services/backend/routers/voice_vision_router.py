"""Voice, Wake-Word Calibration, Local Screen Vision & Ergonomics Router (Phase 71-02)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["voice_vision"])


class WakeWordCalibratePayload(BaseModel):
    samples: List[List[float]]


class ScreenQAPayload(BaseModel):
    question: str
    ocr_text: Optional[str] = None
    active_window: Optional[str] = None


@router.post("/api/voice/wake-word/calibrate")
async def calibrate_wake_word_endpoint(payload: WakeWordCalibratePayload):
    """Fine-tunes local hey_phenom.onnx from 5+ mic samples (Phase 68-02)."""
    from services.backend.voice.wake_word_hey_phenom import calibrate_hey_phenom_from_samples

    return calibrate_hey_phenom_from_samples(payload.samples)


@router.post("/api/vision/screen-qa")
async def screen_qa_endpoint(payload: ScreenQAPayload):
    """100% local screen OCR/VLM Q&A endpoint (Phase 68-02)."""
    from services.backend.voice.voice_vision_pipeline import answer_screen_question

    return answer_screen_question(
        question=payload.question,
        ocr_text=payload.ocr_text,
        active_window=payload.active_window,
    )


@router.get("/api/ergonomics/status")
async def get_ergonomics_status(active_process: Optional[str] = None):
    """Returns quiet hours status and custom Hey Phenom wake-word readiness (Phase 67-02)."""
    from services.backend.ergonomics.daily_driver import QuietHoursPolicy
    from services.backend.voice.wake_word_hey_phenom import DEFAULT_MODEL_PATH

    quiet = QuietHoursPolicy().evaluate(active_process=active_process)
    return {
        "quiet_hours": quiet.model_dump(),
        "hey_phenom_onnx_ready": DEFAULT_MODEL_PATH.exists(),
        "hey_phenom_onnx_path": str(DEFAULT_MODEL_PATH),
    }


@router.post("/api/ergonomics/retention/purge")
async def run_ergonomics_retention_purge(days: int = 7):
    """Enforces 7-day SQLCipher clipboard and visual OCR retention purge (Phase 67-02)."""
    from services.backend.clipboard.clipboard_storage import ClipboardStorage
    from services.backend.ergonomics.daily_driver import enforce_7_day_retention
    from services.backend.memory.visual_store import visual_store

    return enforce_7_day_retention(ClipboardStorage(), visual_store, days=days).model_dump()
