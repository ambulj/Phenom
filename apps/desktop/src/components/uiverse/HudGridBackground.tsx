import React from 'react';
import styles from './HudGridBackground.module.css';

export interface HudGridBackgroundProps {
  children?: React.ReactNode;
  className?: string;
}

/**
 * Ported from uiverse-io/galaxy (Patterns / adamgiebl, MIT License).
 */
export const HudGridBackground: React.FC<HudGridBackgroundProps> = ({
  children,
  className,
}) => {
  return (
    <div className={className ? `${styles.grid} ${className}` : styles.grid}>
      {children}
    </div>
  );
};
