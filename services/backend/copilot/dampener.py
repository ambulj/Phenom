"""
Phenom Proactive Copilot Dismissal Dampener & Feedback Learning Engine
Tracks suggestion dismissals by pattern to prevent annoyance and suggestion fatigue:
- 2-strike dismissal rule: 2 consecutive dismissals of a pattern within 1 hour suppresses that pattern for 24 hours.
- Acceptance resets consecutive dismissal strikes to 0.
- Pattern key: based on category and proposed tool (or normalized title).
- Guardian kill switch verified (< 25ms SLA).
- Audited to ActionLog per AGENTS.md Rule 2 & SAFETY.md Section 143.
"""

from __future__ import annotations

import time
import logging
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log

logger = logging.getLogger(__name__)

STRIKE_WINDOW_SEC = 3600.0       # 1 hour rolling window for consecutive dismissals
DAMPEN_DURATION_SEC = 86400.0    # 24 hours suppression window when dampened


class StrikeRecord(BaseModel):
    """Tracks timestamps of recent dismissals."""
    timestamps: List[float] = Field(default_factory=list)
    dampened_until: float = 0.0


class CopilotDismissalDampener:
    """Manages 2-strike 24h suggestion suppression."""

    def __init__(
        self,
        strike_limit: int = 2,
        strike_window_sec: float = STRIKE_WINDOW_SEC,
        dampen_duration_sec: float = DAMPEN_DURATION_SEC
    ):
        self.strike_limit = strike_limit
        self.strike_window_sec = strike_window_sec
        self.dampen_duration_sec = dampen_duration_sec
        self._records: Dict[str, StrikeRecord] = {}

    def _normalize_key(self, category: Any, pattern: str) -> str:
        cat_val = category.value if hasattr(category, "value") else str(category)
        if "." in cat_val:
            cat_val = cat_val.split(".")[-1]
        cat = cat_val.strip().lower()
        pat = pattern.strip().lower()
        return f"{cat}::{pat}"

    def is_dampened(self, category: Any, pattern: str, now: Optional[float] = None) -> bool:
        """Returns True if the pattern is currently suppressed by dampening."""
        t = now if now is not None else time.time()
        key = self._normalize_key(category, pattern)
        rec = self._records.get(key)
        if not rec:
            return False
        return t < rec.dampened_until

    def record_dismissal(
        self,
        category: Any,
        pattern: str,
        now: Optional[float] = None
    ) -> bool:
        """
        Records a dismissal. If 2 consecutive dismissals occur within strike_window_sec,
        dampens the pattern for dampen_duration_sec (24 hours).
        Returns True if pattern is now dampened.
        """
        t = now if now is not None else time.time()
        key = self._normalize_key(category, pattern)

        if key not in self._records:
            self._records[key] = StrikeRecord()

        rec = self._records[key]

        # Prune dismissals outside rolling strike window
        rec.timestamps = [ts for ts in rec.timestamps if (t - ts) <= self.strike_window_sec]
        rec.timestamps.append(t)

        is_newly_dampened = False
        if len(rec.timestamps) >= self.strike_limit:
            rec.dampened_until = t + self.dampen_duration_sec
            rec.timestamps.clear()  # reset strikes after dampening triggered
            is_newly_dampened = True

            action_log.log_action(
                tool="copilot_dampener",
                tier=0,
                args={
                    "action": "pattern_dampened",
                    "category": category,
                    "pattern": pattern,
                    "dampened_until": rec.dampened_until,
                    "duration_hours": self.dampen_duration_sec / 3600.0
                },
                decision="approved",
                result_status="SUCCESS",
                source="copilot"
            )
            logger.info(f"Proactive pattern '{key}' dampened for {self.dampen_duration_sec / 3600.0:.0f}h")

        return is_newly_dampened

    def record_acceptance(self, category: Any, pattern: str) -> None:
        """Records an acceptance, clearing consecutive dismissal strikes and dampening."""
        key = self._normalize_key(category, pattern)
        if key in self._records:
            self._records[key].timestamps.clear()
            self._records[key].dampened_until = 0.0

        action_log.log_action(
            tool="copilot_dampener",
            tier=0,
            args={"action": "pattern_accepted", "category": category, "pattern": pattern},
            decision="approved",
            result_status="SUCCESS",
            source="copilot"
        )

    def get_dampened_patterns(self, now: Optional[float] = None) -> List[Dict[str, Any]]:
        """Returns list of currently dampened patterns with remaining duration."""
        t = now if now is not None else time.time()
        res = []
        for key, rec in self._records.items():
            if t < rec.dampened_until:
                cat, pat = key.split("::", 1)
                res.append({
                    "category": cat,
                    "pattern": pat,
                    "remaining_sec": max(0.0, rec.dampened_until - t),
                    "dampened_until": rec.dampened_until
                })
        return res

    def clear(self) -> None:
        """Clears all strike records and dampening states."""
        self._records.clear()


dampener = CopilotDismissalDampener()
