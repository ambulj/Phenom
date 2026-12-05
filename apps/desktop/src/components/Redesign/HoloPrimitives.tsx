import React, { useState } from 'react';

export interface HoloTooltipProps {
  label: string;
  children: React.ReactNode;
}

/**
 * Uiverse-inspired holographic tooltip re-skinned to Phenom design tokens.
 * Supports hover and keyboard focus-within without blocking pointer events.
 */
export const HoloTooltip: React.FC<HoloTooltipProps> = ({ label, children }) => {
  const [open, setOpen] = useState(false);

  return (
    <span
      style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      {open && (
        <span
          role="tooltip"
          style={{
            position: 'absolute',
            bottom: 'calc(100% + 8px)',
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 550,
            whiteSpace: 'nowrap',
            pointerEvents: 'none',
            padding: '4px 10px',
            borderRadius: 'var(--phenom-radius-control, 8px)',
            background: 'var(--phenom-surface-elevated, rgba(20, 27, 42, 0.94))',
            border: '1px solid rgba(0, 82, 255, 0.45)',
            boxShadow: '0 4px 14px rgba(0, 0, 0, 0.45), 0 0 10px rgba(0, 82, 255, 0.22)',
            color: 'var(--phenom-text-primary, #F8FAFC)',
            fontSize: 11,
            fontWeight: 500,
            letterSpacing: '0.02em',
          }}
        >
          {label}
        </span>
      )}
    </span>
  );
};

/**
 * Uiverse-inspired dual-ring orbital pulse loader for lazy Suspense boundaries.
 */
export const HoloLoader: React.FC<{ label?: string }> = ({ label = 'Loading module...' }) => {
  return (
    <div
      role="status"
      aria-label={label}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 10,
        padding: '8px 14px',
        borderRadius: 'var(--phenom-radius-pill, 999px)',
        background: 'var(--phenom-surface-elevated, rgba(20, 27, 42, 0.90))',
        border: '1px solid rgba(0, 82, 255, 0.35)',
        color: 'var(--phenom-text-secondary, #94A3B8)',
        fontSize: 12,
      }}
    >
      <span
        style={{
          width: 12,
          height: 12,
          borderRadius: '50%',
          border: '2px solid var(--phenom-accent-primary, #0052FF)',
          borderTopColor: 'transparent',
          display: 'inline-block',
          animation: 'spin 0.8s linear infinite',
        }}
      />
      <span>{label}</span>
    </div>
  );
};
