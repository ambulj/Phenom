import React from 'react';
import styles from './DataStreamLoader.module.css';

export interface DataStreamLoaderProps {
  label?: string;
}

/**
 * Ported from uiverse-io/galaxy (Loaders / Shoh2008, MIT License).
 */
export const DataStreamLoader: React.FC<DataStreamLoaderProps> = ({
  label = 'Processing data stream',
}) => {
  return <div className={styles.loader} role="status" aria-label={label} />;
};
