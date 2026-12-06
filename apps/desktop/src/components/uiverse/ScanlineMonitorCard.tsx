import React from 'react';
import styles from './ScanlineMonitorCard.module.css';

export interface ScanlineMonitorCardProps {
  title: string;
  children: React.ReactNode;
}

/**
 * Ported from uiverse-io/galaxy (Cards / 0xnihilism, MIT License).
 */
export const ScanlineMonitorCard: React.FC<ScanlineMonitorCardProps> = ({ title, children }) => {
  return (
    <div className={styles.card}>
      <div className={styles.title}>{title}</div>
      <div className={styles.body}>{children}</div>
    </div>
  );
};
