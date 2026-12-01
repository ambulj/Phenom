"""
Phase 68-04: First-Run Onboarding Readiness Check
Validates GPU/VRAM, Ollama local daemon, Telegram token/owner, and Gmail IMAP readiness.
"""

from __future__ import annotations

import os
from urllib.request import urlopen

from pydantic import BaseModel

from services.backend.remote.credentials import get_telegram_owner_id, get_telegram_token
from services.backend.runtime.profiler import profile_runtime


class OnboardingReadiness(BaseModel):
    gpu_ready: bool
    gpu_name: str
    ollama_ready: bool
    telegram_ready: bool
    gmail_ready: bool


def check_onboarding_readiness(probe_ollama: bool = True) -> OnboardingReadiness:
    snap = profile_runtime()
    gpu_ready = snap.gpu_name != "Unavailable" and snap.vram_within_budget

    ollama_ready = False
    if probe_ollama:
        try:
            with urlopen("http://127.0.0.1:11434/api/tags", timeout=0.8) as resp:
                ollama_ready = resp.status == 200
        except Exception:
            ollama_ready = False

    telegram_ready = bool(get_telegram_token() and get_telegram_owner_id())
    gmail_ready = bool(os.environ.get("PHENOM_GMAIL_USER") or os.environ.get("GMAIL_APP_PASSWORD"))

    return OnboardingReadiness(
        gpu_ready=gpu_ready,
        gpu_name=snap.gpu_name,
        ollama_ready=ollama_ready,
        telegram_ready=telegram_ready,
        gmail_ready=gmail_ready,
    )
