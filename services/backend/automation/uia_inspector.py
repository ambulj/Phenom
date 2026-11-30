"""
Phenom Windows UI Automation (UIA) Visual Element Anchor & Tree Inspector
Provides high-performance element inspection, multi-attribute fingerprinting,
and adaptive control resolution with:
- Sub-50ms query latency SLA
- In-RAM volatile cache with TTL
- Bounded search depth to avoid unbounded COM traversal
- Cooperative Guardian kill switch checking (< 25ms SLA)
- Full ActionLog auditing per AGENTS.md Rule 2 & SAFETY.md Section 144
"""

from __future__ import annotations

import sys
import time
import logging
from typing import Dict, List, Optional, Tuple, Any

from services.backend.schemas.macro_schemas import (
    UIAElementAnchor,
    ElementSelectorFingerprint,
    BoundingBox
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)

# Try importing live Windows UI Automation
_UIA_AVAILABLE = False
try:
    if sys.platform == "win32":
        import uiautomation as auto
        import win32gui
        import win32process
        _UIA_AVAILABLE = True
except Exception as e:
    logger.debug(f"Native uiautomation import notice: {e}")


class UIAElementInspector:
    """Inspects and anchors Windows UI Automation controls in volatile RAM."""

    def __init__(self, cache_ttl_sec: float = 1.0):
        self.cache_ttl_sec = cache_ttl_sec
        self._tree_cache: Dict[str, Tuple[float, List[UIAElementAnchor]]] = {}
        self._mock_anchors: List[UIAElementAnchor] = []
        self._mock_mode: bool = False

    def set_mock_mode(self, enabled: bool, mock_anchors: Optional[List[UIAElementAnchor]] = None) -> None:
        """Enables deterministic mock mode for headless testing environments."""
        self._mock_mode = enabled
        self._mock_anchors = list(mock_anchors) if mock_anchors else []

    def clear_cache(self) -> None:
        """Purges in-RAM UIA tree cache."""
        self._tree_cache.clear()

    def _convert_control_to_anchor(
        self,
        ctrl: Any,
        window_title: Optional[str] = None,
        process_name: Optional[str] = None,
        process_id: Optional[int] = None,
        depth: int = 0
    ) -> Optional[UIAElementAnchor]:
        """Converts a native uiautomation Control into a typed UIAElementAnchor."""
        if not ctrl:
            return None
        try:
            rect = ctrl.BoundingRectangle
            bbox = None
            if rect:
                bbox = BoundingBox(
                    left=rect.left,
                    top=rect.top,
                    right=rect.right,
                    bottom=rect.bottom
                )

            return UIAElementAnchor(
                automation_id=ctrl.AutomationId or None,
                name=ctrl.Name or None,
                control_type=ctrl.ControlTypeName or "Unknown",
                class_name=ctrl.ClassName or None,
                bounding_box=bbox,
                window_title=window_title,
                process_name=process_name,
                process_id=process_id,
                is_enabled=ctrl.IsEnabled if hasattr(ctrl, "IsEnabled") else True,
                is_visible=not (ctrl.IsOffscreen if hasattr(ctrl, "IsOffscreen") else False),
                hierarchy_depth=depth
            )
        except Exception as ex:
            logger.debug(f"Failed to extract control attributes: {ex}")
            return None

    def get_element_at_point(self, x: int, y: int) -> Optional[UIAElementAnchor]:
        """
        Resolves the UIA element located at screen coordinate (x, y).
        Query latency SLA < 50ms.
        """
        # 1. Guardian Kill Switch Gate (< 25ms SLA)
        if guardian.is_halted:
            self.clear_cache()
            return None

        # Mock mode for testing
        if self._mock_mode:
            for anc in self._mock_anchors:
                if anc.bounding_box:
                    bb = anc.bounding_box
                    if bb.left <= x <= bb.right and bb.top <= y <= bb.bottom:
                        return anc
            return self._mock_anchors[0] if self._mock_anchors else None

        if not _UIA_AVAILABLE:
            return None

        t0 = time.perf_counter()
        try:
            ctrl = auto.ControlFromPoint(x, y)
            if not ctrl:
                return None

            w_title = None
            p_name = None
            pid = None

            hwnd = auto.GetForegroundWindow()
            if hwnd:
                try:
                    w_title = win32gui.GetWindowText(hwnd)
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                except Exception:
                    pass

            anchor = self._convert_control_to_anchor(ctrl, window_title=w_title, process_name=p_name, process_id=pid)
            duration_ms = (time.perf_counter() - t0) * 1000.0

            action_log.log_action(
                tool="uia_inspector",
                tier=0,
                args={"action": "get_element_at_point", "x": x, "y": y, "duration_ms": duration_ms},
                decision="approved",
                result_status="SUCCESS",
                source="macro"
            )
            return anchor
        except Exception as ex:
            logger.debug(f"get_element_at_point error: {ex}")
            return None

    def inspect_foreground_window_controls(
        self,
        max_depth: int = 4,
        max_controls: int = 150
    ) -> List[UIAElementAnchor]:
        """
        Traverses controls in foreground window up to max_depth.
        Results are cached in volatile RAM for cache_ttl_sec.
        """
        # 1. Guardian Kill Switch Gate (< 25ms SLA)
        if guardian.is_halted:
            self.clear_cache()
            return []

        if self._mock_mode:
            return list(self._mock_anchors)

        if not _UIA_AVAILABLE:
            return []

        t0 = time.perf_counter()
        hwnd = auto.GetForegroundWindow()
        if not hwnd:
            return []

        cache_key = f"hwnd-{hwnd}"
        now = time.time()
        if cache_key in self._tree_cache:
            ts, cached_list = self._tree_cache[cache_key]
            if (now - ts) < self.cache_ttl_sec:
                return cached_list

        w_title = win32gui.GetWindowText(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)

        root = auto.ControlFromHandle(hwnd)
        if not root:
            return []

        anchors: List[UIAElementAnchor] = []

        def _traverse(ctrl: Any, depth: int):
            if depth > max_depth or len(anchors) >= max_controls:
                return
            anchor = self._convert_control_to_anchor(ctrl, window_title=w_title, process_id=pid, depth=depth)
            if anchor:
                anchors.append(anchor)

            for child in ctrl.GetChildren():
                _traverse(child, depth + 1)

        try:
            _traverse(root, depth=0)
            self._tree_cache[cache_key] = (now, anchors)
            duration_ms = (time.perf_counter() - t0) * 1000.0

            action_log.log_action(
                tool="uia_inspector",
                tier=0,
                args={"action": "inspect_foreground", "hwnd": hwnd, "control_count": len(anchors), "duration_ms": duration_ms},
                decision="approved",
                result_status="SUCCESS",
                source="macro"
            )
            return anchors
        except Exception as ex:
            logger.debug(f"inspect_foreground_window_controls error: {ex}")
            return anchors

    def find_element_by_fingerprint(
        self,
        fingerprint: ElementSelectorFingerprint,
        min_score: float = 0.50
    ) -> Optional[UIAElementAnchor]:
        """
        Adaptive element locator: scans window controls and selects the candidate
        with the highest fingerprint match score >= min_score.
        """
        if guardian.is_halted:
            self.clear_cache()
            return None

        candidates = self.inspect_foreground_window_controls()
        best_candidate: Optional[UIAElementAnchor] = None
        best_score = 0.0

        for cand in candidates:
            score = fingerprint.match_score(cand)
            if score > best_score:
                best_score = score
                best_candidate = cand

        if best_score >= min_score and best_candidate:
            return best_candidate

        # If fingerprint specifies fallback coords and nothing matched
        if fingerprint.fallback_coords and not best_candidate:
            x, y = fingerprint.fallback_coords
            return UIAElementAnchor(
                automation_id=fingerprint.automation_id,
                name=fingerprint.name or "Fallback Position",
                control_type=fingerprint.control_type or "Unknown",
                bounding_box=BoundingBox(left=x - 10, top=y - 10, right=x + 10, bottom=y + 10)
            )

        return None

    def build_fingerprint_from_anchor(
        self,
        anchor: UIAElementAnchor
    ) -> ElementSelectorFingerprint:
        """Constructs an ElementSelectorFingerprint from a resolved UIAElementAnchor."""
        return ElementSelectorFingerprint(
            automation_id=anchor.automation_id,
            name=anchor.name,
            control_type=anchor.control_type,
            class_name=anchor.class_name,
            window_title_pattern=anchor.window_title,
            process_name=anchor.process_name,
            fallback_coords=anchor.center
        )


uia_inspector = UIAElementInspector()
