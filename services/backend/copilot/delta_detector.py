"""
Phenom Semantic Context Delta Detector
Filters rapid desktop window switching (Alt+Tab flickering) using a 5-second stabilization debounce.
Emits a typed ContextTransitionEvent only when the user remains settled on a new workspace context.
Instantaneously aborts when Guardian kill switch is active (< 25ms SLA, Rule 3).
"""

from __future__ import annotations

import time
import uuid
import logging
from typing import Optional

from services.backend.schemas.copilot_schemas import (
    WorkspaceContext,
    ContextTransitionEvent,
    DeltaType
)
from services.backend.safety.guardian import guardian

logger = logging.getLogger(__name__)


class SemanticDeltaDetector:
    """Detects stabilized semantic shifts in workspace context."""

    def __init__(self, debounce_sec: float = 5.0):
        self.debounce_sec = debounce_sec
        self.current_stable_context: Optional[WorkspaceContext] = None
        self.pending_context: Optional[WorkspaceContext] = None
        self.pending_since: float = 0.0

    def reset(self) -> None:
        """Resets all internal tracking state."""
        self.current_stable_context = None
        self.pending_context = None
        self.pending_since = 0.0

    def _is_same_context(self, a: Optional[WorkspaceContext], b: Optional[WorkspaceContext]) -> bool:
        """Compares two contexts for semantic identity."""
        if a is None or b is None:
            return False
        return (
            a.process_name.lower() == b.process_name.lower() and
            a.window_title == b.window_title and
            a.document_path == b.document_path
        )

    def _determine_delta_type(self, old: Optional[WorkspaceContext], new: WorkspaceContext) -> DeltaType:
        """Categorizes the nature of the transition."""
        if old is None:
            return DeltaType.WINDOW_SWITCH
        if old.category != new.category:
            return DeltaType.CATEGORY_SHIFT
        if old.document_path != new.document_path and new.document_path is not None:
            return DeltaType.DOCUMENT_OPEN
        return DeltaType.WINDOW_SWITCH

    def process_sample(
        self,
        sample: WorkspaceContext,
        now: Optional[float] = None
    ) -> Optional[ContextTransitionEvent]:
        """
        Processes an incoming workspace context observation sample.
        Returns a ContextTransitionEvent when a new context has stabilized for >= debounce_sec.
        """
        curr_time = now if now is not None else time.time()

        # Check Guardian E-Stop
        if guardian.is_halted:
            self.reset()
            return None

        # Initial baseline condition
        if self.current_stable_context is None:
            self.current_stable_context = sample
            event_id = f"evt-ctx-{uuid.uuid4().hex[:6]}"
            return ContextTransitionEvent(
                event_id=event_id,
                previous_context=None,
                current_context=sample,
                delta_type=DeltaType.WINDOW_SWITCH,
                stabilized_after_sec=0.0,
                timestamp=curr_time
            )

        # Check if identical to currently stable context
        if self._is_same_context(self.current_stable_context, sample):
            # User remains on stable context; cancel any pending candidate
            self.pending_context = None
            self.pending_since = 0.0
            return None

        # Context is different from stable: check if already pending
        if self.pending_context is None or not self._is_same_context(self.pending_context, sample):
            # First observation of this new context: start debounce timer
            self.pending_context = sample
            self.pending_since = curr_time
            return None

        # Same candidate is still active: check stabilization elapsed time
        elapsed = curr_time - self.pending_since
        if elapsed < self.debounce_sec:
            # Still in stabilization debounce window
            return None

        # STABILIZED! Construct and emit event
        prev = self.current_stable_context
        self.current_stable_context = sample
        self.pending_context = None
        self.pending_since = 0.0

        delta_type = self._determine_delta_type(prev, sample)
        event_id = f"evt-ctx-{uuid.uuid4().hex[:6]}"

        return ContextTransitionEvent(
            event_id=event_id,
            previous_context=prev,
            current_context=sample,
            delta_type=delta_type,
            stabilized_after_sec=elapsed,
            timestamp=curr_time
        )


# Default singleton
delta_detector = SemanticDeltaDetector()
