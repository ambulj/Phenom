"""
Phase 68-02: Voice, Hinglish Persona, Rule 4 Routing & Local Screen OCR Q&A
- Automatic English / Hinglish language matching
- Local Ollama 8B default routing; Nemotron cloud ONLY after Rule 4 preview approval
- 100% local screen OCR/VLM Q&A for "what's on my screen?" and hotkey triggers
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel

from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian

logger = logging.getLogger("phenom.voice.voice_vision_pipeline")

_HINGLISH_MARKERS = {
    "yaar", "bhai", "kya", "kaise", "karo", "batao", "theek", "haan", "nahi",
    "acha", "achha", "samajh", "mera", "meri", "tum", "aap", "chal", "dekho",
    "karna", "hoga", "hai", "hoon", "kuch", "abhi", "jaldi",
}
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def detect_hinglish_or_english(text: str) -> Literal["hinglish", "english"]:
    """Detects whether user speech/text is Hinglish or English for persona matching."""
    if _DEVANAGARI_RE.search(text or ""):
        return "hinglish"
    tokens = set(re.findall(r"[a-zA-Z]+", (text or "").lower()))
    if len(tokens & _HINGLISH_MARKERS) >= 1:
        return "hinglish"
    return "english"


class RouteDecision(BaseModel):
    provider: str
    model: str
    requires_preview_approval: bool = False
    preview_text: Optional[str] = None
    halted: bool = False


def route_query_with_rule4(
    prompt: str,
    prefer_cloud: bool = False,
    cloud_preview_approved: bool = False,
) -> RouteDecision:
    """
    Defaults to local Ollama 8B. Cloud Nemotron is blocked unless `cloud_preview_approved=True`
    per Rule 4 (private text never reaches cloud without previewed approval).
    """
    if guardian.is_halted:
        return RouteDecision(provider="halted", model="none", halted=True)

    if prefer_cloud and not cloud_preview_approved:
        preview = (prompt[:160] + "...") if len(prompt) > 160 else prompt
        return RouteDecision(
            provider="blocked_pending_preview",
            model="nvidia/nemotron",
            requires_preview_approval=True,
            preview_text=preview,
        )

    if prefer_cloud and cloud_preview_approved:
        return RouteDecision(provider="nvidia_cloud", model="nvidia/nemotron")

    return RouteDecision(provider="ollama_local", model="llama3.1:8b")


def answer_screen_question(
    question: str,
    ocr_text: Optional[str] = None,
    active_window: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Answers screen-aware questions ("what's on my screen?" or hotkey) 100% locally
    using provided OCR text or the latest EncryptedVisualStore snapshot.
    """
    if guardian.is_halted:
        return {"answer": "", "provider": "local_ocr_vlm", "language": "english", "halted": True}

    lang = detect_hinglish_or_english(question)
    context_text = (ocr_text or "").strip()
    win_title = active_window or "Active Desktop Window"

    if not context_text:
        try:
            from services.backend.memory.visual_store import visual_store
            rows = visual_store._get_connection().execute(
                "SELECT window_title, text_content FROM visual_timeline ORDER BY timestamp DESC LIMIT 1"
            ).fetchall()
            if rows:
                win_title = str(rows[0]["window_title"] or win_title)
                context_text = str(rows[0]["text_content"] or "").strip()
        except Exception:
            pass

    if not context_text:
        msg = (
            f"Abhi '{win_title}' par koi recent local OCR text capture nahi mila."
            if lang == "hinglish"
            else f"No recent local OCR capture is available for '{win_title}'."
        )
    else:
        snippet = context_text[:320]
        msg = (
            f"Local screen ({win_title}) par yeh dikh raha hai: {snippet}"
            if lang == "hinglish"
            else f"On your screen ({win_title}), local OCR sees: {snippet}"
        )

    action_log.log_action(
        tool="vision.local_screen_qa",
        tier=0,
        args={"active_window": win_title, "language": lang},
        decision="auto",
        result_status="success",
    )
    return {
        "answer": msg,
        "provider": "local_ocr_vlm",
        "language": lang,
        "active_window": win_title,
        "halted": False,
    }
