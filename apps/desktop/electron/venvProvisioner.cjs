/**
 * Phase 68-04: Hybrid Python 3.11+ / Isolated .venv Provisioner
 * Detects existing packaged or dev Python 3.11+, or provisions an isolated
 * .venv under userData on first launch when only system Python is present.
 */

'use strict';

const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

function getIsolatedVenvPython(userDataDir) {
  const venvDir = path.join(userDataDir, 'phenom-venv');
  return process.platform === 'win32'
    ? path.join(venvDir, 'Scripts', 'python.exe')
    : path.join(venvDir, 'bin', 'python');
}

function ensureHybridPythonVenv(pythonTarget, userDataDir, requirementsPath = null) {
  if (!pythonTarget || !pythonTarget.cmd) {
    return { ok: false, reason: 'python_3_11_missing', pythonCmd: null };
  }
  if (pythonTarget.source === 'packaged_runtime' || pythonTarget.source === 'dev_venv') {
    return { ok: true, reason: pythonTarget.source, pythonCmd: pythonTarget.cmd };
  }

  const venvDir = path.join(userDataDir, 'phenom-venv');
  const venvPython = getIsolatedVenvPython(userDataDir);
  if (fs.existsSync(venvPython)) {
    return { ok: true, reason: 'existing_user_venv', pythonCmd: venvPython };
  }

  const createRes = spawnSync(
    pythonTarget.cmd,
    [...(pythonTarget.execArgs || []), '-m', 'venv', venvDir],
    { encoding: 'utf8', timeout: 60000 }
  );
  if (createRes.status !== 0 || !fs.existsSync(venvPython)) {
    return {
      ok: false,
      reason: 'venv_create_failed',
      pythonCmd: pythonTarget.cmd,
      error: (createRes.stderr || '').slice(0, 300),
    };
  }

  if (requirementsPath && fs.existsSync(requirementsPath)) {
    spawnSync(
      venvPython,
      ['-m', 'pip', 'install', '--no-cache-dir', '-r', requirementsPath],
      { encoding: 'utf8', timeout: 300000 }
    );
  }
  return { ok: true, reason: 'provisioned_user_venv', pythonCmd: venvPython };
}

module.exports = { getIsolatedVenvPython, ensureHybridPythonVenv };
