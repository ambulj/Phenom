import React, { useEffect, useState } from 'react';
import styles from './HudGridBackground.module.css';
import { useAnimationLevel } from '../../hooks/useAnimationLevel';

export interface HudGridBackgroundProps {
  children?: React.ReactNode;
  className?: string;
}

/**
 * Ported from uiverse-io/galaxy (Patterns / adamgiebl, MIT License)
 * with subtle ±4px cursor-reactive parallax depth (gated by AnimationLevel).
 */
export const HudGridBackground: React.FC<HudGridBackgroundProps> = ({
  children,
  className,
}) => {
  const { animationLevel } = useAnimationLevel();
  const [offset, setOffset] = useState<{ x: number; y: number }>({ x: 0, y: 0 });

  useEffect(() => {
    if (animationLevel === 'off' || animationLevel === 'low') {
      setOffset({ x: 0, y: 0 });
      return;
    }
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches;
    if (reduced) return;

    const onPointerMove = (e: PointerEvent) => {
      const nx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * -8;
      const ny = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * -8;
      setOffset({ x: Math.max(-4, Math.min(4, nx)), y: Math.max(-4, Math.min(4, ny)) });
    };
    window.addEventListener('pointermove', onPointerMove, { passive: true });
    return () => window.removeEventListener('pointermove', onPointerMove);
  }, [animationLevel]);

  return (
    <div
      className={className ? `${styles.grid} ${className}` : styles.grid}
      style={{
        position: 'relative',
        backgroundPosition: `${offset.x}px ${offset.y}px`,
        transition: 'background-position 160ms ease-out',
      }}
    >
      {animationLevel !== 'off' && animationLevel !== 'low' && (
        <div className="phenom-grid-pulse" aria-hidden="true" />
      )}
      {children}
    </div>
  );
};
