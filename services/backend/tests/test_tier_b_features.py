"""Tests for Post-UI-Redesign Tier B Features (Items 11-24)."""

from fastapi.testclient import TestClient

from services.backend.main import app
from services.backend.safety.action_log import action_log
from services.backend.telemetry.tier_b_features import (
    CitationRequest,
    analyze_diff_risk,
    ask_past_self,
    build_citation,
    check_dependency_health,
    compute_commute_nudge,
    compute_deadline_risk,
    format_agent_log_cue,
    generate_commit_message,
    get_relationship_graph,
    get_while_you_were_out_digest,
    parse_package_tracking,
    parse_voice_correction,
    run_self_critique,
)


def test_graph_and_past_self():
    graph = get_relationship_graph()
    assert len(graph.nodes) >= 1

    action_log.log_action(
        tool="tier_b_past_decision_tool",
        tier=0,
        args={"topic": "architecture"},
        decision="auto",
        result_status="SUCCESS",
    )
    hits = ask_past_self("tier_b_past_decision_tool")
    assert len(hits) >= 1


def test_commute_package_critique_and_voice_correction():
    urgent = compute_commute_nudge(minutes_to_event=20, est_travel_minutes=18)
    assert urgent.status == "urgent"

    pkgs = parse_package_tracking("Order shipped via UPS 1Z999AA10123456784 - Out for delivery")
    assert len(pkgs) == 1
    assert pkgs[0].carrier == "UPS"
    assert pkgs[0].status == "Out for delivery"

    critique = run_self_critique("try:\n    x = 1\nexcept:\n    pass", kind="code")
    assert critique.passed is False
    assert any("Bare except" in i for i in critique.issues)

    vc = parse_voice_correction("Open Chrome wait no open Firefox")
    assert vc.corrections_applied == 1
    assert vc.resolved_command == "open Firefox"


def test_pr_review_commit_deps_deadline_citation_and_cues():
    pr = analyze_diff_risk("diff --git a/services/backend/safety/engine.py b/services/backend/safety/engine.py\n+x = 1")
    assert pr.files_changed == 1
    assert any("Rule 13" in f for f in pr.risk_flags)

    assert generate_commit_message("add tier b endpoints", "tier-b") == "feat(tier-b): add tier b endpoints"

    deps = check_dependency_health(".")
    assert deps.total >= 1

    risk = compute_deadline_risk("Paper submission", hours_remaining=4.0, progress_pct=10.0)
    assert risk.level == "high"

    cit = build_citation(CitationRequest(title="Phenom Deck", author="Sharma, A.", year=2026, doi="10.1000/test"))
    assert "@article{sharma2026," in cit.bibtex
    assert "2026" in cit.apa

    cue = format_agent_log_cue("researcher", "Found 3 notes")
    assert cue.badge == "RESEARCH"

    digest = get_while_you_were_out_digest(4)
    assert digest.since_hours == 4


def test_tier_b_endpoints_authenticated(monkeypatch):
    monkeypatch.setenv("PHENOM_SESSION_TOKEN", "tier-b-test-token")
    headers = {"Authorization": "Bearer tier-b-test-token"}
    client = TestClient(app)

    assert client.get("/api/tier-b/graph").status_code == 401
    for path in (
        "/api/tier-b/graph",
        "/api/tier-b/past-self?q=model",
        "/api/tier-b/commute",
        "/api/tier-b/deps-health",
        "/api/tier-b/deadline-risk",
        "/api/tier-b/while-you-were-out",
    ):
        r = client.get(path, headers=headers)
        assert r.status_code == 200, f"GET {path} failed: {r.text}"

    assert client.post("/api/tier-b/voice-correction", json={"transcript": "send mail actually cancel"}, headers=headers).status_code == 200
    assert client.post("/api/tier-b/citations", json={"title": "Test", "author": "Doe, J.", "year": 2026}, headers=headers).status_code == 200
