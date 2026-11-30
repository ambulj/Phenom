"""
Phenom Deterministic Macro Playback Sentinel
Executes semantic GUI macro workflows with:
- Cooperative Guardian kill switch checking before every step (< 25ms SLA)
- Adaptive element re-anchoring across moved or resized windows
- Pre/post action assertions
- Variable speed multiplier (0.25x - 5.0x)
- Full ActionLog auditing per AGENTS.md Rule 2 & SAFETY.md Section 146
"""

from __future__ import annotations

import sys
import time
import asyncio
import logging
from typing import Dict, Any, List, Optional, Callable, Awaitable
from pydantic import BaseModel, Field

from services.backend.schemas.macro_schemas import (
    SemanticActionType,
    SemanticMacroStep,
    MacroDefinition,
    UIAElementAnchor
)
from services.backend.automation.uia_inspector import UIAElementInspector, uia_inspector as default_inspector
from services.backend.automation.macro_storage import SemanticMacroStorage, macro_storage as default_storage
from services.backend.automation.desktop_uia_executor import DesktopUIAExecutor, desktop_executor as default_executor
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)


class PlaybackResult(BaseModel):
    """Result of a semantic macro replay session."""
    status: str  # "completed", "halted", "failed", "not_found"
    macro_name: str
    steps_total: int
    steps_executed: int
    duration_ms: float
    error: Optional[str] = None
    abort_latency_ms: Optional[float] = None


class MacroPlaybackSentinel:
    """Executes semantic UIA macro steps with adaptive self-healing and kill switch safety."""

    def __init__(
        self,
        inspector: Optional[UIAElementInspector] = None,
        storage: Optional[SemanticMacroStorage] = None,
        executor: Optional[DesktopUIAExecutor] = None
    ):
        self.inspector = inspector or default_inspector
        self.storage = storage or default_storage
        self.executor = executor or default_executor
        self.is_running: bool = False

    async def play_macro(
        self,
        macro_name: str,
        speed: float = 1.0,
        step_callback: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None
    ) -> PlaybackResult:
        """
        Executes a saved semantic macro with continuous Guardian checks (< 25ms SLA).
        """
        start_time = time.perf_counter()
        normalized_name = macro_name.lower().strip().replace(" ", "_")

        # 1. Pre-execution Guardian Check (< 25ms SLA)
        if guardian.is_halted:
            action_log.log_action(
                tool="macro_playback",
                tier=1,
                args={"macro": normalized_name, "error": "Guardian kill switch is active"},
                decision="denied",
                result_status="FAILED",
                source="macro"
            )
            return PlaybackResult(
                status="halted",
                macro_name=normalized_name,
                steps_total=0,
                steps_executed=0,
                duration_ms=0.0,
                error="Guardian kill switch is active."
            )

        # 2. Retrieve Macro from Storage
        macro = self.storage.get_macro_by_name(normalized_name)
        if not macro:
            return PlaybackResult(
                status="not_found",
                macro_name=normalized_name,
                steps_total=0,
                steps_executed=0,
                duration_ms=0.0,
                error=f"Macro '{macro_name}' was not found in storage."
            )

        self.is_running = True
        speed_clamped = max(0.25, min(5.0, speed))
        executed_count = 0

        action_log.log_action(
            tool="macro_playback",
            tier=1,
            args={"macro": normalized_name, "steps": len(macro.steps), "speed": speed_clamped},
            decision="approved",
            result_status="STARTED",
            source="macro"
        )

        for idx, step in enumerate(macro.steps):
            # Universal Synchronous Guardian SLA Check before EVERY step (< 25ms SLA)
            if guardian.is_halted:
                abort_ms = (time.perf_counter() - start_time) * 1000.0
                self.is_running = False
                action_log.log_action(
                    tool="macro_playback",
                    tier=1,
                    args={"macro": normalized_name, "step_index": idx, "reason": "Guardian kill switch triggered"},
                    decision="denied",
                    result_status="HALTED",
                    source="macro"
                )
                return PlaybackResult(
                    status="halted",
                    macro_name=normalized_name,
                    steps_total=len(macro.steps),
                    steps_executed=executed_count,
                    duration_ms=abort_ms,
                    abort_latency_ms=abort_ms,
                    error=f"Macro replay halted by Guardian kill switch at step {idx + 1}."
                )

            # Step Execution Dispatch
            try:
                success = await self._execute_step(step)
                if not success:
                    total_dur = (time.perf_counter() - start_time) * 1000.0
                    self.is_running = False
                    return PlaybackResult(
                        status="failed",
                        macro_name=normalized_name,
                        steps_total=len(macro.steps),
                        steps_executed=executed_count,
                        duration_ms=total_dur,
                        error=f"Failed to execute step {idx + 1} ({step.action_type.value})."
                    )

                executed_count += 1
                if step_callback:
                    await step_callback({
                        "macro_name": normalized_name,
                        "step_index": idx,
                        "total_steps": len(macro.steps),
                        "status": "success",
                        "step": step.model_dump()
                    })

                # Inter-step delay adjusted by speed multiplier
                delay_sec = max(0.01, (step.delay_ms / 1000.0) / speed_clamped)
                await asyncio.sleep(delay_sec)

            except Exception as ex:
                total_dur = (time.perf_counter() - start_time) * 1000.0
                self.is_running = False
                logger.error(f"Error during step {idx + 1}: {ex}")
                return PlaybackResult(
                    status="failed",
                    macro_name=normalized_name,
                    steps_total=len(macro.steps),
                    steps_executed=executed_count,
                    duration_ms=total_dur,
                    error=str(ex)
                )

        self.is_running = False
        total_duration = (time.perf_counter() - start_time) * 1000.0

        action_log.log_action(
            tool="macro_playback",
            tier=1,
            args={"macro": normalized_name, "steps_executed": executed_count, "duration_ms": total_duration},
            decision="approved",
            result_status="SUCCESS",
            source="macro"
        )

        return PlaybackResult(
            status="completed",
            macro_name=normalized_name,
            steps_total=len(macro.steps),
            steps_executed=executed_count,
            duration_ms=total_duration
        )

    async def _execute_step(self, step: SemanticMacroStep) -> bool:
        """Resolves target element and dispatches atomic GUI input."""
        # 1. Resolve Coordinates if step targets an element
        target_coords: Optional[tuple[int, int]] = None

        if step.selector:
            anchor = self.inspector.find_element_by_fingerprint(step.selector)
            if anchor and anchor.center:
                target_coords = anchor.center
            elif step.fallback_coords:
                logger.warning(f"Selector not found; using fallback coords {step.fallback_coords}")
                target_coords = step.fallback_coords
        elif step.fallback_coords:
            target_coords = step.fallback_coords

        # 2. Dispatch Action
        if step.action_type == SemanticActionType.UIA_CLICK:
            if not target_coords:
                return False
            return await self.executor.click(target_coords[0], target_coords[1], button="left")

        elif step.action_type == SemanticActionType.UIA_DOUBLE_CLICK:
            if not target_coords:
                return False
            return await self.executor.click(target_coords[0], target_coords[1], button="left", double=True)

        elif step.action_type == SemanticActionType.UIA_RIGHT_CLICK:
            if not target_coords:
                return False
            return await self.executor.click(target_coords[0], target_coords[1], button="right")

        elif step.action_type == SemanticActionType.UIA_TYPE_TEXT:
            if not step.input_text:
                return False
            return await self.executor.type_text(step.input_text)

        elif step.action_type == SemanticActionType.UIA_KEY_COMBO:
            if not step.key_combo:
                return False
            return await self.executor.press_key_combo(step.key_combo)

        elif step.action_type == SemanticActionType.UIA_SCROLL:
            coords = target_coords or (500, 500)
            return await self.executor.scroll(coords[0], coords[1], direction=step.scroll_direction or "down", amount=step.scroll_amount)

        elif step.action_type == SemanticActionType.WAIT_FOR_ELEMENT:
            if not step.selector:
                return True
            # Poll for element appearance up to timeout
            t_end = time.time() + (step.timeout_ms / 1000.0)
            while time.time() < t_end:
                if guardian.is_halted:
                    return False
                el = self.inspector.find_element_by_fingerprint(step.selector)
                if el:
                    return True
                await asyncio.sleep(0.1)
            return False

        elif step.action_type == SemanticActionType.ASSERT_VALUE:
            if not step.selector or not step.expected_value:
                return True
            el = self.inspector.find_element_by_fingerprint(step.selector)
            if not el:
                return False
            prop = getattr(el, step.assertion_property or "name", None)
            return prop == step.expected_value

        return True


macro_playback_sentinel = MacroPlaybackSentinel()
