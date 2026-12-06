import React from 'react';
import styles from './NeonRevealButton.module.css';

export interface NeonRevealButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Ported from uiverse-io/galaxy (Buttons / vinodjangid07, MIT License).
 */
export const NeonRevealButton: React.FC<NeonRevealButtonProps> = ({
  icon,
  children,
  className,
  type = 'button',
  ...rest
}) => {
  return (
    <button
      type={type}
      className={className ? `${styles.btn} ${className}` : styles.btn}
      {...rest}
    >
      {icon && <span className={styles.icon}>{icon}</span>}
      <span className={styles.text}>{children}</span>
      <span className={styles.effect} aria-hidden="true" />
    </button>
  );
};
