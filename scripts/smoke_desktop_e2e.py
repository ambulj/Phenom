"""
Phase 71-04: Unified Desktop & Backend Smoke Runner
Runs:
1. Import audit (services/backend/scripts/audit_imports.py)
2. mypy typecheck across Phase 66-71 typed modules
3. Frontend build (tsc && vite build)
4. Playwright E2E + Accessibility + Live FastAPI TestClient gate
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str]) -> None:
    print(f"[smoke] Running: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(REPO_ROOT), shell=False)
    if res.returncode != 0:
        sys.exit(res.returncode)


def main() -> None:
    py = sys.executable
    _run([py, "services/backend/scripts/audit_imports.py"])
    _run([
        py, "-m", "mypy",
        "--explicit-package-bases", "--namespace-packages",
        "--ignore-missing-imports", "--follow-imports=silent",
        "services/backend/routers/system_router.py",
        "services/backend/routers/voice_vision_router.py",
        "services/backend/routers/workflows_router.py",
        "services/backend/routers/integrations_router.py",
    ])
    _run(["npm.cmd" if sys.platform == "win32" else "npm", "run", "build", "--prefix", "apps/desktop"])
    _run([
        py, "-m", "pytest", "-q",
        "services/backend/tests/test_ui_e2e_playwright.py",
        "services/backend/tests/test_phase69_04_security_and_a11y.py",
        "services/backend/tests/test_phase70_04_live_desktop_e2e.py",
    ])
    print("[smoke] ALL GATES PASSED.")


if __name__ == "__main__":
    main()
