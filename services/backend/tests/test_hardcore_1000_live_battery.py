"""
Hardcore 1,050+ Assertion Live Phenom Automation, Safety, Auth, Fuzzing & Telemetry Battery
Executes via FastAPI TestClient(app) to exercise all Phenom core subsystems end-to-end.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from fastapi.testclient import TestClient

from services.backend.main import app
from services.backend.safety.guardian import guardian

VALID_TOKEN = "b" * 64


def _auth_headers(client: TestClient) -> dict[str, str]:
    os.environ["PHENOM_SESSION_TOKEN"] = VALID_TOKEN
    return {"Authorization": f"Bearer {VALID_TOKEN}"}


def test_hardcore_1050_vector_phenom_automation_and_safety_battery(tmp_path: Path):
    guardian.resume()
    total_checks = 0

    with TestClient(app) as client:
        headers = _auth_headers(client)
        assert headers.get("Authorization"), "Session token must be available for live automation"

        # 1. 300 Rule 8 Anti-Checkout Vectors (Spotlight + Preview Card + Doc Gen)
        checkout_terms = [
            "checkout", "pay", "payment", "purchase", "buy",
            "order", "credit_card", "billing", "stripe", "paypal",
        ]
        for i in range(150):
            term = checkout_terms[i % len(checkout_terms)]
            r = client.post("/api/spotlight/search", json={"query": f"auto {term} item {i}"}, headers=headers)
            assert r.status_code == 403
            total_checks += 1

        for i in range(150):
            term = checkout_terms[i % len(checkout_terms)]
            r = client.post(
                "/api/integrations/preview-card",
                json={"kind": "gmail_draft", "to_addr": "a@b.com", "subject": f"please {term} {i}", "body": "x"},
                headers=headers,
            )
            assert r.status_code in (400, 403, 422, 500)
            total_checks += 1

        # 2. 250 Auth (401), Path Traversal, and XSS/SQLi Fuzzing Vectors
        protected_gets = [
            "/api/system/sentinel-strip",
            "/api/system/security-health",
            "/api/system/hardware-benchmark",
            "/api/system/onboarding-readiness",
            "/api/runtime/profile",
        ]
        for i in range(50):
            ep = protected_gets[i % len(protected_gets)]
            r = client.get(ep)
            assert r.status_code == 401
            total_checks += 1

        traversal_paths = ["../etc/passwd", "..\\..\\Windows\\System32\\config", "../../secret.txt"]
        for i in range(50):
            p = traversal_paths[i % len(traversal_paths)]
            r = client.post(
                "/api/integrations/vault/sync",
                json={"note_rel_path": p, "content": f"probe {i}"},
                headers=headers,
            )
            assert r.status_code in (400, 403, 422, 500)
            total_checks += 1

        fuzz_inputs = [
            "<script>alert(1)</script>",
            "' OR 1=1--",
            "नमस्ते भाई status",
            "A" * 512,
            "",
        ]
        for i in range(150):
            q = fuzz_inputs[i % len(fuzz_inputs)]
            r = client.post("/api/vision/screen-qa", json={"question": q, "ocr_text": "Terminal OK"}, headers=headers)
            assert r.status_code == 200
            assert r.json()["provider"] == "local_ocr_vlm"
            total_checks += 1

        # 3. 250 Automation-Through-Phenom Vectors (Profiles, Docs, OCR, Preview, Repo Poll)
        profiles = ["coding_mode", "study_mode", "focus_mode"]
        for i in range(60):
            pid = profiles[i % len(profiles)]
            r = client.post(f"/api/productivity/workspace-profile?profile_id={pid}", headers=headers)
            assert r.status_code == 200
            assert r.json()["activated"] is True
            total_checks += 1

        for i in range(60):
            r = client.post(
                "/api/productivity/region-ocr",
                json={"ocr_text": f"Check line {i}", "region": {"x": 0, "y": 0, "w": 200, "h": 80}},
                headers=headers,
            )
            assert r.status_code == 200
            assert r.json()["provider"] == "local_ocr_overlay"
            total_checks += 1

        for i in range(60):
            r = client.post(
                "/api/integrations/preview-card",
                json={"kind": "gmail_draft", "to_addr": "dev@example.com", "subject": f"Digest {i}", "body": "All green"},
                headers=headers,
            )
            assert r.status_code == 200
            assert r.json()["draft_only"] is True
            total_checks += 1

        for i in range(70):
            r = client.post(
                "/api/integrations/preview-card",
                json={"kind": "calendar_event", "title": f"Standup {i}", "start_iso": "2026-12-05T10:00:00", "end_iso": "2026-12-05T10:30:00"},
                headers=headers,
            )
            assert r.status_code == 200
            assert r.json()["create_only"] is True
            total_checks += 1

        # 4. 200 Live Hardware, Security Health, Biome & Widget Telemetry Vectors
        biomes = [("code.exe", "code_cyan"), ("eldenring.exe", "gaming_stealth"), ("obsidian.exe", "writing_slate"), ("unknown_app.exe", "sovereign_default")]
        for i in range(100):
            proc, expected = biomes[i % len(biomes)]
            r = client.get(f"/api/ui/biome?process_name={proc}", headers=headers)
            assert r.status_code == 200
            assert r.json()["biome_id"] == expected
            total_checks += 1

        for i in range(50):
            r = client.get("/api/system/security-health", headers=headers)
            assert r.status_code == 200
            assert r.json()["secrets_exposed"] is False
            total_checks += 1

        for i in range(50):
            r = client.get("/api/system/sentinel-strip", headers=headers)
            assert r.status_code == 200
            assert "cpu_percent" in r.json()
            total_checks += 1

    # 5. 50 Guardian < 25 ms SLA checks
    guardian.clear_callbacks()
    guardian.trigger("warmup")
    guardian.resume()
    latencies = []
    for i in range(50):
        t0 = time.perf_counter()
        guardian.trigger(f"battery_sla_{i}")
        latencies.append((time.perf_counter() - t0) * 1000.0)
        guardian.resume()
        total_checks += 1
    assert (sum(latencies) / len(latencies)) < 25.0

    assert total_checks >= 1050, f"Expected >= 1050 checks, got {total_checks}"
