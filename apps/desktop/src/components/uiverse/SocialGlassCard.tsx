import React from 'react';
import styles from './SocialGlassCard.module.css';

export interface SocialGlassCardProps {
  title: string;
  children?: React.ReactNode;
}

/**
 * Ported from uiverse-io/galaxy (Cards / 0senno, MIT License).
 */
export const SocialGlassCard: React.FC<SocialGlassCardProps> = ({ title, children }) => {
  return (
    <div className={styles.card}>
      <h4 className={styles.heading}>{title}</h4>
      <div className={styles.actions}>{children}</div>
    </div>
  );
};
