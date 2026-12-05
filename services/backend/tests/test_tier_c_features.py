"""Tests for Post-UI-Redesign Tier C Features & SAFETY.md Section 167 invariants."""

import pytest
from fastapi.testclient import TestClient

from services.backend.main import app
from services.backend.telemetry.tier_c_features import (
    FocusSignalInput,
    GhostCursorPreviewRequest,
    PrefetchRequest,
    create_ghost_cursor_preview,
    generate_voice_sketch,
    get_globe_telemetry,
    infer_focus_and_density,
    queue_prefetch,
    resolve_ghost_cursor_preview,
)


def test_prefetch_strictly_tier_0():
    ok = queue_prefetch(PrefetchRequest(key="vault_summary", source="vault", tier=0))
    assert ok.tier == 0

    with pytest.raises(ValueError, match="Tier 0"):
        queue_prefetch(PrefetchRequest(key="delete_file", source="fs", tier=1))


def test_ghost_cursor_non_auto_dismiss():
    preview = create_ghost_cursor_preview(
        GhostCursorPreviewRequest(action_label="Click Save", target_x=420, target_y=300, steps=["Move", "Click"])
    )
    assert preview.auto_dismiss is False
    assert preview.status == "pending_approval"

    confirmed = resolve_ghost_cursor_preview(preview.id, approve=True)
    assert confirmed.status == "confirmed"


def test_biometric_free_focus_and_voice_sketch_and_globe():
    deep = infer_focus_and_density(FocusSignalInput(typing_cpm=220, app_switches_per_min=1.0))
    assert deep.biometrics_used is False
    assert deep.recommended_density == "compact"

    frag = infer_focus_and_density(FocusSignalInput(typing_cpm=90, app_switches_per_min=10.0))
    assert frag.recommended_density == "comfortable"

    sketch = generate_voice_sketch("User Prompt then Safety Engine then Output")
    assert "flowchart LR" in sketch.mermaid
    assert sketch.node_count == 3

    pulses = get_globe_telemetry()
    assert len(pulses) >= 1


def test_tier_c_endpoints_authenticated(monkeypatch):
    monkeypatch.setenv("PHENOM_SESSION_TOKEN", "tier-c-test-token")
    headers = {"Authorization": "Bearer tier-c-test-token"}
    client = TestClient(app)

    assert client.get("/api/tier-c/displays").status_code == 401
    assert client.post("/api/tier-c/prefetch", json={"key": "k", "source": "s", "tier": 2}, headers=headers).status_code == 400
    assert client.post("/api/tier-c/prefetch", json={"key": "k", "source": "s", "tier": 0}, headers=headers).status_code == 200

    p_resp = client.post(
        "/api/tier-c/ghost-cursor/preview",
        json={"action_label": "Click", "target_x": 10, "target_y": 20},
        headers=headers,
    )
    assert p_resp.status_code == 200
    pid = p_resp.json()["id"]
    assert p_resp.json()["auto_dismiss"] is False
    assert client.post(f"/api/tier-c/ghost-cursor/{pid}/resolve", json={"approve": False}, headers=headers).json()["status"] == "cancelled"

    assert client.get("/api/tier-c/displays", headers=headers).status_code == 200
    assert client.get("/api/tier-c/globe-telemetry", headers=headers).status_code == 200
    assert client.post("/api/tier-c/voice-sketch", json={"prompt": "Mic then Whisper then TTS"}, headers=headers).status_code == 200
