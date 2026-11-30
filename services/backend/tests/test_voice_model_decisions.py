"""Verification tests for locked-in Voice & Model Gravitas decisions."""

import pytest
from services.backend.voice.stt import STTEngine
from services.backend.router.router import ModelRouter


def test_stt_engine_defaults_to_base_en_cuda_float16():
    engine = STTEngine()
    assert engine.model_size == "base.en"
    assert engine.device == "cuda"
    assert engine.compute_type == "float16"


def test_model_router_primary_and_fallback_defaults(monkeypatch):
    monkeypatch.delenv("PHENOM_LOCAL_MODEL", raising=False)
    router = ModelRouter()
    assert router.ollama_model == "phenom-jarvis:latest"
    assert router.fallback_local_model == "llama3.1:8b"


@pytest.mark.asyncio
async def test_model_router_ollama_offline_fallback_requires_preview_and_respects_privacy(monkeypatch):
    router = ModelRouter()
    monkeypatch.setattr(router, "_is_ollama_available", lambda: False)

    approved_calls = []

    async def approve(req_id: str, preview: str, tokens: int) -> bool:
        approved_calls.append((req_id, preview, tokens))
        return True

    router.set_cloud_approval_handler(approve)

    # 1. Shareable (non-private) input when Ollama is offline -> asks preview -> routes to Nemotron
    model, backend, meta = await router.route_request(
        "Explain quantum computing in simple terms.",
        manual_privacy_override="shareable",
    )
    assert backend == "cloud"
    assert "nemotron" in model.lower()
    assert len(approved_calls) == 1

    # 2. Private input when Ollama is offline -> NEVER goes to cloud
    model2, backend2, meta2 = await router.route_request(
        "Here is my private diary entry.",
        manual_privacy_override="private",
    )
    assert backend2 == "local"
    assert len(approved_calls) == 1
