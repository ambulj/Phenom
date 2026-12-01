"""
Phase 68-04: Packaging, Hybrid .venv Provisioner, Auto-Updater & Onboarding Readiness Tests
Covers REQ-6804-1, REQ-6804-2, REQ-6804-3, and REQ-6804-4.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from services.backend.packaging.onboarding_readiness import check_onboarding_readiness

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_nsis_packaging_exclusions_and_updater_config():
    pkg = json.loads((REPO_ROOT / "apps" / "desktop" / "package.json").read_text(encoding="utf-8"))
    build_cfg = pkg["build"]
    assert "nsis" in build_cfg["win"]["target"]
    assert build_cfg["publish"][0]["provider"] == "github"

    extra = build_cfg["extraResources"]
    assert len(extra) == 1
    filters = extra[0]["filter"]
    assert "!tests/**" in filters
    assert "!data/training/**" in filters
    assert "!**/*.db" in filters
    assert "!.pytest_cache/**" in filters


def test_hybrid_venv_provisioner_and_auto_updater_syntax():
    venv_prov = REPO_ROOT / "apps" / "desktop" / "electron" / "venvProvisioner.cjs"
    assert venv_prov.exists()
    node_script = (
        f"const vp = require({json.dumps(str(venv_prov))}); "
        "const r = vp.ensureHybridPythonVenv({cmd:'python', source:'dev_venv'}, 'C:/tmp'); "
        "if (!r.ok || r.reason !== 'dev_venv') process.exit(1);"
    )
    proc = subprocess.run(["node", "-e", node_script], capture_output=True, text=True, timeout=10)
    assert proc.returncode == 0, proc.stderr

    updater_src = (REPO_ROOT / "apps" / "desktop" / "electron" / "autoUpdater.cjs").read_text(encoding="utf-8")
    assert "autoInstallOnAppQuit = false" in updater_src
    assert "autoDownload = false" in updater_src
    assert "checkForUpdatesManual" in updater_src


def test_onboarding_readiness_schema():
    res = check_onboarding_readiness(probe_ollama=False)
    assert isinstance(res.gpu_ready, bool)
    assert isinstance(res.gpu_name, str)
    assert res.ollama_ready is False
    assert isinstance(res.telegram_ready, bool)
    assert isinstance(res.gmail_ready, bool)
