import React, { useId } from 'react';
import styles from './GlowCheckbox.module.css';

export interface GlowCheckboxProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
}

/**
 * Ported from uiverse-io/galaxy (Checkboxes / LeonKohli, MIT License).
 */
export const GlowCheckbox: React.FC<GlowCheckboxProps> = ({ checked, onChange, label }) => {
  const id = useId();
  return (
    <span className={styles.checkbox}>
      <input
        id={id}
        type="checkbox"
        className={styles.input}
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <label htmlFor={id} className={styles.label}>
        <svg className={styles.icon} viewBox="0 0 24 24" aria-hidden="true">
          <path
            className={styles.back}
            d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"
          />
          <path className={styles.check} d="M8 11l3 3 5-5" />
        </svg>
        {label && <span>{label}</span>}
      </label>
    </span>
  );
};
