import React from 'react';
import styles from './GradientBorderToast.module.css';

export interface GradientBorderToastProps {
  title: string;
  message: string;
}

/**
 * Ported from uiverse-io/galaxy (Notifications / Gianluks90, MIT License).
 */
export const GradientBorderToast: React.FC<GradientBorderToastProps> = ({ title, message }) => {
  return (
    <div className={styles.notification} role="status">
      <div>
        <div className={styles.title}>{title}</div>
        <div className={styles.message}>{message}</div>
      </div>
    </div>
  );
};
