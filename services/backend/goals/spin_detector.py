"""
Phenom Loop-Spin Detector
Prevents autonomous ReAct agents from spinning in redundant loops by tracking consecutive identical tool invocations.
"""

import json
import hashlib
from typing import Dict, Any, Optional


class SpinAbortError(Exception):
    """Raised when an autonomous goal execution is aborted due to loop spinning."""
    def __init__(self, tool_name: str, consecutive_count: int, message: Optional[str] = None):
        msg = message or f"Loop spin detected: '{tool_name}' invoked with identical arguments {consecutive_count} consecutive times."
        super().__init__(msg)
        self.tool_name = tool_name
        self.consecutive_count = consecutive_count


class SpinDetector:
    def __init__(self, threshold: int = 3):
        """
        threshold: Number of identical consecutive tool calls allowed before triggering spin abort.
        """
        self.threshold = threshold
        self.last_call_hash: Optional[str] = None
        self.last_tool_name: Optional[str] = None
        self.consecutive_count: int = 0

    def _hash_call(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        try:
            serialized_args = json.dumps(tool_args, sort_keys=True, default=str)
        except Exception:
            serialized_args = str(sorted(tool_args.items()))
        raw_key = f"{tool_name}::{serialized_args}"
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()

    def record_call(self, tool_name: str, tool_args: Dict[str, Any]) -> bool:
        """
        Records a tool invocation.
        Returns True if spin threshold has been reached (spin detected), False otherwise.
        """
        call_hash = self._hash_call(tool_name, tool_args)
        if call_hash == self.last_call_hash:
            self.consecutive_count += 1
        else:
            self.last_call_hash = call_hash
            self.last_tool_name = tool_name
            self.consecutive_count = 1

        return self.consecutive_count >= self.threshold

    def check_and_assert(self, tool_name: str, tool_args: Dict[str, Any]) -> None:
        """Records call and raises SpinAbortError immediately if spin is detected."""
        if self.record_call(tool_name, tool_args):
            raise SpinAbortError(tool_name, self.consecutive_count)

    def reset(self) -> None:
        """Resets the spin tracker."""
        self.last_call_hash = None
        self.last_tool_name = None
        self.consecutive_count = 0
