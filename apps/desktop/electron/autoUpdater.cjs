/**
 * Phenom Auto-Updater (Phase 7-04)
 * Uses electron-updater to check GitHub Releases for updates.
 *
 * Rules:
 *  - Never applies an update without user confirmation (dialog).
 *  - On update failure at startup, rolls back by keeping the existing install.
 *  - GH_TOKEN must come from Windows Credential Manager / env at release-build time only.
 *  - No update metadata or logs contain private file contents or API keys (Rule 11).
 */

'use strict';

const { autoUpdater } = require('electron-updater');
const { dialog, BrowserWindow } = require('electron');

let _mainWindow = null;
let _updateAvailable = false;

/**
 * Initialise the updater. Call once after app is ready and mainWindow is created.
 * @param {BrowserWindow} mainWindow
 */
function initAutoUpdater(mainWindow) {
  _mainWindow = mainWindow;

  // Silent logging — no file contents, no keys (Rule 11)
  autoUpdater.logger = {
    info:  (msg) => console.log('[AutoUpdater]', typeof msg === 'string' ? msg.substring(0, 200) : '(object)'),
    warn:  (msg) => console.warn('[AutoUpdater]', typeof msg === 'string' ? msg.substring(0, 200) : '(object)'),
    error: (msg) => console.error('[AutoUpdater]', typeof msg === 'string' ? msg.substring(0, 200) : '(object)'),
    debug: () => {},
    transports: { file: { level: false } }
  };

  // Do not auto-install on quit — always prompt user first
  autoUpdater.autoInstallOnAppQuit = false;
  autoUpdater.autoDownload = false;

  // ── Event handlers ─────────────────────────────────────────────────────────

  autoUpdater.on('checking-for-update', () => {
    _sendToRenderer('updater:checking');
  });

  autoUpdater.on('update-available', (info) => {
    _updateAvailable = true;
    _sendToRenderer('updater:available', { version: info.version, releaseNotes: null });

    // Show non-blocking confirmation dialog
    dialog.showMessageBox(_mainWindow, {
      type: 'info',
      title: 'Phenom Update Available',
      message: `Version ${info.version} is available.`,
      detail: 'Download and install in the background?\n\nPhenom will restart after the update is applied.',
      buttons: ['Download & Install', 'Later'],
      defaultId: 0,
      cancelId: 1
    }).then(({ response }) => {
      if (response === 0) {
        autoUpdater.downloadUpdate();
        _sendToRenderer('updater:downloading');
      }
    }).catch(() => {});
  });

  autoUpdater.on('update-not-available', () => {
    _updateAvailable = false;
    _sendToRenderer('updater:up-to-date');
  });

  autoUpdater.on('download-progress', (progress) => {
    _sendToRenderer('updater:progress', {
      percent: Math.round(progress.percent),
      transferred: progress.transferred,
      total: progress.total
    });
  });

  autoUpdater.on('update-downloaded', (info) => {
    _sendToRenderer('updater:downloaded', { version: info.version });

    dialog.showMessageBox(_mainWindow, {
      type: 'info',
      title: 'Update Ready',
      message: `Phenom ${info.version} is ready to install.`,
      detail: 'Restart now to apply the update, or continue working and restart later.',
      buttons: ['Restart Now', 'Later'],
      defaultId: 0,
      cancelId: 1
    }).then(({ response }) => {
      if (response === 0) {
        autoUpdater.quitAndInstall(false, true); // silent=false, forceRunAfter=true
      }
    }).catch(() => {});
  });

  autoUpdater.on('error', (err) => {
    // Sanitise error — do not log paths that may contain sensitive directory names
    const safeMsg = String(err && err.message ? err.message : err).substring(0, 300);
    console.error('[AutoUpdater] Error:', safeMsg);
    _sendToRenderer('updater:error', { message: safeMsg });
    // Rollback: existing install is untouched — electron-updater only replaces on
    // quitAndInstall(), which requires explicit user confirmation above.
  });

  // ── Initial check (delayed 10s to let backend start first) ─────────────────
  setTimeout(() => {
    try {
      autoUpdater.checkForUpdates().catch((err) => {
        const safeMsg = String(err && err.message ? err.message : err).substring(0, 200);
        console.warn('[AutoUpdater] Background check failed (network unavailable?):', safeMsg);
      });
    } catch (err) {
      // Silently absorb if GH_TOKEN is not configured — dev builds have no publish config
    }
  }, 10_000);
}

/**
 * Trigger a manual update check (called from IPC).
 */
function checkForUpdatesManual() {
  return autoUpdater.checkForUpdates();
}

/**
 * Send a typed event to the renderer (non-blocking).
 */
function _sendToRenderer(channel, payload = {}) {
  try {
    if (_mainWindow && !_mainWindow.isDestroyed()) {
      _mainWindow.webContents.send(channel, payload);
    }
  } catch (_) {}
}

module.exports = { initAutoUpdater, checkForUpdatesManual };
