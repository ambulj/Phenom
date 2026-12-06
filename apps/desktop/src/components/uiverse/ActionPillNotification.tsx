import React from 'react';
import styles from './ActionPillNotification.module.css';

export interface ActionPillNotificationProps {
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}

/**
 * Ported from uiverse-io/galaxy (Notifications / Fujitawa, MIT License).
 */
export const ActionPillNotification: React.FC<ActionPillNotificationProps> = ({
  message,
  actionLabel = 'Next',
  onAction,
}) => {
  return (
    <div className={styles.notification} role="status">
      <span className={styles.text}>{message}</span>
      {onAction && (
        <button type="button" className={styles.action} onClick={onAction}>
          {actionLabel}
        </button>
      )}
    </div>
  );
};
