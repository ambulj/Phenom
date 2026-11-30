/**
 * Phenom Prerequisite Checker (Phase 7-01)
 *
 * On first launch, verifies that the host environment meets Phenom's minimum
 * requirements and shows a blocking dialog for any hard failures.
 *
 * Hard requirements (block startup):
 *   - Python 3.11+ (or bundled runtime must exist)
 *   - At least 2 GB free disk space in APPDATA
 *
 * Soft requirements (warn only):
 *   - NVIDIA GPU driver detected (CUDA preferred for Whisper / Ollama)
 *   - At least 8 GB system RAM
 *
 * Rule 11: No paths containing private data are logged.
 * Rule 4:  No data transmitted externally during checks.
 */

'use strict';

const { spawnSync } = require('child_process');
const { dialog, app } = require('electron');
const fs = require('fs');
const path = require('path');
const os = require('os');

const MIN_FREE_BYTES = 2 * 1024 * 1024 * 1024; // 2 GB
const MIN_RAM_BYTES  = 8 * 1024 * 1024 * 1024; // 8 GB (soft)

/**
 * Run all prerequisite checks.
 * Returns { passed: bool, warnings: string[], errors: string[] }
 */
function runPrerequisiteChecks(resourcesPath = '') {
  const warnings = [];
  const errors   = [];

  // ── 1. Python 3.11+ ────────────────────────────────────────────────────────
  const pythonOk = _checkPython(resourcesPath);
  if (!pythonOk) {
    errors.push(
      'Python 3.11 or later is required.\n' +
      'No bundled runtime was found and no compatible Python was detected on PATH.\n' +
      'Install Python 3.11+ from https://python.org (check "Add to PATH").'
    );
  }

  // ── 2. Disk space (APPDATA) ─────────────────────────────────────────────────
  try {
    const userDataPath = app.getPath('userData');
    const diskFree = _getFreeDiskBytes(path.parse(userDataPath).root);
    if (diskFree !== null && diskFree < MIN_FREE_BYTES) {
      errors.push(
        `Low disk space: only ${_formatBytes(diskFree)} free on the system drive.\n` +
        'Phenom needs at least 2 GB free to operate correctly.'
      );
    }
  } catch (_) {}

  // ── 3. System RAM (soft) ────────────────────────────────────────────────────
  try {
    const totalRam = os.totalmem();
    if (totalRam < MIN_RAM_BYTES) {
      warnings.push(
        `System RAM: ${_formatBytes(totalRam)} detected. Phenom recommends 8 GB or more for smooth local AI inference.`
      );
    }
  } catch (_) {}

  // ── 4. NVIDIA GPU (soft) ────────────────────────────────────────────────────
  const gpuInfo = _detectNvidiaGpu();
  if (!gpuInfo) {
    warnings.push(
      'No NVIDIA GPU detected via nvidia-smi. Local AI features (Whisper STT, Ollama) will run on CPU — expect slower responses.'
    );
  } else {
    console.log('[Prereq] GPU detected:', gpuInfo.substring(0, 120));
  }

  return { passed: errors.length === 0, warnings, errors };
}

/**
 * Show blocking dialogs for any errors/warnings, then return whether to continue.
 * Returns false only if the user explicitly quits on a hard error.
 */
async function showPrerequisiteDialogs(mainWindow, checks) {
  if (checks.errors.length > 0) {
    const errorText = checks.errors.join('\n\n');
    const { response } = await dialog.showMessageBox(mainWindow, {
      type: 'error',
      title: 'Phenom — Missing Requirements',
      message: 'Some requirements are not met. Phenom may not work correctly.',
      detail: errorText,
      buttons: ['Continue Anyway', 'Quit'],
      defaultId: 1,
      cancelId: 0
    });
    if (response === 1) {
      app.quit();
      return false;
    }
  }

  if (checks.warnings.length > 0) {
    const warnText = checks.warnings.join('\n\n');
    await dialog.showMessageBox(mainWindow, {
      type: 'warning',
      title: 'Phenom — Performance Advisory',
      message: 'Your system may not meet all recommended specs.',
      detail: warnText,
      buttons: ['OK'],
      defaultId: 0
    });
  }

  return true;
}

// ── Helpers ──────────────────────────────────────────────────────────────────

function _checkPython(resourcesPath) {
  // First: check for bundled runtime
  const bundledCandidates = [
    path.join(resourcesPath, 'runtime', 'Scripts', 'python.exe'),
    path.join(resourcesPath, 'runtime', 'python.exe'),
    path.join(resourcesPath, 'python', 'python.exe'),
    path.join(resourcesPath, '.venv-clean', 'Scripts', 'python.exe'),
    path.join(resourcesPath, '.venv', 'Scripts', 'python.exe')
  ];
  for (const p of bundledCandidates) {
    if (p && fs.existsSync(p)) return true;
  }

  // Fall back: check system PATH
  const sysCandidates = ['python', 'python3', 'py'];
  for (const cmd of sysCandidates) {
    try {
      const res = spawnSync(cmd, ['--version'], { encoding: 'utf-8', windowsHide: true, timeout: 3000 });
      const out = ((res.stdout || '') + (res.stderr || '')).trim();
      const m = out.match(/Python\s+([0-9]+)\.([0-9]+)/i);
      if (m) {
        const major = parseInt(m[1], 10);
        const minor = parseInt(m[2], 10);
        if (major > 3 || (major === 3 && minor >= 11)) return true;
      }
    } catch (_) {}
  }
  return false;
}

function _detectNvidiaGpu() {
  try {
    const res = spawnSync('nvidia-smi', ['--query-gpu=name', '--format=csv,noheader'], {
      encoding: 'utf-8', windowsHide: true, timeout: 4000
    });
    const out = ((res.stdout || '') + (res.stderr || '')).trim();
    if (out && !out.toLowerCase().includes('error') && !out.toLowerCase().includes('not found')) {
      return out;
    }
  } catch (_) {}
  return null;
}

function _getFreeDiskBytes(root) {
  try {
    // Use wmic on Windows for free disk space
    const res = spawnSync('wmic', ['logicaldisk', 'where', `DeviceID='${root.replace('\\', '')}'`, 'get', 'FreeSpace'], {
      encoding: 'utf-8', windowsHide: true, timeout: 3000
    });
    const out = ((res.stdout || '') + (res.stderr || '')).trim();
    const lines = out.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
    // lines[0] = "FreeSpace", lines[1] = number
    if (lines.length >= 2) {
      const bytes = parseInt(lines[1], 10);
      if (!isNaN(bytes)) return bytes;
    }
  } catch (_) {}
  return null;
}

function _formatBytes(bytes) {
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(0)} MB`;
  return `${bytes} bytes`;
}

module.exports = { runPrerequisiteChecks, showPrerequisiteDialogs };
