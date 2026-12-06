import React, { useId } from 'react';
import styles from './NeonSwitch.module.css';

export interface NeonSwitchProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
}

/**
 * Ported from uiverse-io/galaxy (Toggle-switches / vinodjangid07, MIT License).
 */
export const NeonSwitch: React.FC<NeonSwitchProps> = ({ checked, onChange, label }) => {
  const id = useId();
  return (
    <span className={styles.wrapper}>
      <input
        id={id}
        type="checkbox"
        className={styles.input}
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        aria-label={label || 'Toggle switch'}
      />
      <label className={styles.toggleSwitch} htmlFor={id} />
      {label && (
        <label className={styles.labelText} htmlFor={id}>
          {label}
        </label>
      )}
    </span>
  );
};
