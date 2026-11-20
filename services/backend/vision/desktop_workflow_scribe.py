"""
Phenom Desktop Workflow Scribe & Obsidian Distiller (Milestone 56.0 - Phase 4).
Records cross-application desktop automation workflows, synthesizes human-readable
procedure documentation 100% offline (Rule 4), and persists notes to Obsidian vault.

Invariants:
- Rule 4: 100% offline local processing; zero data sent to external cloud APIs.
- Atomic Persistence: Writes to vault/workflows/<slug>.md safely.
- Obsidian Compliant: Valid YAML frontmatter and markdown structure.
"""

import os
import re
import uuid
import time
import threading
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

from services.backend.schemas.desktop_vision import (
    WorkflowStep,
    RecordedWorkflow,
    WorkflowSummary,
)


class DesktopWorkflowScribe:
    """Manages workflow recording sessions and Obsidian vault distillation."""

    _lock = threading.Lock()
    _current_session: Optional[Dict[str, Any]] = None

    @classmethod
    def is_recording(cls) -> bool:
        """Check if an active recording session is running."""
        with cls._lock:
            return cls._current_session is not None

    @classmethod
    def start_recording(cls, title: str) -> str:
        """Begin a new desktop workflow recording session."""
        with cls._lock:
            session_id = str(uuid.uuid4())
            now_iso = datetime.now(timezone.utc).isoformat()
            cls._current_session = {
                "session_id": session_id,
                "title": title.strip() or "Untitled Desktop Workflow",
                "start_time": time.time(),
                "created_at": now_iso,
                "steps": [],
            }
            return session_id

    @classmethod
    def record_step(
        cls,
        window_title: str,
        process_name: str,
        action_type: str,
        target_name: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> Optional[WorkflowStep]:
        """Record an interaction step in the active workflow."""
        with cls._lock:
            if not cls._current_session:
                return None

            step_num = len(cls._current_session["steps"]) + 1
            now_iso = datetime.now(timezone.utc).isoformat()

            step = WorkflowStep(
                step_number=step_num,
                timestamp_iso=now_iso,
                window_title=window_title or "Unknown Window",
                process_name=process_name or "unknown.exe",
                action_type=action_type,
                target_name=target_name,
                details=details or {},
            )
            cls._current_session["steps"].append(step)
            return step

    @classmethod
    def stop_recording(cls) -> RecordedWorkflow:
        """Stop active session and return complete RecordedWorkflow."""
        with cls._lock:
            if not cls._current_session:
                raise RuntimeError("No active workflow recording session to stop.")

            sess = cls._current_session
            cls._current_session = None

            duration = round(time.time() - sess["start_time"], 2)
            steps: List[WorkflowStep] = sess["steps"]
            apps = sorted(list({s.process_name for s in steps if s.process_name}))

            return RecordedWorkflow(
                session_id=sess["session_id"],
                title=sess["title"],
                created_at=sess["created_at"],
                duration_seconds=duration,
                total_steps=len(steps),
                involved_apps=apps,
                steps=steps,
            )

    @classmethod
    def distill_and_persist_to_vault(
        cls,
        workflow: RecordedWorkflow,
        vault_dir: str = "vault/workflows",
    ) -> WorkflowSummary:
        """
        Synthesize workflow into human-readable procedure and persist note to Obsidian vault.
        100% offline local processing (Rule 4).
        """
        # Create slug for filesystem
        clean_title = re.sub(r"[^\w\s-]", "", workflow.title).strip().lower()
        slug = re.sub(r"[\s_]+", "-", clean_title) or "workflow"

        os.makedirs(vault_dir, exist_ok=True)
        file_path = os.path.join(vault_dir, f"{slug}.md")

        # Format YAML frontmatter
        apps_yaml = "\n".join(f'  - "{app}"' for app in workflow.involved_apps) or '  - "desktop"'

        frontmatter = f"""---
title: "{workflow.title}"
created: "{workflow.created_at}"
duration_seconds: {workflow.duration_seconds}
total_steps: {workflow.total_steps}
involved_apps:
{apps_yaml}
tags:
  - desktop-workflow
  - phenom-automation
  - sovereign-vision
---

# {workflow.title}

> **Workflow Summary**: Captured {workflow.total_steps} interaction steps across {len(workflow.involved_apps)} applications ({', '.join(workflow.involved_apps) if workflow.involved_apps else 'Desktop'}) in {workflow.duration_seconds}s.

## Target Applications
{chr(10).join(f"- `{app}`" for app in workflow.involved_apps) if workflow.involved_apps else "- Desktop Session"}

## Execution Sequence

"""
        steps_md = []
        for s in workflow.steps:
            detail_items = [f"**{k}**: `{v}`" for k, v in s.details.items()]
            detail_str = f" ({', '.join(detail_items)})" if detail_items else ""
            steps_md.append(
                f"{s.step_number}. **[{s.action_type}]** `{s.target_name}` in **{s.window_title}** (`{s.process_name}`){detail_str}"
            )

        full_content = frontmatter + "\n".join(steps_md) + "\n\n---\n*Generated locally by Phenom Sovereign Desktop Vision Engine.*\n"

        # Atomic write to vault
        tmp_path = f"{file_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(full_content)
        os.replace(tmp_path, file_path)

        return WorkflowSummary(
            slug=slug,
            title=workflow.title,
            vault_path=file_path.replace("\\", "/"),
            step_count=workflow.total_steps,
            apps=workflow.involved_apps,
            markdown_content=full_content,
        )

    @classmethod
    def list_persisted_workflows(cls, vault_dir: str = "vault/workflows") -> List[Dict[str, Any]]:
        """List existing workflow notes in Obsidian vault."""
        if not os.path.exists(vault_dir):
            return []

        results = []
        for f in os.listdir(vault_dir):
            if f.endswith(".md"):
                p = os.path.join(vault_dir, f)
                stat = os.stat(p)
                title = f[:-3].replace("-", " ").title()
                results.append({
                    "slug": f[:-3],
                    "title": title,
                    "filename": f,
                    "size_bytes": stat.st_size,
                    "modified_iso": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                })

        return sorted(results, key=lambda x: x["modified_iso"], reverse=True)
