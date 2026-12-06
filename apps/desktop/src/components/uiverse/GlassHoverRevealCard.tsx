import React from 'react';
import styles from './GlassHoverRevealCard.module.css';

export interface GlassHoverRevealCardProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

/**
 * Ported from uiverse-io/galaxy (Cards / Uncannypotato69, MIT License),
 * converted from Tailwind arbitrary utilities to plain CSS Module + Phenom tokens.
 */
export const GlassHoverRevealCard: React.FC<GlassHoverRevealCardProps> = ({
  title,
  description,
  actionLabel = 'Learn more',
  onAction,
}) => {
  return (
    <div className={styles.card}>
      <div className={styles.trigger}>
        <svg
          className={styles.icon}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="10" />
          <line x1="12" y1="16" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12.01" y2="8" />
        </svg>
        <div className={styles.content}>
          <h4 className={styles.heading}>{title}</h4>
          <p className={styles.body}>{description}</p>
          {onAction && (
            <button type="button" className={styles.action} onClick={onAction}>
              {actionLabel}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
