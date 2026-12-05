"""
Phenom Tier A Insights & Telemetry Service (Post-UI-Redesign Phase)
Implements read-only Tier 0 views, suggestion heuristics, and Tier 1 conditional reminders
without modifying services/backend/safety/ or bypassing any risk tiers.
"""

from __future__ import annotations

import json
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from services.backend.safety.action_log import action_log

_PROCESS_START_MONOTONIC = time.monotonic()
_PROCESS_START_ISO = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------

class PrivacyLedgerEntry(BaseModel):
    id: str
    timestamp: str
    target: str
    provider: str
    model: str
    privacy_label: str
    decision: str
    reason: str


class PrivacyLedgerResponse(BaseModel):
    entries: List[PrivacyLedgerEntry]
    cloud_calls: int
    local_calls: int


class ApprovalPatternSuggestion(BaseModel):
    tool: str
    approved_count: int
    denied_count: int
    total_count: int
    approval_rate: float
    suggest_remember: bool
    suggestion_text: str


class ApprovalAnalyticsResponse(BaseModel):
    patterns: List[ApprovalPatternSuggestion]


class WeeklyDigestResponse(BaseModel):
    generated_at: str
    title: str
    markdown: str
    total_actions_7d: int
    cloud_routes_7d: int


class FollowUpNudge(BaseModel):
    id: str
    tool: str
    status: str
    suggestion: str
    timestamp: str


class ConfidenceEvaluation(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    level: Literal["high", "medium", "low"]
    requires_ask_first: bool
    reason: str


class ReasoningStep(BaseModel):
    id: str
    timestamp: str
    stage: str
    summary: str
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)


class RewindStep(BaseModel):
    id: str
    timestamp: str
    tool: str
    tier: int
    decision: str
    result_status: str
    source: str
    model: Optional[str] = None


class ConditionalReminderCreate(BaseModel):
    trigger_type: Literal["project_open", "app_focus", "keyword"] = "project_open"
    condition: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=400)


class ConditionalReminder(BaseModel):
    id: str
    created_at: str
    trigger_type: Literal["project_open", "app_focus", "keyword"]
    condition: str
    message: str
    triggered: bool = False
    triggered_at: Optional[str] = None


class SystemStatsResponse(BaseModel):
    uptime_seconds: float
    started_at: str
    total_logged_actions: int
    cloud_routes: int
    local_routes: int
    pending_conditional_reminders: int


class ContextualGreetingResponse(BaseModel):
    greeting: str
    period: str
    season_note: str


# ---------------------------------------------------------------------------
# In-memory ring buffers (metadata-only, zero secrets)
# ---------------------------------------------------------------------------

_reasoning_trace: Deque[ReasoningStep] = deque(maxlen=100)
_conditional_reminders: List[ConditionalReminder] = []


def _parse_args_safe(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return {}


# ---------------------------------------------------------------------------
# 1. Privacy Ledger (Tier 0)
# ---------------------------------------------------------------------------

def get_privacy_ledger(limit: int = 50) -> PrivacyLedgerResponse:
    rows = action_log.list_entries(limit=max(limit * 4, 200))
    entries: List[PrivacyLedgerEntry] = []
    cloud_calls = 0
    local_calls = 0

    for row in rows:
        if row.get("tool") != "model_router":
            continue
        args = _parse_args_safe(row.get("arguments_redacted"))
        target = str(args.get("target") or "local")
        model_name = str(args.get("model") or row.get("model") or "local-8b")
        provider = "nvidia-cloud" if target == "cloud" else "local-ollama"
        if target == "cloud":
            cloud_calls += 1
        else:
            local_calls += 1

        if len(entries) < limit:
            entries.append(
                PrivacyLedgerEntry(
                    id=str(row.get("id") or ""),
                    timestamp=str(row.get("timestamp") or ""),
                    target=target,
                    provider=provider,
                    model=model_name,
                    privacy_label=str(args.get("privacy") or "private"),
                    decision=str(row.get("decision") or "auto"),
                    reason=str(args.get("reason") or "Router decision")[:240],
                )
            )

    return PrivacyLedgerResponse(
        entries=entries,
        cloud_calls=cloud_calls,
        local_calls=local_calls,
    )


# ---------------------------------------------------------------------------
# 2. Approval Analytics (Tier 1 suggestion heuristic)
# ---------------------------------------------------------------------------

def get_approval_analytics() -> ApprovalAnalyticsResponse:
    rows = action_log.list_entries(limit=300)
    counts: Dict[str, Dict[str, int]] = defaultdict(lambda: {"approved": 0, "denied": 0})

    for row in rows:
        tool = str(row.get("tool") or "")
        if not tool or tool == "model_router":
            continue
        tier = int(row.get("tier") or 0)
        if tier != 1:
            continue
        decision = str(row.get("decision") or "").lower()
        if decision in ("approved", "auto"):
            counts[tool]["approved"] += 1
        elif decision in ("denied", "blocked", "rejected"):
            counts[tool]["denied"] += 1

    patterns: List[ApprovalPatternSuggestion] = []
    for tool, stat in counts.items():
        approved = stat["approved"]
        denied = stat["denied"]
        total = approved + denied
        if total == 0:
            continue
        rate = round(approved / total, 3)
        suggest = rate >= 0.90 and total >= 3
        pct = int(round(rate * 100))
        suggestion_text = (
            f"You approved {pct}% of '{tool}' ({approved}/{total}). Remember this Tier 1 pattern?"
            if suggest
            else f"{pct}% approval rate across {total} runs."
        )
        patterns.append(
            ApprovalPatternSuggestion(
                tool=tool,
                approved_count=approved,
                denied_count=denied,
                total_count=total,
                approval_rate=rate,
                suggest_remember=suggest,
                suggestion_text=suggestion_text,
            )
        )

    patterns.sort(key=lambda p: (not p.suggest_remember, -p.total_count))
    return ApprovalAnalyticsResponse(patterns=patterns)


# ---------------------------------------------------------------------------
# 3. Weekly Digest Note (Tier 0)
# ---------------------------------------------------------------------------

def generate_weekly_digest() -> WeeklyDigestResponse:
    now = datetime.now(timezone.utc)
    rows = action_log.list_entries(limit=500)
    total = len(rows)
    cloud = 0
    tools_count: Dict[str, int] = defaultdict(int)

    for row in rows:
        tool = str(row.get("tool") or "unknown")
        tools_count[tool] += 1
        if tool == "model_router":
            args = _parse_args_safe(row.get("arguments_redacted"))
            if args.get("target") == "cloud":
                cloud += 1

    top_tools = sorted(tools_count.items(), key=lambda kv: -kv[1])[:5]
    top_lines = "\n".join(f"- `{name}`: {cnt} runs" for name, cnt in top_tools) or "- No tool runs recorded yet."

    title = f"Phenom Weekly Digest ({now.strftime('%Y-%m-%d')})"
    md = (
        f"# {title}\n\n"
        f"- **Total Recorded Actions**: {total}\n"
        f"- **Cloud Escalations**: {cloud}\n"
        f"- **Pending Conditional Reminders**: {sum(1 for r in _conditional_reminders if not r.triggered)}\n\n"
        f"## Top Activity\n{top_lines}\n"
    )
    return WeeklyDigestResponse(
        generated_at=now.isoformat(),
        title=title,
        markdown=md,
        total_actions_7d=total,
        cloud_routes_7d=cloud,
    )


# ---------------------------------------------------------------------------
# 4. "Did you mean to..." Follow-ups (Tier 0)
# ---------------------------------------------------------------------------

def get_follow_up_nudges(limit: int = 5) -> List[FollowUpNudge]:
    rows = action_log.list_entries(limit=100)
    nudges: List[FollowUpNudge] = []
    for row in rows:
        status = str(row.get("result_status") or "").upper()
        decision = str(row.get("decision") or "").lower()
        if status in ("ERROR", "FAILED", "CANCELLED", "TIMEOUT") or decision == "denied":
            tool = str(row.get("tool") or "task")
            nudges.append(
                FollowUpNudge(
                    id=str(row.get("id") or ""),
                    tool=tool,
                    status=status or decision.upper(),
                    suggestion=f"Did you mean to retry or adjust '{tool}' after its recent {status or decision}?",
                    timestamp=str(row.get("timestamp") or ""),
                )
            )
            if len(nudges) >= limit:
                break
    return nudges


# ---------------------------------------------------------------------------
# 5. Confidence Meter Evaluation
# ---------------------------------------------------------------------------

def evaluate_confidence(score: float, action_name: str = "action") -> ConfidenceEvaluation:
    clamped = max(0.0, min(1.0, float(score)))
    if clamped >= 0.80:
        return ConfidenceEvaluation(
            score=clamped,
            level="high",
            requires_ask_first=False,
            reason=f"High confidence ({int(clamped * 100)}%) for {action_name}.",
        )
    if clamped >= 0.60:
        return ConfidenceEvaluation(
            score=clamped,
            level="medium",
            requires_ask_first=False,
            reason=f"Moderate confidence ({int(clamped * 100)}%) for {action_name}.",
        )
    return ConfidenceEvaluation(
        score=clamped,
        level="low",
        requires_ask_first=True,
        reason=f"Low confidence ({int(clamped * 100)}%) for {action_name} — downgraded to ask-first.",
    )


# ---------------------------------------------------------------------------
# 6. Visible Reasoning Trace (Tier 0)
# ---------------------------------------------------------------------------

def record_reasoning_step(stage: str, summary: str, confidence: float = 0.85) -> ReasoningStep:
    step = ReasoningStep(
        id=str(uuid.uuid4()),
        timestamp=datetime.now(timezone.utc).isoformat(),
        stage=stage[:40],
        summary=summary[:240],
        confidence=max(0.0, min(1.0, confidence)),
    )
    _reasoning_trace.appendleft(step)
    return step


def get_reasoning_trace(limit: int = 20) -> List[ReasoningStep]:
    return list(_reasoning_trace)[:limit]


# ---------------------------------------------------------------------------
# 7. Rewind View (Tier 0)
# ---------------------------------------------------------------------------

def get_rewind_timeline(limit: int = 40) -> List[RewindStep]:
    rows = action_log.list_entries(limit=limit)
    timeline: List[RewindStep] = []
    for row in reversed(rows):
        timeline.append(
            RewindStep(
                id=str(row.get("id") or ""),
                timestamp=str(row.get("timestamp") or ""),
                tool=str(row.get("tool") or ""),
                tier=int(row.get("tier") or 0),
                decision=str(row.get("decision") or ""),
                result_status=str(row.get("result_status") or ""),
                source=str(row.get("source") or "desktop"),
                model=row.get("model"),
            )
        )
    return timeline


# ---------------------------------------------------------------------------
# 8. Future-Self Conditional Reminders (Tier 1)
# ---------------------------------------------------------------------------

def add_conditional_reminder(payload: ConditionalReminderCreate) -> ConditionalReminder:
    reminder = ConditionalReminder(
        id=str(uuid.uuid4()),
        created_at=datetime.now(timezone.utc).isoformat(),
        trigger_type=payload.trigger_type,
        condition=payload.condition.strip(),
        message=payload.message.strip(),
    )
    _conditional_reminders.append(reminder)
    return reminder


def list_conditional_reminders() -> List[ConditionalReminder]:
    return list(_conditional_reminders)


def evaluate_conditional_reminders(context_text: str) -> List[ConditionalReminder]:
    ctx = (context_text or "").lower()
    if not ctx:
        return []
    matched: List[ConditionalReminder] = []
    now_iso = datetime.now(timezone.utc).isoformat()
    for rem in _conditional_reminders:
        if not rem.triggered and rem.condition.lower() in ctx:
            rem.triggered = True
            rem.triggered_at = now_iso
            matched.append(rem)
    return matched


# ---------------------------------------------------------------------------
# 9. Stats / Uptime View
# ---------------------------------------------------------------------------

def get_system_stats() -> SystemStatsResponse:
    ledger = get_privacy_ledger(limit=100)
    rows = action_log.list_entries(limit=500)
    return SystemStatsResponse(
        uptime_seconds=round(time.monotonic() - _PROCESS_START_MONOTONIC, 2),
        started_at=_PROCESS_START_ISO,
        total_logged_actions=len(rows),
        cloud_routes=ledger.cloud_calls,
        local_routes=ledger.local_calls,
        pending_conditional_reminders=sum(1 for r in _conditional_reminders if not r.triggered),
    )


# ---------------------------------------------------------------------------
# 10. Seasonal / Contextual Greeting Tone
# ---------------------------------------------------------------------------

def get_contextual_greeting(lang: str = "en", now: Optional[datetime] = None) -> ContextualGreetingResponse:
    current = now or datetime.now()
    hour = current.hour
    month = current.month

    if 5 <= hour < 12:
        period = "morning"
        greeting = "Subah bakhair! Ready to tackle the morning queue." if lang == "hinglish" else "Good morning. Command Deck is ready."
    elif 12 <= hour < 17:
        period = "afternoon"
        greeting = "Good afternoon! Mid-day systems nominal." if lang != "hinglish" else "Dopahar ka update: sab systems nominal hain."
    elif 17 <= hour < 22:
        period = "evening"
        greeting = "Good evening. Wrapping up or starting a deep-focus sprint?" if lang != "hinglish" else "Shaam ho gayi — wrap-up karein ya focus sprint?"
    else:
        period = "night"
        greeting = "Late-night ops mode active. Keeping brightness calm." if lang != "hinglish" else "Raat ka ops mode ON hai. Calm focus mode active."

    if month in (12, 1, 2):
        season_note = "Winter focus season"
    elif month in (3, 4, 5):
        season_note = "Spring build cycle"
    elif month in (6, 7, 8, 9):
        season_note = "Monsoon deep-work window"
    else:
        season_note = "Autumn sprint season"

    return ContextualGreetingResponse(greeting=greeting, period=period, season_note=season_note)
