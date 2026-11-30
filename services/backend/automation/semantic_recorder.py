"""
Phenom Semantic Macro Recorder Engine
Captures user desktop interactions and automatically anchors actions
to underlying Windows UI Automation (UIA) element fingerprints in real-time.
"""

from __future__ import annotations

import sys
import time
import uuid
import logging
from typing import Dict, Any, List, Optional, Tuple, Callable, Awaitable

from services.backend.schemas.macro_schemas import (
    SemanticActionType,
    SemanticMacroStep,
    ElementSelectorFingerprint,
    MacroDefinition
)
from services.backend.automation.uia_inspector import UIAElementInspector, uia_inspector as default_inspector
from services.backend.automation.macro_storage import SemanticMacroStorage, macro_storage as default_storage
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)

_BROADCASTER: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None


def set_macro_broadcaster(broadcaster: Callable[[Dict[str, Any]], Awaitable[None]]) -> None:
    """Sets the WebSocket broadcast callback for macro events."""
    global _BROADCASTER
    _BROADCASTER = broadcaster


async def emit_macro_event(msg_dict: Dict[str, Any]) -> None:
    """Broadcasts a typed macro event to connected frontend clients."""
    broadcaster = _BROADCASTER
    if not broadcaster:
        main_mod = sys.modules.get("services.backend.main")
        if main_mod and hasattr(main_mod, "broadcast_message"):
            broadcaster = main_mod.broadcast_message
    if broadcaster:
        try:
            import asyncio
            res = broadcaster(msg_dict)
            if asyncio.iscoroutine(res):
                await res
        except Exception:
            pass


class SemanticRecorder:
    """Records and anchors GUI automation workflows to UIA elements."""

    def __init__(
        self,
        inspector: Optional[UIAElementInspector] = None,
        storage: Optional[SemanticMacroStorage] = None
    ):
        self.inspector = inspector or default_inspector
        self.storage = storage or default_storage
        self.is_recording: bool = False
        self.active_name: Optional[str] = None
        self.active_description: Optional[str] = None
        self.recorded_steps: List[SemanticMacroStep] = []
        self.start_time: float = 0.0

    def start_recording(self, name: str, description: Optional[str] = None) -> bool:
        """Starts capturing actions into a named macro buffer."""
        # 1. Guardian Check (< 25ms SLA)
        if guardian.is_halted:
            return False

        if self.is_recording:
            return False

        self.is_recording = True
        self.active_name = name.lower().strip().replace(" ", "_")
        self.active_description = description or f"Macro: {name}"
        self.recorded_steps = []
        self.start_time = time.time()

        action_log.log_action(
            tool="semantic_recorder",
            tier=1,
            args={"action": "start_recording", "name": self.active_name},
            decision="approved",
            result_status="SUCCESS",
            source="macro"
        )
        return True

    def record_click(
        self,
        x: int,
        y: int,
        action_type: SemanticActionType = SemanticActionType.UIA_CLICK,
        step_label: Optional[str] = None
    ) -> Optional[SemanticMacroStep]:
        """
        Captures a click at coordinate (x, y) and resolves the target UIA element fingerprint.
        """
        if not self.is_recording or guardian.is_halted:
            return None

        # Resolve UIA element under cursor
        anchor = self.inspector.get_element_at_point(x, y)
        selector = None
        label = step_label

        if anchor:
            selector = self.inspector.build_fingerprint_from_anchor(anchor)
            if not label:
                label = f"Click {anchor.control_type} '{anchor.name or anchor.automation_id or 'Control'}'"
        else:
            if not label:
                label = f"Click at ({x}, {y})"

        step = SemanticMacroStep(
            action_type=action_type,
            selector=selector,
            fallback_coords=(x, y),
            step_label=label,
            delay_ms=100.0
        )
        self.recorded_steps.append(step)

        action_log.log_action(
            tool="semantic_recorder",
            tier=0,
            args={
                "action": "record_click",
                "x": x,
                "y": y,
                "control_name": anchor.name if anchor else None,
                "step_index": len(self.recorded_steps)
            },
            decision="approved",
            result_status="SUCCESS",
            source="macro"
        )
        return step

    def record_type_text(
        self,
        text: str,
        step_label: Optional[str] = None
    ) -> Optional[SemanticMacroStep]:
        """Records typing text into the currently focused control."""
        if not self.is_recording or guardian.is_halted:
            return None

        label = step_label or f"Type text: '{text[:20]}...'"
        step = SemanticMacroStep(
            action_type=SemanticActionType.UIA_TYPE_TEXT,
            input_text=text,
            step_label=label,
            delay_ms=50.0
        )
        self.recorded_steps.append(step)
        return step

    def record_key_combo(
        self,
        combo: str,
        step_label: Optional[str] = None
    ) -> Optional[SemanticMacroStep]:
        """Records hotkey press (e.g. 'ctrl+s', 'enter')."""
        if not self.is_recording or guardian.is_halted:
            return None

        label = step_label or f"Press key combo: '{combo}'"
        step = SemanticMacroStep(
            action_type=SemanticActionType.UIA_KEY_COMBO,
            key_combo=combo,
            step_label=label,
            delay_ms=100.0
        )
        self.recorded_steps.append(step)
        return step

    def stop_recording(self) -> Optional[MacroDefinition]:
        """Stops active recording session and saves MacroDefinition to SQLite."""
        if not self.is_recording:
            return None

        macro = MacroDefinition(
            name=self.active_name or "unnamed_macro",
            description=self.active_description,
            steps=list(self.recorded_steps),
            created_at=self.start_time,
            updated_at=time.time()
        )

        self.storage.save_macro(macro)

        action_log.log_action(
            tool="semantic_recorder",
            tier=0,
            args={
                "action": "stop_recording",
                "name": macro.name,
                "step_count": len(macro.steps)
            },
            decision="approved",
            result_status="SUCCESS",
            source="macro"
        )

        # Reset state
        self.is_recording = False
        self.active_name = None
        self.active_description = None
        self.recorded_steps = []
        return macro

    def abort(self) -> None:
        """Aborts active recording session and discards buffer."""
        self.is_recording = False
        self.active_name = None
        self.active_description = None
        self.recorded_steps = []


semantic_recorder = SemanticRecorder()
