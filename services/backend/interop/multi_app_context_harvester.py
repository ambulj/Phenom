"""
Phenom Active Multi-App Context Fusion & State Harvester (Milestone 57.0 - Phase 3).
Aggregates real-time desktop context from active window, open browser tab, active editor file,
and recent sanitized clipboard items into a unified semantic ContextSnapshot.

Invariants:
- Rule 4: 100% offline local processing; zero data sent to external cloud APIs.
- Rule 11: Secrets isolation. Redacts sensitive credentials from window titles and clipboard previews.
- Sub-100ms SLA: Fast non-blocking state harvesting.
"""

import re
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any

from services.backend.schemas.context_interop import ContextSnapshot
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver
from services.backend.interop.clipboard_history_manager import ClipboardHistoryManager

try:
    from services.backend.browser.playwright_session_manager import session_manager
except Exception:
    session_manager = None


# Well-known editor and browser process signatures
EDITOR_PROCESSES = {
    "code.exe": "VS Code",
    "notepad.exe": "Notepad",
    "obsidian.exe": "Obsidian",
    "sublime_text.exe": "Sublime Text",
    "devenv.exe": "Visual Studio",
    "pycharm64.exe": "PyCharm",
}

BROWSER_PROCESSES = {
    "msedge.exe": "Microsoft Edge",
    "chrome.exe": "Google Chrome",
    "brave.exe": "Brave",
    "firefox.exe": "Firefox",
}




Tuple_Optional = tuple[Optional[str], Optional[str]]


class MultiAppContextHarvester:
    """Harvests and fuses running desktop context into a coherent snapshot."""

    @classmethod
    def parse_editor_file_path(cls, window_title: str, process_name: str) -> Optional[str]:
        """Extract open file name or path from an editor window title."""
        if not window_title:
            return None

        p_lower = process_name.lower()
        if "code.exe" in p_lower:
            # e.g., "App.tsx - phenom - Visual Studio Code" or "● App.tsx - phenom - Visual Studio Code"
            clean = window_title.replace("● ", "").strip()
            parts = clean.split(" - ")
            if parts:
                return parts[0].strip()

        elif "notepad.exe" in p_lower:
            # e.g., "*Document.txt - Notepad" or "Document.txt - Notepad"
            clean = window_title.replace("*", "").strip()
            parts = clean.split(" - ")
            if parts:
                return parts[0].strip()

        elif "obsidian.exe" in p_lower:
            # e.g., "Project Roadmap - Obsidian v1.5"
            parts = window_title.split(" - ")
            if parts:
                return parts[0].strip()

        return None

    @classmethod
    def parse_browser_metadata(cls, window_title: str, process_name: str) -> Tuple_Optional:
        """Extract browser page title and attempted URL from window title."""
        if not window_title:
            return None, None

        p_lower = process_name.lower()
        for b_proc, b_name in BROWSER_PROCESSES.items():
            if b_proc in p_lower:
                clean_title = window_title.replace(f" - {b_name}", "").strip()
                return clean_title, None

        return None, None

    @classmethod
    def harvest_context(cls) -> ContextSnapshot:
        """
        Aggregate active multi-app context in volatile RAM with sub-100ms SLA.
        100% offline local processing (Rule 4).
        """
        now_iso = datetime.now(timezone.utc).isoformat()

        # 1. Foreground Window
        active_win = WindowsUIAResolver.get_active_window()

        raw_title = active_win.title if active_win else "Desktop"
        raw_process = active_win.process_name if active_win else "explorer.exe"
        raw_hwnd = active_win.hwnd if active_win else 0

        # Sanitize window title against credential leaks (Rule 11)
        safe_title, _ = ClipboardHistoryManager.redact_credentials(raw_title)

        # 2. Browser context
        browser_url = None
        browser_title = None

        # Check Playwright session manager first if co-pilot is running
        if session_manager is not None:
            try:
                act_session = session_manager.get_active_session()
                if act_session:
                    browser_url = act_session.active_url
                    browser_title = act_session.page_title
            except Exception:
                pass

        # If not from Playwright, infer from active browser window
        if not browser_title and any(b in raw_process.lower() for b in BROWSER_PROCESSES.keys()):
            inferred_title, _ = cls.parse_browser_metadata(safe_title, raw_process)
            browser_title = inferred_title

        # 3. Editor context
        editor_file = None
        if any(e in raw_process.lower() for e in EDITOR_PROCESSES.keys()):
            editor_file = cls.parse_editor_file_path(safe_title, raw_process)

        # 4. Recent clipboard snippet
        clip_mgr = ClipboardHistoryManager.get_instance()
        latest = clip_mgr.get_latest_item()

        if latest:
            clip_content = latest.content
        else:
            active_raw = clip_mgr.get_active_clipboard()
            clip_content, _ = ClipboardHistoryManager.redact_credentials(active_raw)

        # Truncate clipboard snippet for snapshot
        max_snippet_len = 100
        clip_snippet = clip_content[:max_snippet_len] + ("..." if len(clip_content) > max_snippet_len else "")

        return ContextSnapshot(
            active_window_title=safe_title,
            active_process_name=raw_process,
            active_hwnd=raw_hwnd,
            browser_url=browser_url,
            browser_title=browser_title,
            editor_file_path=editor_file,
            recent_clipboard_snippet=clip_snippet,
            timestamp_iso=now_iso,
        )


