import React, { useId } from 'react';
import styles from './GlitchRadioGroup.module.css';

export interface GlitchRadioOption {
  value: string;
  label: string;
}

export interface GlitchRadioGroupProps {
  options: GlitchRadioOption[];
  value: string;
  onChange: (value: string) => void;
  ariaLabel?: string;
}

/**
 * Ported from uiverse-io/galaxy (Radio-buttons / andrew-demchenk0, MIT License).
 * Reserved for special/Easter-egg contexts (e.g. Full HUD Mode); glitch keyframe
 * is disabled when Animation Level is Off or Low.
 */
export const GlitchRadioGroup: React.FC<GlitchRadioGroupProps> = ({
  options,
  value,
  onChange,
  ariaLabel = 'Special mode selector',
}) => {
  const name = useId();
  return (
    <div className={styles.container} role="radiogroup" aria-label={ariaLabel}>
      {options.map((opt) => (
        <div key={opt.value} className={styles.radioWrapper}>
          <input
            className={styles.input}
            type="radio"
            name={name}
            value={opt.value}
            checked={value === opt.value}
            onChange={() => onChange(opt.value)}
            aria-label={opt.label}
          />
          <div className={styles.btn}>
            {opt.label}
            <span className={styles.glitch} aria-hidden="true">
              {opt.label}
            </span>
          </div>
        </div>
      ))}
    </div>
  );
};
