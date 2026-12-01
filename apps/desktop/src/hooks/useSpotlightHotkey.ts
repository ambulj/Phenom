import { useEffect } from 'react';

/**
 * Phase 71-03: Extracted global Spotlight (`Alt+Space` / `Ctrl+Shift+F`) & Voice (`Ctrl+Space`) hotkey hook.
 */
export function useSpotlightHotkey(
  onToggleSpotlight: () => void,
  onTriggerVoice: () => void
): void {
  useEffect(() => {
    const handleGlobalKeyDown = (e: KeyboardEvent) => {
      if ((e.altKey && (e.code === 'Space' || e.key === ' ')) || (e.ctrlKey && e.shiftKey && e.key.toLowerCase() === 'f')) {
        e.preventDefault();
        onToggleSpotlight();
        return;
      }
      if (e.ctrlKey && (e.code === 'Space' || e.key === ' ')) {
        e.preventDefault();
        onTriggerVoice();
      }
    };

    window.addEventListener('keydown', handleGlobalKeyDown);
    (window as any).phenom?.onSpotlightToggle?.(() => {
      onToggleSpotlight();
    });

    return () => window.removeEventListener('keydown', handleGlobalKeyDown);
  }, [onToggleSpotlight, onTriggerVoice]);
}
