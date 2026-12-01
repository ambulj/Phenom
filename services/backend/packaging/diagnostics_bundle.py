"""
Phase 69-01: Rule 11-Redacted Diagnostics Zip Exporter & RTX 3050 Hardware Benchmark
- Exports redacted system profile, dependency versions, and action_log summary to
  Documents/PhenomDiagnostics/phenom-diag-<ts>.zip (zero secrets, file contents, or audio).
- Benchmarks installed CUDA, Ollama, and VoiceStudio readiness without auto-pulling models.
"""

from __future__ import annotations

import json
import platform
import re
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.request import urlopen

from pydantic import BaseModel, Field

from services.backend.packaging.onboarding_readiness import check_onboarding_readiness
from services.backend.runtime.profiler import profile_runtime
from services.backend.safety.action_log import action_log
from services.backend.safety.guardian import guardian

_SECRET_RE = re.compile(
    r"(?i)(nvapi-[a-zA-Z0-9_\-]+|ghp_[a-zA-Z0-9]+|sk-[a-zA-Z0-9_\-]+|"
    r"\b\d{9,10}:[A-Za-z0-9_\-]{20,}\b|"
    r"(?:password|secret|token|api_key|app_password)\s*[:=]\s*['\"]?[^\s'\";,}]+)"
)


def redact_secrets(text: str) -> str:
    """Redacts API keys, tokens, and password assignments per Rule 11."""
    return _SECRET_RE.sub("[REDACTED]", text or "")


class DiagnosticsExportResult(BaseModel):
    exported: bool
    zip_path: Optional[str] = None
    size_bytes: int = 0
    halted: bool = False


class HardwareBenchmarkResult(BaseModel):
    gpu_name: str
    vram_used_mb: float
    vram_total_mb: float
    vram_within_budget: bool
    cuda_available: bool
    installed_ollama_models: List[str] = Field(default_factory=list)
    voicestudio_online: bool = False
    benchmark_ms: float = 0.0
    halted: bool = False


def export_redacted_diagnostics_zip(
    output_dir: Optional[str | Path] = None,
    extra_log_lines: Optional[List[str]] = None,
) -> DiagnosticsExportResult:
    """Exports a Rule 11-redacted diagnostics zip to Documents/PhenomDiagnostics/."""
    if guardian.is_halted:
        return DiagnosticsExportResult(exported=False, halted=True)

    target_dir = (
        Path(output_dir)
        if output_dir
        else (Path.home() / "Documents" / "PhenomDiagnostics")
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    zip_path = target_dir / f"phenom-diag-{ts}.zip"

    profile = profile_runtime().model_dump()
    readiness = check_onboarding_readiness(probe_ollama=False).model_dump()
    meta = {
        "python": platform.python_version(),
        "os": platform.platform(),
        "runtime_profile": profile,
        "onboarding_readiness": readiness,
    }

    raw_logs = extra_log_lines or []
    try:
        recent = action_log.list_entries(limit=25)
        for entry in recent:
            raw_logs.append(json.dumps({
                "tool": entry.get("tool"),
                "tier": entry.get("tier"),
                "decision": entry.get("decision"),
                "result_status": entry.get("result_status"),
            }))
    except Exception:
        pass

    redacted_logs = "\n".join(redact_secrets(line) for line in raw_logs)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("diagnostics_meta.json", redact_secrets(json.dumps(meta, indent=2)))
        zf.writestr("action_log_redacted.txt", redacted_logs)

    action_log.log_action(
        tool="packaging.export_diagnostics",
        tier=1,
        args={"zip_path": str(zip_path)},
        decision="auto",
        result_status="success",
    )
    return DiagnosticsExportResult(
        exported=True,
        zip_path=str(zip_path),
        size_bytes=zip_path.stat().st_size,
    )


def run_rtx3050_benchmark() -> HardwareBenchmarkResult:
    """
    Benchmarks installed CUDA, Ollama 8B models, and VoiceStudio without auto-pulling models.
    """
    if guardian.is_halted:
        return HardwareBenchmarkResult(
            gpu_name="Halted",
            vram_used_mb=0.0,
            vram_total_mb=0.0,
            vram_within_budget=True,
            cuda_available=False,
            halted=True,
        )

    t0 = time.perf_counter()
    snap = profile_runtime()

    cuda_ok = False
    try:
        import torch
        cuda_ok = bool(torch.cuda.is_available())
    except Exception:
        cuda_ok = False

    ollama_models: List[str] = []
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=0.8) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                ollama_models = [str(m.get("name")) for m in data.get("models", []) if m.get("name")]
    except Exception:
        pass

    vs_online = False
    try:
        with urlopen("http://127.0.0.1:3900/health", timeout=0.5) as resp:
            vs_online = resp.status == 200
    except Exception:
        pass

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return HardwareBenchmarkResult(
        gpu_name=snap.gpu_name,
        vram_used_mb=snap.gpu_vram_used_mb,
        vram_total_mb=snap.gpu_vram_total_mb,
        vram_within_budget=snap.vram_within_budget,
        cuda_available=cuda_ok,
        installed_ollama_models=ollama_models,
        voicestudio_online=vs_online,
        benchmark_ms=elapsed_ms,
    )
