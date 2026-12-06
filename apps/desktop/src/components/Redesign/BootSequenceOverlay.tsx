import React, { useEffect, useState } from 'react';
import { useAnimationLevel } from '../../hooks/useAnimationLevel';

interface BootSequenceOverlayProps {
  onComplete?: () => void;
}

const BOOT_STEPS = [
  'Initializing Safety Engine & Guardian...',
  'Calibrating 3D Particle Orb Governor...',
  'Syncing Sovereign Neural Link...',
  'Holographic Command Deck Ready',
];

export const BootSequenceOverlay: React.FC<BootSequenceOverlayProps> = ({ onComplete }) => {
  const { animationLevel } = useAnimationLevel();
  const [visible, setVisible] = useState<boolean>(() => {
    try {
      if (typeof window !== 'undefined' && window.sessionStorage.getItem('phenom_boot_seen') === '1') {
        return false;
      }
    } catch {
      // Ignore storage access errors
    }
    return true;
  });
  const [stepIdx, setStepIdx] = useState(0);

  const BOOT_TITLE = 'PHENOM COMMAND DECK';
  const [titleChars, setTitleChars] = useState<number>(() => (animationLevel === 'off' ? BOOT_TITLE.length : 0));

  useEffect(() => {
    if (!visible || titleChars >= BOOT_TITLE.length) return;
    const t = window.setTimeout(() => setTitleChars((c) => c + 1), 32);
    return () => window.clearTimeout(t);
  }, [visible, titleChars]);

  const dismiss = () => {
    try {
      window.sessionStorage.setItem('phenom_boot_seen', '1');
    } catch {
      // Ignore storage errors
    }
    setVisible(false);
    onComplete?.();
  };

  useEffect(() => {
    if (!visible) return;
    if (animationLevel === 'off') {
      dismiss();
      return;
    }

    const stepTimer = window.setInterval(() => {
      setStepIdx((prev) => (prev < BOOT_STEPS.length - 1 ? prev + 1 : prev));
    }, 320);

    const doneTimer = window.setTimeout(() => {
      dismiss();
    }, 1450);

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        dismiss();
      }
    };
    window.addEventListener('keydown', onKeyDown);

    return () => {
      window.clearInterval(stepTimer);
      window.clearTimeout(doneTimer);
      window.removeEventListener('keydown', onKeyDown);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible, animationLevel]);

  if (!visible) return null;

  const progressPct = Math.round(((stepIdx + 1) / BOOT_STEPS.length) * 100);
  const isReady = stepIdx >= BOOT_STEPS.length - 1;

  return (
    <div
      role="status"
      aria-label="Phenom Command Deck Boot Sequence"
      onClick={dismiss}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 'var(--phenom-z-modal, 400)' as any,
        background: 'var(--phenom-surface-base, rgba(5, 7, 13, 0.94))',
        backdropFilter: 'blur(20px)',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 18,
        cursor: 'pointer',
      }}
    >
      <div
        style={{
          width: 72,
          height: 72,
          borderRadius: '50%',
          border: `2px solid ${isReady ? 'var(--phenom-accent-success, #CCFF00)' : 'var(--phenom-accent-primary, #0052FF)'}`,
          boxShadow: isReady
            ? '0 0 28px rgba(204, 255, 0, 0.35)'
            : '0 0 28px rgba(0, 82, 255, 0.4)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: 13,
          fontWeight: 700,
          letterSpacing: '0.18em',
          color: 'var(--phenom-text-primary, #F8FAFC)',
          transition: 'border-color 240ms ease, box-shadow 240ms ease',
        }}
      >
        PHN
      </div>

      <div style={{ textAlign: 'center', maxWidth: 340, width: '80%' }}>
        <div
          style={{
            fontSize: 14,
            fontWeight: 600,
            letterSpacing: '0.14em',
            color: 'var(--phenom-text-primary, #F8FAFC)',
            marginBottom: 8,
          }}
        >
          {BOOT_TITLE.slice(0, titleChars) || BOOT_TITLE}
        </div>

        <div
          style={{
            height: 4,
            width: '100%',
            borderRadius: 999,
            background: 'rgba(148, 163, 184, 0.18)',
            overflow: 'hidden',
            marginBottom: 10,
          }}
        >
          <div
            style={{
              height: '100%',
              width: `${progressPct}%`,
              background: isReady
                ? 'var(--phenom-accent-success, #CCFF00)'
                : 'var(--phenom-accent-primary, #0052FF)',
              transition: 'width 260ms ease, background-color 240ms ease',
            }}
          />
        </div>

        <div
          style={{
            fontSize: 12,
            color: 'var(--phenom-text-secondary, #94A3B8)',
            minHeight: 18,
          }}
        >
          {BOOT_STEPS[stepIdx]}
        </div>

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            dismiss();
          }}
          style={{
            marginTop: 14,
            background: 'transparent',
            border: '1px solid rgba(148, 163, 184, 0.25)',
            borderRadius: 999,
            padding: '4px 12px',
            fontSize: 11,
            color: 'var(--phenom-text-secondary, #94A3B8)',
            cursor: 'pointer',
          }}
        >
          Skip (Esc)
        </button>
      </div>
    </div>
  );
};
