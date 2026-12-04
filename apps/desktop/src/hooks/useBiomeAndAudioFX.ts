import { useCallback, useState } from 'react';
import { tacticalAudioFX } from '../utils/tacticalAudioFX';

/**
 * Phase 72-02: Extracted Tactical Audio FX & Biome mute state hook.
 */
export function useBiomeAndAudioFX() {
  const [audioFxMuted, setAudioFxMuted] = useState<boolean>(() => tacticalAudioFX.isMuted());

  const toggleAudioFx = useCallback(() => {
    setAudioFxMuted((prev) => {
      const next = !prev;
      tacticalAudioFX.setMuted(next);
      if (!next) tacticalAudioFX.playConfirmThud();
      return next;
    });
  }, []);

  return { audioFxMuted, toggleAudioFx };
}
