import React, { useEffect, useState } from 'react';
import {
  CheckmarkCircleRegular,
  DismissCircleRegular,
  InfoRegular,
  WarningRegular,
  DismissRegular
} from '@fluentui/react-icons';

export type ToastType = 'success' | 'error' | 'warning' | 'info';

export interface ToastMessage {
  id: string;
  type: ToastType;
  title: string;
  message?: string;
  durationMs?: number;
}

interface ToastNotificationHUDProps {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}

export const ToastNotificationHUD: React.FC<ToastNotificationHUDProps> = ({
  toasts,
  onDismiss
}) => {
  if (toasts.length === 0) return null;

  return (
    <div
      style={{
        position: 'fixed',
        bottom: 24,
        right: 24,
        zIndex: 9999,
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        maxWidth: 380,
        width: 'calc(100vw - 48px)',
        pointerEvents: 'none'
      }}
      role="region"
      aria-label="System Notifications"
    >
      {toasts.map((toast) => (
        <ToastItem key={toast.id} toast={toast} onDismiss={onDismiss} />
      ))}
    </div>
  );
};

const ToastItem: React.FC<{ toast: ToastMessage; onDismiss: (id: string) => void }> = ({
  toast,
  onDismiss
}) => {
  const [isClosing, setIsClosing] = useState(false);

  useEffect(() => {
    const duration = toast.durationMs || (toast.type === 'error' ? 6000 : 4000);
    const timer = setTimeout(() => {
      setIsClosing(true);
      setTimeout(() => onDismiss(toast.id), 250);
    }, duration);
    return () => clearTimeout(timer);
  }, [toast, onDismiss]);

  const handleManualDismiss = () => {
    setIsClosing(true);
    setTimeout(() => onDismiss(toast.id), 250);
  };

  const getTheme = () => {
    switch (toast.type) {
      case 'success':
        return {
          border: '1px solid rgba(204, 255, 0, 0.5)',
          glow: '0 0 16px rgba(204, 255, 0, 0.25)',
          iconColor: '#ccff00',
          icon: <CheckmarkCircleRegular style={{ fontSize: 20 }} />,
          titleColor: '#f1f5f9'
        };
      case 'error':
        return {
          border: '1px solid rgba(239, 68, 68, 0.5)',
          glow: '0 0 16px rgba(239, 68, 68, 0.25)',
          iconColor: '#ef4444',
          icon: <DismissCircleRegular style={{ fontSize: 20 }} />,
          titleColor: '#fecaca'
        };
      case 'warning':
        return {
          border: '1px solid rgba(245, 158, 11, 0.5)',
          glow: '0 0 16px rgba(245, 158, 11, 0.25)',
          iconColor: '#f59e0b',
          icon: <WarningRegular style={{ fontSize: 20 }} />,
          titleColor: '#fef3c7'
        };
      default:
        return {
          border: '1px solid rgba(56, 189, 248, 0.5)',
          glow: '0 0 16px rgba(56, 189, 248, 0.25)',
          iconColor: '#38bdf8',
          icon: <InfoRegular style={{ fontSize: 20 }} />,
          titleColor: '#e0f2fe'
        };
    }
  };

  const theme = getTheme();

  return (
    <div
      role={toast.type === 'error' ? 'alert' : 'status'}
      aria-live={toast.type === 'error' ? 'assertive' : 'polite'}
      style={{
        pointerEvents: 'auto',
        background: 'rgba(8, 11, 16, 0.92)',
        backdropFilter: 'blur(16px)',
        borderRadius: 8,
        border: theme.border,
        boxShadow: `${theme.glow}, 0 8px 24px rgba(0, 0, 0, 0.6)`,
        padding: '12px 14px',
        display: 'flex',
        alignItems: 'flex-start',
        gap: 12,
        transform: isClosing ? 'translateX(100%)' : 'translateX(0)',
        opacity: isClosing ? 0 : 1,
        transition: 'transform 0.25s ease, opacity 0.25s ease'
      }}
    >
      <div style={{ color: theme.iconColor, flexShrink: 0, marginTop: 1 }}>
        {theme.icon}
      </div>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: 13, fontWeight: 700, color: theme.titleColor, letterSpacing: '0.3px' }}>
          {toast.title}
        </div>
        {toast.message && (
          <div style={{ fontSize: 12, color: '#94a3b8', marginTop: 3, wordBreak: 'break-word', lineHeight: 1.4 }}>
            {toast.message}
          </div>
        )}
      </div>
      <button
        onClick={handleManualDismiss}
        aria-label="Dismiss notification"
        style={{
          background: 'transparent',
          border: 'none',
          color: '#64748b',
          cursor: 'pointer',
          padding: 2,
          display: 'flex',
          alignItems: 'center',
          borderRadius: 4,
          transition: 'color 0.15s ease'
        }}
        onMouseEnter={(e) => (e.currentTarget.style.color = '#f8fafc')}
        onMouseLeave={(e) => (e.currentTarget.style.color = '#64748b')}
      >
        <DismissRegular style={{ fontSize: 14 }} />
      </button>
    </div>
  );
};
