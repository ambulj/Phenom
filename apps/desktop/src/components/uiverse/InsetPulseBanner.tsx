import React from 'react';
import styles from './InsetPulseBanner.module.css';

export interface InsetPulseBannerProps {
  eyebrow: string;
  headline: string;
}

/**
 * Ported from uiverse-io/galaxy (Notifications / ActiveIceDigital, MIT License).
 */
export const InsetPulseBanner: React.FC<InsetPulseBannerProps> = ({ eyebrow, headline }) => {
  return (
    <div className={styles.banner} role="status">
      <div className={styles.eyebrow}>{eyebrow}</div>
      <div className={styles.headline}>{headline}</div>
    </div>
  );
};
