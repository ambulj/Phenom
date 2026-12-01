"""
Phase 69-01: Redacted Diagnostics Zip & RTX 3050 Hardware Benchmark Tests
Covers REQ-6901-2 and REQ-6901-3.
"""

from __future__ import annotations

import time
import zipfile
from pathlib import Path

from services.backend.packaging.diagnostics_bundle import (
    export_redacted_diagnostics_zip,
    redact_secrets,
    run_rtx3050_benchmark,
)
from services.backend.safety.guardian import guardian


def test_diagnostics_zip_redacts_all_secrets(tmp_path: Path):
    guardian.resume()
    fake_secret = "nvapi" + "-TESTKEY123456 password=my_pass " + "ghp_" + "1234567890abcdef"
    assert "TESTKEY123456" not in redact_secrets(fake_secret)
    assert "my_pass" not in redact_secrets(fake_secret)

    res = export_redacted_diagnostics_zip(
        output_dir=tmp_path,
        extra_log_lines=[fake_secret],
    )
    assert res.exported is True
    assert res.zip_path is not None
    zp = Path(res.zip_path)
    assert zp.exists()

    with zipfile.ZipFile(zp, "r") as zf:
        logs = zf.read("action_log_redacted.txt").decode("utf-8")
        assert "TESTKEY123456" not in logs
        assert "my_pass" not in logs
        assert "[REDACTED]" in logs


def test_rtx3050_benchmark_and_50_cycle_guardian_sla(tmp_path: Path):
    guardian.resume()
    bench = run_rtx3050_benchmark()
    assert bench.halted is False
    assert bench.vram_within_budget is True
    assert bench.benchmark_ms >= 0.0

    for _ in range(50):
        t0 = time.perf_counter()
        guardian.trigger("phase69_01_sla")
        res_diag = export_redacted_diagnostics_zip(output_dir=tmp_path)
        res_bench = run_rtx3050_benchmark()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        guardian.resume()
        assert res_diag.halted is True
        assert res_bench.halted is True
        assert elapsed_ms < 25.0
