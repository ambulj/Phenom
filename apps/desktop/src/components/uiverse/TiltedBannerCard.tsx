import React from 'react';
import styles from './TiltedBannerCard.module.css';

export interface TiltedBannerCardProps {
  title: string;
  subtitle: string;
  badgeText?: string;
}

/**
 * Ported from uiverse-io/galaxy (Cards / 0xnihilism, MIT License).
 */
export const TiltedBannerCard: React.FC<TiltedBannerCardProps> = ({
  title,
  subtitle,
  badgeText = 'LIVE',
}) => {
  return (
    <div className={styles.card}>
      <div className={styles.banner}>{badgeText}</div>
      <h4 className={styles.title}>{title}</h4>
      <p className={styles.subtitle}>{subtitle}</p>
    </div>
  );
};
