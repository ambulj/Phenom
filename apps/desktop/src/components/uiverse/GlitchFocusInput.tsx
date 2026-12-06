import React from 'react';
import styles from './GlitchFocusInput.module.css';

export interface GlitchFocusInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
}

/**
 * Ported from uiverse-io/galaxy (Inputs / 0xnihilism, MIT License).
 */
export const GlitchFocusInput: React.FC<GlitchFocusInputProps> = ({ label, ...rest }) => {
  return (
    <div className={styles.container}>
      {label && <label className={styles.label}>{label}</label>}
      <input className={styles.input} {...rest} />
    </div>
  );
};
