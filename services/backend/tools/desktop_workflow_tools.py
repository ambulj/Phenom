"""
Phenom Desktop Workflow Tools (Milestone 56.0 - Phase 4).
Registers Safety Engine ToolDefinitions for recording and distilling desktop workflows:
- start_desktop_workflow_recording (Tier 1): Start tracking cross-application desktop actions.
- stop_desktop_workflow_recording_and_distill (Tier 1): Stop recording, synthesize procedure, and save to Obsidian vault.
- list_desktop_workflow_notes (Tier 0): List existing workflow notes in Obsidian vault.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.vision.desktop_workflow_scribe import DesktopWorkflowScribe


# ---------------- 1. START DESKTOP WORKFLOW RECORDING ----------------

class StartDesktopWorkflowRecordingArgs(BaseModel):
    title: str = Field(default="Desktop Automation Workflow", description="Descriptive title of the workflow being performed")


def preview_start_desktop_workflow_recording(args: Dict[str, Any]) -> str:
    title = args.get("title", "Desktop Workflow")
    return f"[Tier 1] Start Workflow Recording: Track cross-application actions for '{title}'"


@registry.register(
    name="start_desktop_workflow_recording",
    tier=1,
    description="Begin tracking cross-application desktop UI interaction steps for procedural synthesis",
    args_schema=StartDesktopWorkflowRecordingArgs,
    preview_fn=preview_start_desktop_workflow_recording,
)
async def start_desktop_workflow_recording(title: str = "Desktop Automation Workflow") -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    session_id = DesktopWorkflowScribe.start_recording(title=title)
    return {
        "status": "recording_started",
        "session_id": session_id,
        "title": title,
    }


# ---------------- 2. STOP DESKTOP WORKFLOW RECORDING & DISTILL ----------------

class StopDesktopWorkflowRecordingArgs(BaseModel):
    vault_dir: str = Field(default="vault/workflows", description="Target directory inside Obsidian vault")


def preview_stop_desktop_workflow_recording(args: Dict[str, Any]) -> str:
    vdir = args.get("vault_dir", "vault/workflows")
    return f"[Tier 1] Stop Workflow Recording: Synthesize procedure and save note to '{vdir}'"


@registry.register(
    name="stop_desktop_workflow_recording_and_distill",
    tier=1,
    description="Stop active workflow recording, synthesize execution steps into human-readable Markdown, and write to Obsidian vault",
    args_schema=StopDesktopWorkflowRecordingArgs,
    preview_fn=preview_stop_desktop_workflow_recording,
)
async def stop_desktop_workflow_recording_and_distill(vault_dir: str = "vault/workflows") -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    workflow = DesktopWorkflowScribe.stop_recording()
    summary = DesktopWorkflowScribe.distill_and_persist_to_vault(workflow=workflow, vault_dir=vault_dir)

    return {
        "status": "success",
        "workflow_summary": summary.model_dump(),
    }


# ---------------- 3. LIST DESKTOP WORKFLOW NOTES ----------------

class ListDesktopWorkflowNotesArgs(BaseModel):
    vault_dir: str = Field(default="vault/workflows", description="Directory to inspect")


def preview_list_desktop_workflow_notes(args: Dict[str, Any]) -> str:
    vdir = args.get("vault_dir", "vault/workflows")
    return f"[Tier 0] List Workflows: Enumerate workflow notes in '{vdir}'"


@registry.register(
    name="list_desktop_workflow_notes",
    tier=0,
    description="List documented desktop automation workflows persisted in Obsidian vault",
    args_schema=ListDesktopWorkflowNotesArgs,
    preview_fn=preview_list_desktop_workflow_notes,
)
async def list_desktop_workflow_notes(vault_dir: str = "vault/workflows") -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    notes = DesktopWorkflowScribe.list_persisted_workflows(vault_dir=vault_dir)
    return {
        "status": "success",
        "count": len(notes),
        "workflows": notes,
    }
