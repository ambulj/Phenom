"""
test_clipboard_safety.py
Unit tests for Phase 63-05: CyberHUD Clipboard Loom, Visual Navigator & Safety Interlocks.
Verifies sub-50ms WebSocket dispatch SLA, 50-cycle Guardian emergency halt SLA,
and ActionLog lifecycle auditing.
"""

import time
import pytest
from services.backend.schemas.clipboard_schemas import ClipboardItem, ClipboardFormat
from services.backend.clipboard.clipboard_sentinel import ClipboardSentinel
from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.clipboard.clipboard_ws_router import ClipboardWSRouter
from services.backend.clipboard.paste_recommender import PasteRecommender
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


@pytest.mark.asyncio
async def test_clipboard_ws_router_sub_50ms_latency(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "ws.db"))
    sentinel = ClipboardSentinel(storage=storage)
    dispatched_events = []

    async def mock_broadcast(event_type: str, payload: dict):
        dispatched_events.append((event_type, payload))

    router = ClipboardWSRouter(sentinel=sentinel, storage=storage, broadcast_fn=mock_broadcast)

    item = ClipboardItem(
        item_id="clip-test-1",
        timestamp=time.time(),
        raw_format=ClipboardFormat.TEXT,
        content_text="Sample clipboard text for HUD",
        char_count=28,
        line_count=1,
        source_app="chrome.exe",
        content_hash="hash-test-1",
    )

    t_start = time.perf_counter()
    latency_ms = await router.broadcast_item_captured(item)
    t_total_ms = (time.perf_counter() - t_start) * 1000.0

    assert len(dispatched_events) == 1
    assert dispatched_events[0][0] == "clipboard.item_captured"
    assert dispatched_events[0][1]["item_id"] == "clip-test-1"

    assert latency_ms < 50.0, f"Dispatch latency took {latency_ms:.2f}ms (> 50ms SLA)"
    assert t_total_ms < 50.0, f"Total dispatch took {t_total_ms:.2f}ms (> 50ms SLA)"


@pytest.mark.asyncio
async def test_clipboard_ws_router_handle_requests(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "req.db"))
    sentinel = ClipboardSentinel(storage=storage)
    router = ClipboardWSRouter(sentinel=sentinel, storage=storage)

    # Ingest sample items
    sentinel.process_raw_text("https://phenom.ai/docs?utm_source=test", source_app="edge.exe")
    sentinel.process_raw_text("| Col1 | Col2 |\n|---|---|\n| Val1 | Val2 |", source_app="excel.exe")

    # 1. Test get_recent
    recent_res = await router.handle_request("clipboard.get_recent", {"limit": 10})
    assert recent_res["status"] == "success"
    assert recent_res["count"] >= 2
    assert recent_res["duration_ms"] < 50.0

    # 2. Test search
    search_res = await router.handle_request("clipboard.search", {"query": "Col1", "limit": 5})
    assert search_res["status"] == "success"
    assert search_res["count"] >= 1
    assert "Col1" in search_res["results"][0]["content_text"]

    # 3. Test transform
    transform_res = await router.handle_request(
        "clipboard.transform",
        {"operation": "strip_url_tracking", "content": "https://example.com/?utm_source=twitter&id=42"},
    )
    assert transform_res["status"] == "success"
    assert "utm_source" not in transform_res["transformed_content"]
    assert "id=42" in transform_res["transformed_content"]


def test_50_cycle_guardian_kill_switch_benchmark(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "bench.db"))
    sentinel = ClipboardSentinel(storage=storage)

    latencies = []
    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger()
        is_halted = guardian.is_halted
        t_elapsed_ms = (time.perf_counter() - t0) * 1000.0

        latencies.append(t_elapsed_ms)
        assert is_halted is True

        # Process while halted should be immediately rejected
        res = sentinel.process_raw_text("Should be blocked")
        assert res is None

        # Reset guardian for next iteration
        guardian.resume()
        assert guardian.is_halted is False

    avg_latency = sum(latencies) / len(latencies)
    max_latency = max(latencies)

    assert avg_latency < 5.0, f"Average Guardian halt latency took {avg_latency:.2f}ms (> 5.0ms ceiling)"
    assert max_latency < 25.0, f"Max Guardian halt latency took {max_latency:.2f}ms (> 25.0ms SLA)"


def test_action_log_complete_lifecycle_auditing(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "audit_full.db"))
    sentinel = ClipboardSentinel(storage=storage)

    # Ingest text clip
    item = sentinel.process_raw_text("Normal safe text clip", source_app="notepad.exe")
    assert item is not None

    # Retrieve logs
    entries = action_log.list_entries(limit=10)
    sentinel_entries = [e for e in entries if e.get("tool") == "clipboard_sentinel"]
    assert len(sentinel_entries) > 0

    latest = sentinel_entries[0]
    assert latest.get("decision") == "approved"
    assert latest.get("result_status") == "success"
