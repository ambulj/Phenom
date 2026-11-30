"""
pointer_dwell_tracker.py
Real-Time Cursor Pointer Dwell & Reading Context Tracker (Milestone 65).
Maps live pointer coordinates (cursor_x, cursor_y) to document elements in < 20ms SLA.
Tracks reading dwell times, synthesizes semantic reading context, and maintains volatile RAM hygiene.
"""

from __future__ import annotations

import time
import logging
from typing import Dict, Any, List, Optional, Tuple

from services.backend.schemas.spatial_workspace_schemas import (
    BoundingBox2D,
    DocumentElementBox,
    DocumentElementType,
    DocumentSpatialMap,
    SpatialDwellState,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)


class PointerDwellTracker:
    """Tracks real-time spatial pointer position and accumulates reading dwell duration."""

    DWELL_FOCUS_THRESHOLD_S = 1.0

    def __init__(self):
        # Ephemeral in-RAM tracking state keyed by document_id
        self._dwell_states: Dict[str, SpatialDwellState] = {}
        self._last_update_times: Dict[str, float] = {}

    def resolve_pointer_element(
        self,
        spatial_map: DocumentSpatialMap,
        page_index: int,
        cursor_x: float,
        cursor_y: float,
    ) -> Optional[DocumentElementBox]:
        """
        Resolves normalized cursor coordinates to the containing document element box in < 20ms SLA.
        Guarantees sub-millisecond in-memory geometric lookup.
        """
        t_start = time.perf_counter()

        if guardian.is_halted:
            raise RuntimeError("Pointer coordinate resolution aborted: Guardian emergency stop engaged.")

        if page_index >= len(spatial_map.pages):
            return None

        page = spatial_map.pages[page_index]
        matched: Optional[DocumentElementBox] = None

        # Linear scan over page elements (typically 5-30 elements per page)
        for elem in page.elements:
            if elem.bbox.contains(cursor_x, cursor_y):
                matched = elem
                break

        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        if elapsed_ms > 20.0:
            raise AssertionError(f"Pointer resolution SLA exceeded 20ms: {elapsed_ms:.2f}ms")

        return matched

    def update_pointer_position(
        self,
        document_id: str,
        page_index: int,
        cursor_x: float,
        cursor_y: float,
        spatial_map: Optional[DocumentSpatialMap] = None,
        now: Optional[float] = None,
    ) -> SpatialDwellState:
        """
        Updates pointer coordinate, calculates dwell accumulation, and flags reading focus.
        """
        current_time = now if now is not None else time.time()

        # 1. Resolve element if map is provided
        active_elem_id: Optional[str] = None
        if spatial_map:
            elem = self.resolve_pointer_element(spatial_map, page_index, cursor_x, cursor_y)
            if elem:
                active_elem_id = elem.element_id

        # 2. Calculate dwell accumulation
        prev_state = self._dwell_states.get(document_id)
        last_t = self._last_update_times.get(document_id, current_time)
        dt = max(0.0, current_time - last_t)

        if prev_state and prev_state.active_element_id == active_elem_id and active_elem_id is not None:
            dwell_s = prev_state.dwell_duration_s + dt
        else:
            dwell_s = 0.0

        is_focus = (dwell_s >= self.DWELL_FOCUS_THRESHOLD_S)

        state = SpatialDwellState(
            document_id=document_id,
            page_index=page_index,
            cursor_x=cursor_x,
            cursor_y=cursor_y,
            active_element_id=active_elem_id,
            dwell_duration_s=round(dwell_s, 3),
            is_reading_focus=is_focus,
            timestamp=current_time,
        )

        self._dwell_states[document_id] = state
        self._last_update_times[document_id] = current_time
        return state

    def get_active_reading_context(
        self,
        document_id: str,
        spatial_map: DocumentSpatialMap,
    ) -> Dict[str, Any]:
        """
        Synthesizes active reading context (current element, section heading, surrounding snippets)
        for conversational ReAct goal planning and voice queries.
        """
        state = self._dwell_states.get(document_id)
        if not state or not state.active_element_id:
            return {"has_focus": False, "reading_element": None, "surrounding_context": []}

        # Locate active element and surrounding elements on the page
        if state.page_index >= len(spatial_map.pages):
            return {"has_focus": False, "reading_element": None, "surrounding_context": []}

        page = spatial_map.pages[state.page_index]
        active_idx = -1
        last_heading = "Document Top"

        for idx, elem in enumerate(page.elements):
            if elem.element_type == DocumentElementType.HEADING:
                last_heading = elem.text_content
            if elem.element_id == state.active_element_id:
                active_idx = idx
                break

        if active_idx == -1:
            return {"has_focus": False, "reading_element": None, "surrounding_context": []}

        target_elem = page.elements[active_idx]
        prev_snippet = page.elements[active_idx - 1].text_content if active_idx > 0 else None
        next_snippet = page.elements[active_idx + 1].text_content if active_idx + 1 < len(page.elements) else None

        return {
            "has_focus": state.is_reading_focus,
            "dwell_duration_s": state.dwell_duration_s,
            "section_heading": last_heading,
            "reading_element": target_elem.model_dump(),
            "prev_element_snippet": prev_snippet,
            "next_element_snippet": next_snippet,
        }

    def clear_dwell_cache(self, document_id: Optional[str] = None) -> None:
        """Purges ephemeral dwell tracking state on window focus changes (Rule 4)."""
        if document_id:
            self._dwell_states.pop(document_id, None)
            self._last_update_times.pop(document_id, None)
        else:
            self._dwell_states.clear()
            self._last_update_times.clear()
