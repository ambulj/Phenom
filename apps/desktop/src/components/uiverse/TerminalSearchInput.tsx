import React from 'react';
import styles from './TerminalSearchInput.module.css';

export type TerminalSearchInputProps = React.InputHTMLAttributes<HTMLInputElement>;

/**
 * Ported from uiverse-io/galaxy (Inputs / 0xnihilism, MIT License).
 */
export const TerminalSearchInput: React.FC<TerminalSearchInputProps> = (props) => {
  return (
    <div className={styles.container}>
      <input className={styles.input} type="text" {...props} />
    </div>
  );
};
