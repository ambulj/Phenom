"""
test_clipboard_recommendations.py
Unit tests for Phase 63-04: Cross-App Context-Aware Paste Recommendation & ReAct Integration.
Verifies application affinity scoring, paste prediction, ReAct tools registration, and Guardian halt.
"""

import time
import pytest
from services.backend.schemas.clipboard_schemas import ClipboardFormat
from services.backend.clipboard.paste_recommender import PasteRecommender
from services.backend.clipboard.clipboard_sentinel import ClipboardSentinel
from services.backend.clipboard.clipboard_storage import ClipboardStorage
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.tools.clipboard_tools import (
    search_clipboard_history,
    get_recent_clips,
    recommend_clipboard_paste,
    get_shared_sentinel,
    get_shared_storage,
)


def test_paste_recommender_app_classification():
    rec = PasteRecommender()
    assert rec.classify_app_category("Code.exe") == "coding"
    assert rec.classify_app_category("chrome.exe") == "browser"
    assert rec.classify_app_category("powershell.exe") == "terminal"
    assert rec.classify_app_category("EXCEL.EXE") == "tabular"
    assert rec.classify_app_category(None, window_title="main.py - Phenom - VS Code") == "coding"
    assert rec.classify_app_category(None, window_title="GitHub - Microsoft - Chrome") == "browser"


def test_paste_recommender_affinity_scoring(tmp_path):
    storage = ClipboardStorage(db_path=str(tmp_path / "rec.db"))
    sentinel = ClipboardSentinel(storage=storage)
    rec = PasteRecommender(sentinel=sentinel)

    # Ingest diverse clips
    code_clip = sentinel.process_raw_text("def solve(): return 42", source_app="notepad.exe")
    url_clip = sentinel.process_raw_text("https://docs.python.org/3/", source_app="notepad.exe")
    table_clip = sentinel.process_raw_text("| A | B |\n|---|---|\n| 1 | 2 |", source_app="notepad.exe")

    # When active app is VS Code, code clip should be top ranked
    ranked_for_vscode = rec.rank_candidates([code_clip, url_clip, table_clip], active_app="Code.exe")
    assert ranked_for_vscode[0][0].item_id == code_clip.item_id
    assert ranked_for_vscode[0][1] >= 0.70

    # When active app is Chrome, URL clip should be top ranked
    ranked_for_chrome = rec.rank_candidates([code_clip, url_clip, table_clip], active_app="chrome.exe")
    assert ranked_for_chrome[0][0].item_id == url_clip.item_id
    assert ranked_for_chrome[0][1] >= 0.70

    # When active app is Excel, table clip should be top ranked
    ranked_for_excel = rec.rank_candidates([code_clip, url_clip, table_clip], active_app="excel.exe")
    assert ranked_for_excel[0][0].item_id == table_clip.item_id
    assert ranked_for_excel[0][1] >= 0.70


@pytest.mark.asyncio
async def test_search_clipboard_history_tool():
    tool = registry.get("search_clipboard_history")
    assert tool is not None
    assert tool.tier == 0

    sentinel = get_shared_sentinel()
    sentinel.process_raw_text("SELECT * FROM users WHERE active = 1", source_app="dbeaver.exe")

    res = await search_clipboard_history(query="users", limit=5)
    assert res["status"] == "success"
    assert res["count"] >= 1
    found = any("users" in r["content_text"] for r in res["results"])
    assert found is True


@pytest.mark.asyncio
async def test_get_recent_clips_tool():
    tool = registry.get("get_recent_clips")
    assert tool is not None
    assert tool.tier == 0

    sentinel = get_shared_sentinel()
    sentinel.process_raw_text("https://news.ycombinator.com/", source_app="firefox.exe")

    res = await get_recent_clips(limit=5, format_filter="url")
    assert res["status"] == "success"
    assert res["count"] >= 1
    assert all(r["raw_format"] == "url" for r in res["items"])


@pytest.mark.asyncio
async def test_recommend_clipboard_paste_tool():
    tool = registry.get("recommend_clipboard_paste")
    assert tool is not None
    assert tool.tier == 0

    sentinel = get_shared_sentinel()
    sentinel.process_raw_text("console.log('Phenom Context Loom');", source_app="notepad.exe")

    res = await recommend_clipboard_paste(active_app="code.exe", window_title="app.tsx")
    assert res["status"] == "success"
    assert res["has_recommendation"] is True
    assert res["confidence_score"] > 0.50
    assert res["recommended_item"] is not None


@pytest.mark.asyncio
async def test_clipboard_tools_guardian_halt():
    guardian.trigger()
    try:
        assert guardian.is_halted is True
        search_res = await search_clipboard_history(query="test")
        assert search_res["status"] == "halted"

        recent_res = await get_recent_clips(limit=5)
        assert recent_res["status"] == "halted"

        rec_res = await recommend_clipboard_paste(active_app="code.exe")
        assert rec_res["status"] == "halted"
    finally:
        guardian.resume()
