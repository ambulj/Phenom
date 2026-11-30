"""
Phenom Proactive Workspace Observer
High-speed in-RAM tracker polling foreground window title, process executable, and document metadata.
Executes with sub-50ms query latency strictly in volatile memory (Rule 4 privacy invariant).
"""

from __future__ import annotations

import os
import re
import time
import logging
from typing import Optional, Dict, Tuple
import psutil

try:
    import win32gui
    import win32process
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

from services.backend.schemas.copilot_schemas import WorkspaceContext, WorkspaceCategory
from services.backend.safety.guardian import guardian

logger = logging.getLogger(__name__)

CODING_PROCS = {
    "code.exe", "cursor.exe", "devenv.exe", "pycharm64.exe",
    "idea64.exe", "sublime_text.exe", "clion64.exe", "webstorm64.exe"
}
FINANCE_PROCS = {
    "excel.exe", "calc.exe", "quickbooks.exe", "turbotax.exe"
}
BROWSER_PROCS = {
    "chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe"
}
DOCUMENT_PROCS = {
    "winword.exe", "powerpnt.exe", "acrobat.exe", "acrord32.exe", "notepad.exe", "obsidian.exe"
}
TERMINAL_PROCS = {
    "powershell.exe", "pwsh.exe", "cmd.exe", "windowsterminal.exe", "wt.exe", "alacritty.exe", "conhost.exe"
}


class WorkspaceObserver:
    """Monitors the active foreground Windows application and document."""

    def __init__(self):
        self._last_context: Optional[WorkspaceContext] = None

    def classify_category(self, proc_name: str, window_title: str) -> WorkspaceCategory:
        """Determines domain category from process executable and window title."""
        low_proc = proc_name.lower().strip()
        low_title = window_title.lower()

        if low_proc in CODING_PROCS:
            return WorkspaceCategory.CODING
        if low_proc in FINANCE_PROCS or any(w in low_title for w in ["invoice", "financial", "ledger", "balance sheet"]):
            return WorkspaceCategory.FINANCE
        if low_proc in BROWSER_PROCS:
            return WorkspaceCategory.BROWSER
        if low_proc in DOCUMENT_PROCS:
            return WorkspaceCategory.DOCUMENT
        if low_proc in TERMINAL_PROCS:
            return WorkspaceCategory.TERMINAL

        return WorkspaceCategory.GENERAL

    def extract_document_hint(self, window_title: str, proc_name: str) -> Optional[str]:
        """Extracts candidate document name or file extension from window title."""
        if not window_title:
            return None

        # Look for patterns like "filename.ext - AppName" or "AppName - [filename.ext]"
        match = re.search(r"([a-zA-Z0-9_\-\.]+\.[a-zA-Z0-9]{1,5})", window_title)
        if match:
            return match.group(1)

        # Look for leading filename before separator
        parts = re.split(r"[-—–|•]", window_title)
        if len(parts) > 1:
            candidate = parts[0].strip()
            if candidate and len(candidate) < 60 and not candidate.lower().startswith("untitled"):
                return candidate

        return None

    def get_foreground_context(self) -> WorkspaceContext:
        """
        Polls active foreground window.
        Returns a typed WorkspaceContext. If guardian is halted, returns empty idle context.
        """
        if guardian.is_halted:
            return WorkspaceContext(
                window_title="Guardian Halted",
                process_name="guardian",
                process_id=0,
                category=WorkspaceCategory.GENERAL,
                timestamp=time.time()
            )

        if not HAS_WIN32:
            return WorkspaceContext(
                window_title="Desktop Fallback",
                process_name="explorer.exe",
                process_id=os.getpid(),
                category=WorkspaceCategory.GENERAL,
                timestamp=time.time()
            )

        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return WorkspaceContext(
                    window_title="Desktop Idle",
                    process_name="explorer.exe",
                    process_id=0,
                    category=WorkspaceCategory.GENERAL,
                    timestamp=time.time()
                )

            window_title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc_name = ""
            if pid > 0:
                try:
                    proc_name = psutil.Process(pid).name()
                except Exception:
                    proc_name = "unknown"

            category = self.classify_category(proc_name, window_title)
            doc_hint = self.extract_document_hint(window_title, proc_name)

            ctx = WorkspaceContext(
                window_title=window_title,
                process_name=proc_name,
                process_id=pid,
                document_path=doc_hint,
                category=category,
                timestamp=time.time()
            )
            self._last_context = ctx
            return ctx
        except Exception as ex:
            logger.debug(f"WorkspaceObserver polling error: {ex}")
            return WorkspaceContext(
                window_title="Desktop Error",
                process_name="unknown",
                process_id=0,
                category=WorkspaceCategory.GENERAL,
                timestamp=time.time()
            )


# Default singleton
workspace_observer = WorkspaceObserver()
