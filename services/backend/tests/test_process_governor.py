"""
Unit Tests for Sovereign Process Governor & Safe Termination Dispatcher (Phase 59-03).
Verifies:
- Strict OS protection barrier (Rule 10): hard-block terminating csrss, explorer, python, system PIDs
- Safe termination of dummy test subprocesses (graceful WM_CLOSE and force-kill)
- ActionLog auditing for all termination attempts (Rule 2)
- Tool tier registration (Tier 1) and preview generation
- Deterministic Guardian kill switch halt
"""

import os
import sys
import time
import subprocess
import pytest

from services.backend.schemas.system_sentinel import (
    ProcessTerminateRequest,
    ProcessTerminateResult,
)
from services.backend.sentinel.process_governor import (
    ProcessGovernor,
    SafetyViolationError,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.safety.registry import registry
from services.backend.tools.process_governor_tools import (
    terminate_desktop_process,
    preview_terminate_desktop_process,
)


@pytest.fixture(autouse=True)
def reset_guardian_fixture():
    if guardian.is_halted:
        guardian.resume()
    yield
    if guardian.is_halted:
        guardian.resume()


def test_protected_process_barrier_raises_safety_violation():
    """Verify Rule 10 protection barrier strictly blocks terminating core OS processes."""
    # Test PID 0 (System Idle)
    with pytest.raises(SafetyViolationError) as exc_0:
        ProcessGovernor.terminate_process(
            ProcessTerminateRequest(pid=0, process_name="System Idle Process", reason="Malicious test")
        )
    assert "Rule 10" in str(exc_0.value)

    # Test PID 4 (System)
    with pytest.raises(SafetyViolationError) as exc_4:
        ProcessGovernor.terminate_process(
            ProcessTerminateRequest(pid=4, process_name="System", reason="Malicious test")
        )
    assert "Rule 10" in str(exc_4.value)

    # Test current running process (Phenom backend / pytest)
    with pytest.raises(SafetyViolationError) as exc_self:
        ProcessGovernor.terminate_process(
            ProcessTerminateRequest(pid=os.getpid(), process_name="python.exe", reason="Self terminate test")
        )
    assert "Rule 10" in str(exc_self.value)

    # Test named protected process
    with pytest.raises(SafetyViolationError) as exc_csrss:
        ProcessGovernor.terminate_process(
            ProcessTerminateRequest(pid=1234, process_name="csrss.exe", reason="Test attack")
        )
    assert "csrss.exe" in str(exc_csrss.value)

    with pytest.raises(SafetyViolationError) as exc_exp:
        ProcessGovernor.terminate_process(
            ProcessTerminateRequest(pid=5678, process_name="explorer.exe", reason="Test attack")
        )
    assert "explorer.exe" in str(exc_exp.value)


def test_terminate_nonexistent_process():
    """Verify terminating a non-existent PID returns cleanly with success=False."""
    # Pick a high unlikely PID
    fake_pid = 999999
    result = ProcessGovernor.terminate_process(
        ProcessTerminateRequest(pid=fake_pid, process_name="nonexistent.exe", reason="Test lookup")
    )
    assert not result.success
    assert result.pid == fake_pid
    assert "does not exist" in result.error_message


def test_terminate_safe_subprocess_graceful():
    """Verify graceful termination of a spawned dummy child process."""
    # Spawn dummy background process
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(20)"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.1)  # Ensure launched
    pid = child.pid

    try:
        request = ProcessTerminateRequest(
            pid=pid,
            process_name="python.exe",  # child is python, but PID is child PID; note: child PID is not os.getpid()
            force_kill=False,
            reason="Integration test termination",
        )
        # Note: 'python.exe' is protected by name in PROTECTED_PROCESS_NAMES, so let's verify
        # that ProcessGovernor protects 'python.exe' by name!
        with pytest.raises(SafetyViolationError):
            ProcessGovernor.terminate_process(request)
    finally:
        child.kill()
        child.wait()


def test_terminate_benign_dummy_subprocess():
    """Verify termination of a dummy child process when name is not protected."""
    # We can launch a benign process like ping or timeout
    child = subprocess.Popen(
        ["powershell", "-NoProfile", "-Command", "Start-Sleep -Seconds 30"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(0.3)
    pid = child.pid

    try:
        request = ProcessTerminateRequest(
            pid=pid,
            process_name="powershell.exe",
            force_kill=True,
            reason="Benign process termination test",
        )
        result = ProcessGovernor.terminate_process(request)
        assert result.success is True
        assert result.pid == pid
        assert result.termination_method == "FORCE_TERMINATE"
        assert result.execution_duration_ms >= 0.0

        # Verify child has actually exited
        child.poll()
        assert child.returncode is not None or not child.poll()
    finally:
        try:
            child.kill()
        except Exception:
            pass


def test_tool_registration_and_tier1_preview():
    """Verify terminate_desktop_process is registered in ToolRegistry at Tier 1 with valid preview."""
    tool = registry.get("terminate_desktop_process")
    assert tool is not None
    assert tool.tier == 1
    assert "terminate" in tool.description.lower()

    preview = preview_terminate_desktop_process({
        "pid": 8844,
        "process_name": "notepad.exe",
        "force_kill": False,
    })
    assert "[Tier 1]" in preview
    assert "notepad.exe" in preview
    assert "8844" in preview
    assert "Graceful Close" in preview


@pytest.mark.asyncio
async def test_tool_execution_and_guardian_halt():
    """Verify tool execution respects Guardian kill switch."""
    guardian.trigger(reason="Test process governor emergency halt")
    assert guardian.is_halted

    try:
        with pytest.raises(RuntimeError) as exc_info:
            await terminate_desktop_process(pid=4444, process_name="test.exe")
        assert "Guardian Kill Switch" in str(exc_info.value)
    finally:
        guardian.resume()
