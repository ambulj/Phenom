import React from 'react';
import styles from './GradientFlashButton.module.css';

export interface GradientFlashButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  icon?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Ported from uiverse-io/galaxy (Buttons / McHaXYT, MIT License).
 */
export const GradientFlashButton: React.FC<GradientFlashButtonProps> = ({
  icon,
  children,
  className,
  type = 'button',
  ...rest
}) => {
  return (
    <button
      type={type}
      className={className ? `${styles.button} ${className}` : styles.button}
      {...rest}
    >
      {icon}
      <span>{children}</span>
    </button>
  );
};
