import React from 'react';
import styles from './OrbitingBallLoader.module.css';

export interface OrbitingBallLoaderProps {
  label?: string;
}

const BALL_INDEXES = [1, 2, 3, 4, 5, 6, 7, 8];

/**
 * Ported from uiverse-io/galaxy (Loaders / escannord, MIT License).
 */
export const OrbitingBallLoader: React.FC<OrbitingBallLoaderProps> = ({
  label = 'Background task running',
}) => {
  return (
    <div className={styles.loader} role="status" aria-label={label}>
      {BALL_INDEXES.map((n) => (
        <span
          key={n}
          className={styles.ball}
          style={{ '--delay': n } as React.CSSProperties}
        />
      ))}
    </div>
  );
};
