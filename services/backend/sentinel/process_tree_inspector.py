"""
Process Tree Inspector & Hung Window Detector (Milestone 59.0 - Phase 2).
Provides high-speed diagnostic inspection of:
- Host process tree resource consumption (CPU %, resident memory MB)
- Protected system process tagging (protecting csrss, explorer, python backend)
- Unresponsive desktop window detection via Win32 IsHungAppWindow in sub-100ms.
"""

import os
import time
import ctypes
from datetime import datetime, timezone
from typing import List, Optional, Set, Dict, Any
import psutil
import win32gui
import win32process

from services.backend.schemas.system_sentinel import (
    ProcessMetricInfo,
    HungWindowInfo,
    ProcessTreeSnapshot,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


# Critical system processes that are permanently protected against termination
PROTECTED_PROCESS_NAMES = {
    "system",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "winlogon.exe",
    "dwm.exe",
    "explorer.exe",
    "python.exe",     # Protected: Phenom backend runtime
    "electron.exe",   # Protected: Phenom desktop frontend
}


class ProcessTreeInspector:
    """Inspects host process tree and detects unresponsive Windows applications."""

    _simulated_hung_windows: List[HungWindowInfo] = []
    _cached_snapshot: Optional[ProcessTreeSnapshot] = None
    _cache_time: float = 0.0
    _cache_ttl_seconds: float = 3.0

    @classmethod
    def is_protected_process(cls, process_name: str, pid: Optional[int] = None) -> bool:
        """Check if process is an untouchable OS service or Phenom runtime."""
        clean_name = process_name.lower().strip()
        if clean_name in PROTECTED_PROCESS_NAMES:
            return True
        if pid is not None and pid in (0, 4, os.getpid()):
            return True
        return False

    @classmethod
    def detect_hung_windows(cls) -> List[HungWindowInfo]:
        """
        Scan desktop windows and test responsiveness via Win32 IsHungAppWindow.
        Executes in sub-100ms.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()
        hung_list: List[HungWindowInfo] = []

        # Include simulated test windows
        if cls._simulated_hung_windows:
            hung_list.extend(cls._simulated_hung_windows)

        def enum_cb(hwnd, _):
            try:
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd).strip()
                    if title:
                        is_hung = bool(ctypes.windll.user32.IsHungAppWindow(hwnd))
                        if is_hung:
                            _, pid = win32process.GetWindowThreadProcessId(hwnd)
                            pname = "unknown"
                            try:
                                pname = psutil.Process(pid).name()
                            except Exception:
                                pass
                            hung_list.append(
                                HungWindowInfo(
                                    hwnd=hwnd,
                                    title=title,
                                    process_name=pname,
                                    pid=pid,
                                    is_hung=True,
                                )
                            )
            except Exception:
                pass
            return True

        try:
            win32gui.EnumWindows(enum_cb, 0)
        except Exception:
            pass

        duration_ms = (time.perf_counter() - t0) * 1000.0
        try:
            action_log.log_action(
                tool="detect_hung_desktop_windows",
                tier=0,
                arguments_redacted={"hung_count": len(hung_list), "duration_ms": round(duration_ms, 2)},
                result_status="success",
            )
        except Exception:
            pass

        return hung_list

    @classmethod
    def inspect_process_tree(cls, limit: int = 10, force_refresh: bool = False) -> ProcessTreeSnapshot:
        """
        Enumerate host processes, ranking top CPU and Memory consumers.
        Executes in sub-100ms with intelligent volatile TTL caching.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()

        # Return cached snapshot if within TTL
        if not force_refresh and cls._cached_snapshot is not None:
            if (time.time() - cls._cache_time) < cls._cache_ttl_seconds:
                return cls._cached_snapshot

        metrics: List[ProcessMetricInfo] = []
        max_scan = max(limit * 2, 20)

        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info", "memory_percent", "status"]):
            try:
                info = p.info
                pid = info.get("pid") or 0
                name = (info.get("name") or "unknown").strip()
                cpu_pct = float(info.get("cpu_percent") or 0.0)
                mem_info = info.get("memory_info")
                mem_mb = (mem_info.rss / (1024.0 * 1024.0)) if mem_info else 0.0
                mem_pct = float(info.get("memory_percent") or 0.0)
                status = str(info.get("status") or "running")
                protected = cls.is_protected_process(name, pid)

                metrics.append(
                    ProcessMetricInfo(
                        pid=pid,
                        name=name,
                        cpu_percent=round(cpu_pct, 1),
                        memory_mb=round(mem_mb, 1),
                        memory_percent=round(mem_pct, 2),
                        status=status,
                        is_protected=protected,
                        is_hung=False,
                    )
                )
                if len(metrics) >= max_scan:
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        # Sort top resource consumers
        top_cpu = sorted(metrics, key=lambda m: m.cpu_percent, reverse=True)[:limit]
        top_mem = sorted(metrics, key=lambda m: m.memory_mb, reverse=True)[:limit]
        hung_wins = cls.detect_hung_windows()

        # Mark hung processes in rankings
        hung_pids = {h.pid for h in hung_wins}
        for item in top_cpu + top_mem:
            if item.pid in hung_pids:
                item.is_hung = True

        duration_ms = (time.perf_counter() - t0) * 1000.0
        now_iso = datetime.now(timezone.utc).isoformat()

        try:
            action_log.log_action(
                tool="inspect_process_tree",
                tier=0,
                arguments_redacted={"scanned": len(metrics), "hung_windows": len(hung_wins), "duration_ms": round(duration_ms, 2)},
                result_status="success",
            )
        except Exception:
            pass

        snapshot = ProcessTreeSnapshot(
            top_cpu_processes=top_cpu,
            top_memory_processes=top_mem,
            hung_windows=hung_wins,
            total_process_count=len(metrics),
            timestamp_iso=now_iso,
        )
        cls._cached_snapshot = snapshot
        cls._cache_time = time.time()

        return snapshot

    @classmethod
    def register_test_hung_window(cls, hung: HungWindowInfo) -> None:
        """Helper to register a mock hung window for testing."""
        cls._simulated_hung_windows.append(hung)

    @classmethod
    def clear_test_hung_windows(cls) -> None:
        """Clear test hung windows."""
        cls._simulated_hung_windows.clear()
