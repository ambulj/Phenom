"""
Working Set Compactor & Memory Optimizer (Milestone 59.0 - Phase 4).
Trims dormant process working sets via Win32 EmptyWorkingSet API and local garbage collection:
- Reclaims physical RAM from idle or bloated processes
- Targets specific PIDs or auto-selects top user-mode applications
- Fast execution within sub-100ms SLA
- ActionLog auditing (Rule 2) and Guardian emergency halt compliance (Rule 3)
"""

import os
import gc
import time
import ctypes
from typing import Optional, List, Dict, Any
import psutil

from services.backend.schemas.system_sentinel import (
    MemoryCompactionRequest,
    MemoryCompactionResult,
)
from services.backend.sentinel.process_tree_inspector import (
    PROTECTED_PROCESS_NAMES,
    ProcessTreeInspector,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_SET_QUOTA = 0x0100


class MemoryCompactor:
    """Performs Win32 working set trimming and memory compaction."""

    @classmethod
    def trim_process_working_set(cls, pid: int) -> bool:
        """Trim the working set of a single process by PID using EmptyWorkingSet."""
        if pid <= 4:
            return False

        handle = None
        try:
            handle = ctypes.windll.kernel32.OpenProcess(
                PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA,
                False,
                pid,
            )
            if not handle:
                return False

            success = ctypes.windll.psapi.EmptyWorkingSet(handle)
            return bool(success)
        except Exception:
            return False
        finally:
            if handle:
                try:
                    ctypes.windll.kernel32.CloseHandle(handle)
                except Exception:
                    pass

    @classmethod
    def compact_memory(cls, request: Optional[MemoryCompactionRequest] = None) -> MemoryCompactionResult:
        """
        Execute memory compaction by running gc.collect() and EmptyWorkingSet.
        """
        start_time = time.perf_counter()

        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        req = request or MemoryCompactionRequest()

        # Measure baseline memory
        vm_before = psutil.virtual_memory()
        mem_before_mb = round(vm_before.available / (1024.0 * 1024.0), 2)

        # 1. Local Python garbage collection (fast generational sweep)
        gc.collect(1)

        compacted_count = 0

        # 2. Determine target PIDs
        if req.target_pids:
            pids_to_compact = [p for p in req.target_pids if p > 4]
        else:
            # Self process first
            pids_to_compact = [os.getpid()]
            # Add top user processes by memory usage
            try:
                cached = ProcessTreeInspector._cached_snapshot
                if cached and cached.top_memory_processes:
                    for p in cached.top_memory_processes:
                        if not p.is_protected and p.pid not in pids_to_compact and p.pid > 4:
                            pids_to_compact.append(p.pid)
                        if len(pids_to_compact) >= 4:
                            break
                else:
                    # Quick sampling from recent user processes without full iteration
                    all_pids = [p for p in psutil.pids() if p > 1000 and p != os.getpid()]
                    for cand_pid in reversed(all_pids[-5:]):
                        try:
                            c_proc = psutil.Process(cand_pid)
                            c_name = c_proc.name().lower()
                            if c_name not in PROTECTED_PROCESS_NAMES and cand_pid not in pids_to_compact:
                                pids_to_compact.append(cand_pid)
                            if len(pids_to_compact) >= 3:
                                break
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            continue
            except Exception:
                pass

        # 3. Trim working sets
        for pid in pids_to_compact:
            if guardian.is_halted:
                raise RuntimeError("Operation halted by Guardian Kill Switch")
            if cls.trim_process_working_set(pid):
                compacted_count += 1

        # Measure after memory
        vm_after = psutil.virtual_memory()
        mem_after_mb = round(vm_after.available / (1024.0 * 1024.0), 2)
        reclaimed_mb = round(max(0.0, mem_after_mb - mem_before_mb), 2)
        duration_ms = (time.perf_counter() - start_time) * 1000.0

        # Audit to ActionLog (Rule 2)
        action_log.log_action(
            tool="optimize_system_memory",
            tier=1,
            args={
                "target_pids": req.target_pids,
                "reason": req.reason,
            },
            decision="approved",
            result_status="success",
            source="desktop",
        )

        return MemoryCompactionResult(
            success=True,
            memory_before_mb=mem_before_mb,
            memory_after_mb=mem_after_mb,
            reclaimed_mb=reclaimed_mb,
            compacted_processes_count=compacted_count,
            execution_duration_ms=round(duration_ms, 2),
        )
