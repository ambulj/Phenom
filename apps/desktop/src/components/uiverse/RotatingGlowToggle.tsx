import React from 'react';
import styles from './RotatingGlowToggle.module.css';

export interface RotatingGlowToggleProps {
  pressed: boolean;
  onToggle: () => void;
  ariaLabel: string;
}

/**
 * Ported from uiverse-io/galaxy (Toggle-switches / elijahgummer, MIT License).
 */
export const RotatingGlowToggle: React.FC<RotatingGlowToggleProps> = ({
  pressed,
  onToggle,
  ariaLabel,
}) => {
  return (
    <button
      type="button"
      className={styles.square}
      aria-pressed={pressed}
      aria-label={ariaLabel}
      onClick={onToggle}
    >
      <span className={styles.burgerwrap} aria-hidden="true">
        <span className={styles.bar} />
        <span className={styles.bar} />
        <span className={styles.bar} />
      </span>
    </button>
  );
};
