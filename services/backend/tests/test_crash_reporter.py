"""Tests for Phase 7-05 CrashReporter (strips API keys & passwords, keeps file paths & chat excerpts)."""

import json
from pathlib import Path

from services.backend.packaging.crash_reporter import CrashReporter


def test_crash_reporter_strips_keys_and_passwords_keeps_paths_and_chat(tmp_path: Path):
    reporter = CrashReporter(logs_dir=str(tmp_path))

    # Construct synthetic secret patterns at runtime to satisfy pre-commit secret guard
    fake_nvidia = "nvapi-" + "AbCdEfGhIjKlMnOpQrStUvWx"
    fake_oauth = "ya29." + "a0ARrdaM_exampleOAuthToken12345"
    fake_pw = "MyS3cretPass!"

    try:
        raise RuntimeError(
            f"Auth failed for C:\\Phenom\\docs\\notes.txt with key={fake_nvidia} "
            f"Bearer {fake_oauth} password={fake_pw} | user chat: 'summarize my notes'"
        )
    except RuntimeError as exc:
        crash_file = reporter.log_crash(exc, context="unit_test")

    assert Path(crash_file).exists()

    report = reporter.export_sanitized_report()
    assert report["total_crashes"] == 1
    serialized = json.dumps(report)

    # Secrets must be stripped
    assert fake_nvidia not in serialized
    assert fake_oauth not in serialized
    assert fake_pw not in serialized
    assert "[REDACTED_NVIDIA_KEY]" in serialized
    assert "[REDACTED_OAUTH_TOKEN]" in serialized

    # File paths and chat excerpts must be preserved per Phase 7-05 policy
    assert "notes.txt" in serialized
    assert "summarize my notes" in serialized
