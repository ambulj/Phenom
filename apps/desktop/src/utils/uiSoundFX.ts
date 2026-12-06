/**
 * Subtle, opt-in UI sound design (OFF by default per UI/UX Ascension Section 4.7).
 * Uses Web Audio API locally with zero external audio assets.
 */

const STORAGE_KEY = 'phenom_ui_sounds';

export function isUiSoundEnabled(): boolean {
  try {
    return typeof window !== 'undefined' && window.localStorage.getItem(STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}

export function setUiSoundEnabled(enabled: boolean): void {
  try {
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(STORAGE_KEY, enabled ? 'true' : 'false');
    }
  } catch {
    // ignore storage failures
  }
}

function playTone(freq: number, durationMs: number, gainPeak: number, delaySec = 0): void {
  if (!isUiSoundEnabled() || typeof window === 'undefined') return;
  const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtx) return;
  try {
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    const start = ctx.currentTime + delaySec;
    osc.type = 'sine';
    osc.frequency.setValueAtTime(freq, start);
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(gainPeak, start + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + durationMs / 1000);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(start);
    osc.stop(start + durationMs / 1000 + 0.02);
    window.setTimeout(() => void ctx.close().catch(() => {}), durationMs + 150);
  } catch {
    // ignore audio context restrictions
  }
}

export const uiSoundFX = {
  playPanelOpen: () => playTone(180, 140, 0.03),
  playTier2Approval: () => {
    playTone(440, 120, 0.035, 0);
    playTone(587, 160, 0.035, 0.09);
  },
};
