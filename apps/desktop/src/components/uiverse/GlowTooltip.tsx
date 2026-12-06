import React from 'react';
import styles from './GlowTooltip.module.css';

export interface GlowTooltipProps {
  text: string;
  children: React.ReactNode;
}

/**
 * Ported from uiverse-io/galaxy (Tooltips / johnliter, MIT License).
 * Uses 400ms hover delay and 120ms fade-in per spec Section 25.
 */
export const GlowTooltip: React.FC<GlowTooltipProps> = ({ text, children }) => {
  return (
    <span className={styles.container}>
      <span className={styles.tooltip} role="tooltip">
        {text}
      </span>
      {children}
    </span>
  );
};
