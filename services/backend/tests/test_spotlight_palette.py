"""Tests for Phase 66-03 SpotlightPaletteEngine (fuzzy search, Rule 8, Tier 1/2/3 & Telegram sync)."""

import time
import pytest

from services.backend.orchestrator.spotlight_palette import SpotlightPaletteEngine
from services.backend.safety.guardian import guardian
from services.backend.safety.registry import registry, ToolDefinition
from pydantic import BaseModel


class _DummyArgs(BaseModel):
    q: str = ""


def _ensure_dummy_tools():
    if registry.get("spotlight_test_t0") is None:
        registry.register_tool_def(ToolDefinition(
            name="spotlight_test_t0",
            description="Read-only spotlight diagnostic query",
            tier=0,
            args_schema=_DummyArgs,
            handler_fn=lambda **kw: {"ok": True},
            preview_fn=lambda a: "Read diagnostic",
        ))
    if registry.get("spotlight_test_t1") is None:
        registry.register_tool_def(ToolDefinition(
            name="spotlight_test_t1",
            description="Reversible file note write",
            tier=1,
            args_schema=_DummyArgs,
            handler_fn=lambda **kw: {"ok": True},
            preview_fn=lambda a: "Write note",
        ))
    if registry.get("spotlight_test_t2") is None:
        registry.register_tool_def(ToolDefinition(
            name="spotlight_test_t2",
            description="Destructive recycle bin action",
            tier=2,
            args_schema=_DummyArgs,
            handler_fn=lambda **kw: {"ok": True},
            preview_fn=lambda a: "Move to recycle bin",
        ))


def test_spotlight_search_latency_and_ranking():
    guardian.resume()
    _ensure_dummy_tools()
    engine = SpotlightPaletteEngine()
    res = engine.search("spotlight_test")
    assert res.total_results >= 3
    assert res.elapsed_ms < 25.0


def test_spotlight_rule8_blocks_checkout_query():
    guardian.resume()
    engine = SpotlightPaletteEngine()
    with pytest.raises(PermissionError, match="Rule 8"):
        engine.search("checkout credit card payment")


def test_spotlight_guardian_halt_sla():
    engine = SpotlightPaletteEngine()
    guardian.trigger("Test halt")
    try:
        t0 = time.perf_counter()
        with pytest.raises(RuntimeError, match="Guardian"):
            engine.search("status")
        assert (time.perf_counter() - t0) * 1000 < 25.0
    finally:
        guardian.resume()


@pytest.mark.asyncio
async def test_spotlight_tier1_approval_and_tier2_telegram_sync(monkeypatch):
    guardian.resume()
    _ensure_dummy_tools()
    engine = SpotlightPaletteEngine()

    # Tier 0 executes directly
    r0 = await engine.dispatch_action("spotlight_test_t0")
    assert r0.status == "EXECUTED"

    # Tier 1 requires one-click approval
    r1_wait = await engine.dispatch_action("spotlight_test_t1", approved_tier1=False)
    assert r1_wait.status == "REQUIRES_TIER1_APPROVAL"

    r1_ok = await engine.dispatch_action("spotlight_test_t1", approved_tier1=True)
    assert r1_ok.status == "EXECUTED"

    # Tier 2 syncs to Telegram
    sent = []

    class FakeClient:
        async def send_message(self, chat_id, text):
            sent.append((chat_id, text))

    import services.backend.remote.telegram_bot as tb
    tb.telegram_controller.set_credentials("fake-tok", 998877)
    monkeypatch.setattr(tb.telegram_controller, "client", FakeClient())

    r2 = await engine.dispatch_action("spotlight_test_t2")
    assert r2.status == "SYNCED_TO_TELEGRAM"
    assert r2.telegram_synced is True
    assert len(sent) == 1
    assert "Tier 2" in sent[0][1]
