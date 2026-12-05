"""Tests for Post-UI-Redesign Tier A Insights & Telemetry endpoints."""

from datetime import datetime
from fastapi.testclient import TestClient

from services.backend.main import app
from services.backend.safety.action_log import action_log
from services.backend.telemetry.tier_a_insights import (
    ConditionalReminderCreate,
    add_conditional_reminder,
    evaluate_conditional_reminders,
    evaluate_confidence,
    generate_weekly_digest,
    get_approval_analytics,
    get_contextual_greeting,
    get_follow_up_nudges,
    get_privacy_ledger,
    get_reasoning_trace,
    get_rewind_timeline,
    get_system_stats,
    record_reasoning_step,
)


def test_privacy_ledger_and_stats():
    action_log.log_action(
        tool="model_router",
        tier=2,
        args={"target": "cloud", "model": "nvidia/nemotron-3.5-bolt-e4b", "reason": "shareable query", "privacy": "shareable"},
        decision="approved",
        result_status="ROUTED",
        source="system",
    )
    ledger = get_privacy_ledger(limit=20)
    assert ledger.cloud_calls >= 1
    assert any(e.provider == "nvidia-cloud" for e in ledger.entries)

    stats = get_system_stats()
    assert stats.uptime_seconds >= 0.0
    assert stats.total_logged_actions >= 1


def test_approval_analytics_suggests_remember():
    for _ in range(3):
        action_log.log_action(
            tool="tier_a_test_tool",
            tier=1,
            args={"path": "notes.md"},
            decision="approved",
            result_status="SUCCESS",
        )
    analytics = get_approval_analytics()
    match = [p for p in analytics.patterns if p.tool == "tier_a_test_tool"]
    assert match
    assert match[0].approval_rate == 1.0
    assert match[0].suggest_remember is True


def test_weekly_digest_and_follow_ups_and_rewind():
    action_log.log_action(
        tool="tier_a_failed_tool",
        tier=1,
        args={},
        decision="approved",
        result_status="ERROR",
        error="simulated error",
    )
    digest = generate_weekly_digest()
    assert "Phenom Weekly Digest" in digest.markdown
    assert digest.total_actions_7d >= 1

    nudges = get_follow_up_nudges(limit=10)
    assert any(n.tool == "tier_a_failed_tool" for n in nudges)

    timeline = get_rewind_timeline(limit=20)
    assert len(timeline) >= 1


def test_confidence_reasoning_and_conditional_reminders():
    low = evaluate_confidence(0.42, "delete_note")
    assert low.level == "low"
    assert low.requires_ask_first is True

    high = evaluate_confidence(0.92, "read_note")
    assert high.level == "high"
    assert high.requires_ask_first is False

    step = record_reasoning_step("planner", "Checking local vault index", 0.88)
    assert any(s.id == step.id for s in get_reasoning_trace(10))

    add_conditional_reminder(
        ConditionalReminderCreate(
            trigger_type="project_open",
            condition="phenom-repo",
            message="Run safety audit before tagging release",
        )
    )
    matched = evaluate_conditional_reminders("Opened workspace c:\\phenom-repo in VS Code")
    assert len(matched) >= 1
    assert matched[0].triggered is True


def test_contextual_greeting_periods():
    morning = get_contextual_greeting("en", datetime(2026, 12, 5, 9, 0))
    assert morning.period == "morning"
    assert "Winter" in morning.season_note

    night_hi = get_contextual_greeting("hinglish", datetime(2026, 12, 5, 23, 30))
    assert night_hi.period == "night"


def test_tier_a_rest_endpoints_authenticated(monkeypatch):
    monkeypatch.setenv("PHENOM_SESSION_TOKEN", "tier-a-test-token")
    auth_headers = {"Authorization": "Bearer tier-a-test-token"}
    client = TestClient(app)
    assert client.get("/api/insights/privacy-ledger").status_code == 401
    for path in (
        "/api/insights/privacy-ledger",
        "/api/insights/approval-analytics",
        "/api/insights/weekly-digest",
        "/api/insights/follow-ups",
        "/api/insights/confidence?score=0.55&action=open_url",
        "/api/insights/reasoning-trace",
        "/api/insights/rewind",
        "/api/insights/reminders",
        "/api/insights/stats",
        "/api/insights/greeting?lang=en",
    ):
        resp = client.get(path, headers=auth_headers)
        assert resp.status_code == 200, f"Failed {path}: {resp.text}"
