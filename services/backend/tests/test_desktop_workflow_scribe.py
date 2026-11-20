"""
Unit & Integration Tests for Desktop Workflow Scribe & Obsidian Distiller (Phase 56-04).
Tests workflow recording, offline distillation, Obsidian note persistence, and Tier 0/1 tools.
"""

import os
import shutil
import tempfile
import pytest

from services.backend.schemas.desktop_vision import (
    WorkflowStep,
    RecordedWorkflow,
    WorkflowSummary,
)
from services.backend.vision.desktop_workflow_scribe import DesktopWorkflowScribe
from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
import services.backend.tools.desktop_workflow_tools  # Ensure tools are registered


@pytest.fixture
def temp_vault_dir():
    """Create a temporary vault directory for safe test isolation."""
    d = tempfile.mkdtemp(prefix="phenom_test_vault_")
    yield d
    try:
        shutil.rmtree(d, ignore_errors=True)
    except Exception:
        pass


def test_workflow_recording_lifecycle():
    """Verify complete recording lifecycle: start, record steps, stop."""
    # Ensure clean start
    if DesktopWorkflowScribe.is_recording():
        DesktopWorkflowScribe.stop_recording()

    session_id = DesktopWorkflowScribe.start_recording(title="Automate Monthly Reports")
    assert session_id is not None
    assert DesktopWorkflowScribe.is_recording() is True

    # Record step 1
    s1 = DesktopWorkflowScribe.record_step(
        window_title="Excel - Financials.xlsx",
        process_name="excel.exe",
        action_type="CLICK",
        target_name="Export to CSV Button",
        details={"x": 450, "y": 210},
    )
    assert s1 is not None
    assert s1.step_number == 1
    assert s1.process_name == "excel.exe"

    # Record step 2
    s2 = DesktopWorkflowScribe.record_step(
        window_title="Visual Studio Code",
        process_name="code.exe",
        action_type="TYPE",
        target_name="Command Palette",
        details={"char_count": 18},
    )
    assert s2 is not None
    assert s2.step_number == 2
    assert s2.process_name == "code.exe"

    # Stop recording
    wf = DesktopWorkflowScribe.stop_recording()
    assert DesktopWorkflowScribe.is_recording() is False
    assert wf.total_steps == 2
    assert wf.title == "Automate Monthly Reports"
    assert "excel.exe" in wf.involved_apps
    assert "code.exe" in wf.involved_apps
    assert wf.duration_seconds >= 0.0


def test_distill_and_persist_to_vault(temp_vault_dir):
    """Verify offline distillation and valid Obsidian note creation in vault."""
    wf = RecordedWorkflow(
        session_id="test-session-123",
        title="Deploy Edge Service",
        created_at="2026-11-20T23:00:00Z",
        duration_seconds=15.5,
        total_steps=2,
        involved_apps=["terminal.exe", "browser.exe"],
        steps=[
            WorkflowStep(
                step_number=1,
                timestamp_iso="2026-11-20T23:00:02Z",
                window_title="Windows Terminal",
                process_name="terminal.exe",
                action_type="TYPE",
                target_name="Shell Prompt",
                details={"cmd": "git push origin main"},
            ),
            WorkflowStep(
                step_number=2,
                timestamp_iso="2026-11-20T23:00:10Z",
                window_title="Edge Browser",
                process_name="browser.exe",
                action_type="CLICK",
                target_name="Deploy Status Badge",
                details={"status": "running"},
            ),
        ],
    )

    summary = DesktopWorkflowScribe.distill_and_persist_to_vault(wf, vault_dir=temp_vault_dir)

    assert isinstance(summary, WorkflowSummary)
    assert summary.slug == "deploy-edge-service"
    assert os.path.exists(summary.vault_path)

    # Verify YAML frontmatter and contents
    with open(summary.vault_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "---" in content
    assert 'title: "Deploy Edge Service"' in content
    assert "tags:" in content
    assert "desktop-workflow" in content
    assert "# Deploy Edge Service" in content
    assert "terminal.exe" in content
    assert "browser.exe" in content


def test_list_persisted_workflows(temp_vault_dir):
    """Verify listing notes in vault."""
    wf = RecordedWorkflow(
        session_id="list-test",
        title="Sync Database Backups",
        created_at="2026-11-20T23:00:00Z",
        duration_seconds=5.0,
        total_steps=1,
        involved_apps=["cmd.exe"],
        steps=[
            WorkflowStep(
                step_number=1,
                timestamp_iso="2026-11-20T23:00:01Z",
                window_title="Command Prompt",
                process_name="cmd.exe",
                action_type="TYPE",
                target_name="Console",
            )
        ],
    )
    DesktopWorkflowScribe.distill_and_persist_to_vault(wf, vault_dir=temp_vault_dir)

    notes = DesktopWorkflowScribe.list_persisted_workflows(vault_dir=temp_vault_dir)
    assert len(notes) == 1
    assert notes[0]["slug"] == "sync-database-backups"
    assert notes[0]["filename"] == "sync-database-backups.md"


def test_registered_workflow_tools():
    """Verify workflow tools and tiers in ToolRegistry."""
    expected_tools = [
        ("start_desktop_workflow_recording", 1),
        ("stop_desktop_workflow_recording_and_distill", 1),
        ("list_desktop_workflow_notes", 0),
    ]

    for tool_name, expected_tier in expected_tools:
        tool_def = registry.get(tool_name)
        assert tool_def is not None, f"Tool {tool_name} not registered"
        assert tool_def.tier == expected_tier
        assert tool_def.preview_fn is not None


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt(temp_vault_dir):
    """Verify tool execution succeeds and respects Guardian halt."""
    start_tool = registry.get("start_desktop_workflow_recording")
    stop_tool = registry.get("stop_desktop_workflow_recording_and_distill")
    list_tool = registry.get("list_desktop_workflow_notes")

    # Start and stop through tools
    res1 = await start_tool.handler_fn(title="Tool Pipeline Test")
    assert res1["status"] == "recording_started"

    res2 = await stop_tool.handler_fn(vault_dir=temp_vault_dir)
    assert res2["status"] == "success"

    res3 = await list_tool.handler_fn(vault_dir=temp_vault_dir)
    assert res3["status"] == "success"
    assert res3["count"] >= 1

    # Guardian halted state
    guardian._halted = True
    try:
        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await start_tool.handler_fn(title="Blocked Test")

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await stop_tool.handler_fn(vault_dir=temp_vault_dir)

        with pytest.raises(RuntimeError, match="Guardian Kill Switch"):
            await list_tool.handler_fn(vault_dir=temp_vault_dir)
    finally:
        guardian.resume()
