import React from 'react';
import styles from './BlurGlowCard.module.css';

export interface BlurGlowCardProps {
  children: React.ReactNode;
}

/**
 * Ported from uiverse-io/galaxy (Cards / 05akalan57, MIT License).
 */
export const BlurGlowCard: React.FC<BlurGlowCardProps> = ({ children }) => {
  return (
    <div className={styles.card}>
      <div className={styles.glow} aria-hidden="true" />
      <div className={styles.inner}>{children}</div>
    </div>
  );
};
