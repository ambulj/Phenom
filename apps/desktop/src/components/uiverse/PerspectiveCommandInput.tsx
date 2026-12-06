import React from 'react';
import styles from './PerspectiveCommandInput.module.css';

export interface PerspectiveCommandInputProps {
  value: string;
  onChange: (val: string) => void;
  onSubmit?: () => void;
  placeholder?: string;
  buttonLabel?: string;
}

/**
 * Ported from uiverse-io/galaxy (Inputs / 0xnihilism, MIT License).
 */
export const PerspectiveCommandInput: React.FC<PerspectiveCommandInputProps> = ({
  value,
  onChange,
  onSubmit,
  placeholder = 'Enter command...',
  buttonLabel = 'Go',
}) => {
  return (
    <div className={styles.container}>
      <button type="button" className={styles.actionBtn} onClick={onSubmit}>
        {buttonLabel}
      </button>
      <input
        type="text"
        className={styles.input}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
      />
    </div>
  );
};
