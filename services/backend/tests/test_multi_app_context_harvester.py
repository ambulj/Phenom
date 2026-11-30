"""
Unit & Integration Tests for Multi-App Context Fusion & State Harvester (Phase 57-03).
Tests window/editor decomposition, credential sanitization, sub-100ms latency, and Tier 0 tools.
"""

import time
import pytest

from services.backend.schemas.context_interop import ContextSnapshot
from services.backend.interop.multi_app_context_harvester import MultiAppContextHarvester
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.context_fusion_tools  # Ensure registered


def test_parse_editor_file_path():
    """Verify parsing of open file paths from editor window titles."""
    # VS Code
    vscode_title = "● App.tsx - phenom - Visual Studio Code"
    assert MultiAppContextHarvester.parse_editor_file_path(vscode_title, "code.exe") == "App.tsx"

    # Notepad
    notepad_title = "*QuarterlyNotes.txt - Notepad"
    assert MultiAppContextHarvester.parse_editor_file_path(notepad_title, "notepad.exe") == "QuarterlyNotes.txt"

    # Obsidian
    obsidian_title = "Architecture Plan - Obsidian v1.5.3"
    assert MultiAppContextHarvester.parse_editor_file_path(obsidian_title, "obsidian.exe") == "Architecture Plan"


def test_parse_browser_metadata():
    """Verify parsing of browser page title from window titles."""
    edge_title = "GitHub - saujanya/phenom: Sovereign Windows 11 Assistant - Microsoft Edge"
    title, _ = MultiAppContextHarvester.parse_browser_metadata(edge_title, "msedge.exe")
    assert title == "GitHub - saujanya/phenom: Sovereign Windows 11 Assistant"

    chrome_title = "ArXiv: Quantum Information Systems - Google Chrome"
    title_c, _ = MultiAppContextHarvester.parse_browser_metadata(chrome_title, "chrome.exe")
    assert title_c == "ArXiv: Quantum Information Systems"


def test_harvest_context_latency_and_structure():
    """Verify harvesting complete desktop snapshot strictly completes in < 100ms."""
    # Seed clipboard
    clip_mgr = ClipboardHistoryManager.get_instance()
    clip_mgr.set_system_clipboard("Context Fusion Snapshot Test")

    start_time = time.perf_counter()
    snapshot = MultiAppContextHarvester.harvest_context()
    elapsed_ms = (time.perf_counter() - start_time) * 1000.0

    assert isinstance(snapshot, ContextSnapshot)
    assert snapshot.active_window_title != ""
    assert snapshot.active_process_name != ""
    assert snapshot.timestamp_iso != ""
    assert "Context Fusion" in snapshot.recent_clipboard_snippet
    assert elapsed_ms < 100.0, f"Context harvest latency {elapsed_ms:.2f}ms exceeded 100ms SLA"


def test_credential_redaction_in_context():
    """Verify Rule 11 credential sanitization applies to clipboard snippet."""
    clip_mgr = ClipboardHistoryManager.get_instance()
    clip_mgr.record_clipboard_content("Bearer sk-1234567890abcdef1234567890")

    snapshot = MultiAppContextHarvester.harvest_context()
    assert "sk-1234" not in snapshot.recent_clipboard_snippet
    assert "[REDACTED" in snapshot.recent_clipboard_snippet


def test_registered_context_tools():
    """Verify context fusion tools are registered as Tier 0."""
    tool_def = registry.get("capture_active_context_fusion")
    assert tool_def is not None
    assert tool_def.tier == 0
    assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution succeeds and respects Guardian halt."""
    tool_def = registry.get("capture_active_context_fusion")
    assert tool_def is not None

    res = await tool_def.handler_fn()
    assert res["status"] == "success"
    assert "snapshot" in res

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await tool_def.handler_fn()
    finally:
        guardian.resume()
