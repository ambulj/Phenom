import React, { useState, useEffect } from 'react';
import {
  Card,
  Button,
  Badge,
  makeStyles,
  shorthands,
} from '@fluentui/react-components';
import {
  DismissRegular,
  ShieldRegular,
  OpenRegular,
  DocumentRegular,
  ArrowResetRegular,
} from '@fluentui/react-icons';

export interface BrowserSessionTelemetry {
  sessionId: string;
  mode: 'HEADLESS' | 'HEADFUL';
  status: 'INITIALIZING' | 'ACTIVE' | 'IDLE' | 'TERMINATED' | 'CRASHED';
  activeUrl?: string | null;
  pageTitle?: string | null;
  startedAt: string;
  blockedRequestCount: number;
  totalInteractiveElements?: number;
  hasPasswordFields?: boolean;
  hasPaymentFields?: boolean;
  isCartDetected?: boolean;
}

export interface BrowserRadarTelemetryPayload {
  activeSessions: BrowserSessionTelemetry[];
  totalBlockedAds: number;
  antiCheckoutStatus: 'SECURE_ACTIVE' | 'CART_DETECTED' | 'CHECKOUT_BLOCKED';
  isGuardianHalted: boolean;
  recentResearchNote?: {
    title: string;
    filePath: string;
    researchedAt: string;
  } | null;
}

export interface BrowserRadarHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  onLaunchHeadful?: () => void;
  onExtractVault?: (sessionId: string) => void;
  onEmergencyStop?: () => void;
  onClose?: () => void;
}

const useStyles = makeStyles({
  container: {
    backgroundColor: 'rgba(12, 16, 24, 0.94)',
    color: '#E0E6ED',
    ...shorthands.border('1px', 'solid', 'rgba(0, 240, 255, 0.3)'),
    ...shorthands.borderRadius('12px'),
    boxShadow: '0 8px 32px rgba(0, 0, 0, 0.6), inset 0 0 16px rgba(0, 240, 255, 0.05)',
    backdropFilter: 'blur(16px)',
    width: '460px',
    maxWidth: '92vw',
    ...shorthands.padding('16px'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('14px'),
    fontFamily: '"Segoe UI", system-ui, -apple-system, sans-serif',
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    ...shorthands.borderBottom('1px', 'solid', 'rgba(255, 255, 255, 0.08)'),
    paddingBottom: '10px',
  },
  titleGroup: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('10px'),
  },
  title: {
    fontSize: '15px',
    fontWeight: '700',
    letterSpacing: '0.05em',
    color: '#00F0FF',
    textTransform: 'uppercase',
  },
  statusBadge: {
    fontWeight: '700',
    fontSize: '11px',
    letterSpacing: '0.05em',
  },
  radarDisplay: {
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
    ...shorthands.borderRadius('8px'),
    ...shorthands.padding('12px'),
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.05)'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('8px'),
  },
  urlRow: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    fontSize: '12px',
    color: '#8A99AD',
  },
  urlText: {
    color: '#FFFFFF',
    fontWeight: '600',
    ...shorthands.overflow('hidden'),
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
    maxWidth: '320px',
  },
  metricsGrid: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr 1fr',
    ...shorthands.gap('8px'),
    marginTop: '4px',
  },
  metricCard: {
    backgroundColor: 'rgba(255, 255, 255, 0.03)',
    ...shorthands.borderRadius('6px'),
    ...shorthands.padding('8px'),
    textAlign: 'center',
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.04)'),
  },
  metricVal: {
    fontSize: '16px',
    fontWeight: '700',
    color: '#00F0FF',
  },
  metricLabel: {
    fontSize: '10px',
    textTransform: 'uppercase',
    color: '#708090',
    marginTop: '2px',
  },
  shieldStatusCard: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('10px'),
    ...shorthands.padding('10px'),
    ...shorthands.borderRadius('8px'),
    ...shorthands.border('1px', 'solid'),
  },
  shieldSecure: {
    backgroundColor: 'rgba(0, 255, 128, 0.06)',
    ...shorthands.borderColor('rgba(0, 255, 128, 0.25)'),
    color: '#00FF80',
  },
  shieldCart: {
    backgroundColor: 'rgba(255, 170, 0, 0.08)',
    ...shorthands.borderColor('rgba(255, 170, 0, 0.35)'),
    color: '#FFAA00',
  },
  shieldBlocked: {
    backgroundColor: 'rgba(255, 0, 85, 0.1)',
    ...shorthands.borderColor('rgba(255, 0, 85, 0.4)'),
    color: '#FF0055',
  },
  actionsRow: {
    display: 'flex',
    ...shorthands.gap('8px'),
    justifyContent: 'space-between',
    marginTop: '4px',
  },
  primaryBtn: {
    backgroundColor: 'rgba(0, 240, 255, 0.15)',
    color: '#00F0FF',
    ...shorthands.border('1px', 'solid', 'rgba(0, 240, 255, 0.4)'),
    fontWeight: '600',
    fontSize: '12px',
    ':hover': {
      backgroundColor: 'rgba(0, 240, 255, 0.3)',
      color: '#FFFFFF',
    },
  },
  vaultBtn: {
    backgroundColor: 'rgba(160, 100, 255, 0.15)',
    color: '#D4B5FF',
    ...shorthands.border('1px', 'solid', 'rgba(160, 100, 255, 0.4)'),
    fontWeight: '600',
    fontSize: '12px',
    ':hover': {
      backgroundColor: 'rgba(160, 100, 255, 0.3)',
      color: '#FFFFFF',
    },
  },
  guardianBtn: {
    backgroundColor: 'rgba(255, 0, 85, 0.2)',
    color: '#FF4D88',
    ...shorthands.border('1px', 'solid', 'rgba(255, 0, 85, 0.5)'),
    fontWeight: '700',
    fontSize: '12px',
    ':hover': {
      backgroundColor: 'rgba(255, 0, 85, 0.4)',
      color: '#FFFFFF',
    },
  },
});

export const BrowserRadarHUD: React.FC<BrowserRadarHUDProps> = ({
  externalEvent,
  onLaunchHeadful,
  onExtractVault,
  onEmergencyStop,
  onClose,
}) => {
  const styles = useStyles();

  const [telemetry, setTelemetry] = useState<BrowserRadarTelemetryPayload>({
    activeSessions: [
      {
        sessionId: 'session_demo_local',
        mode: 'HEADLESS',
        status: 'ACTIVE',
        activeUrl: 'https://arxiv.org/abs/2602.04015',
        pageTitle: 'Quantum Fault-Tolerant Architectures in Sovereign Systems',
        startedAt: new Date().toISOString(),
        blockedRequestCount: 14,
        totalInteractiveElements: 42,
        hasPasswordFields: false,
        hasPaymentFields: false,
        isCartDetected: false,
      },
    ],
    totalBlockedAds: 14,
    antiCheckoutStatus: 'SECURE_ACTIVE',
    isGuardianHalted: false,
    recentResearchNote: {
      title: 'Quantum Fault-Tolerant Architectures',
      filePath: 'vault/research/quantum-fault-tolerant-architectures.md',
      researchedAt: new Date().toISOString(),
    },
  });

  // Handle incoming WebSocket telemetry events
  useEffect(() => {
    if (externalEvent && externalEvent.type === 'BROWSER_RADAR_TELEMETRY') {
      setTelemetry((prev) => ({
        ...prev,
        ...externalEvent.payload,
      }));
    }
  }, [externalEvent]);

  const activeSession = telemetry.activeSessions[0];

  const getShieldStyle = () => {
    if (telemetry.antiCheckoutStatus === 'CHECKOUT_BLOCKED') return styles.shieldBlocked;
    if (telemetry.antiCheckoutStatus === 'CART_DETECTED') return styles.shieldCart;
    return styles.shieldSecure;
  };

  const getShieldText = () => {
    if (telemetry.antiCheckoutStatus === 'CHECKOUT_BLOCKED') {
      return 'Rule 8 Shield: Checkout CTAs and Payment Triggers Hard-Blocked';
    }
    if (telemetry.antiCheckoutStatus === 'CART_DETECTED') {
      return 'Rule 8 Boundary: Shopping Cart Detected ("Fill carts and stop")';
    }
    return 'Rule 8 Invariant: Anti-Checkout Visual Barrier Active (0 Risks)';
  };

  return (
    <Card className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.titleGroup}>
          <ShieldRegular style={{ color: '#00F0FF', fontSize: '18px' }} />
          <span className={styles.title}>Browser Radar Co-Pilot</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Badge
            className={styles.statusBadge}
            appearance="filled"
            color={
              telemetry.isGuardianHalted
                ? 'danger'
                : activeSession && activeSession.status === 'ACTIVE'
                ? 'success'
                : 'informative'
            }
          >
            {telemetry.isGuardianHalted
              ? 'GUARDIAN HALTED'
              : activeSession
              ? activeSession.status
              : 'IDLE'}
          </Badge>
          {onClose && (
            <Button
              appearance="subtle"
              size="small"
              icon={<DismissRegular />}
              onClick={onClose}
              aria-label="Close Browser Radar"
            />
          )}
        </div>
      </div>

      {/* Active Navigation & DOM Radar */}
      <div className={styles.radarDisplay}>
        <div className={styles.urlRow}>
          <span>PAGE:</span>
          <span className={styles.urlText}>
            {activeSession ? activeSession.pageTitle || 'Untitled Page' : 'No Active Session'}
          </span>
        </div>
        <div className={styles.urlRow}>
          <span>URL:</span>
          <span className={styles.urlText}>
            {activeSession ? activeSession.activeUrl || 'about:blank' : 'None'}
          </span>
        </div>

        {/* Telemetry Metrics */}
        <div className={styles.metricsGrid}>
          <div className={styles.metricCard}>
            <div className={styles.metricVal}>
              {activeSession ? activeSession.mode : 'N/A'}
            </div>
            <div className={styles.metricLabel}>Mode</div>
          </div>
          <div className={styles.metricCard}>
            <div className={styles.metricVal}>{telemetry.totalBlockedAds}</div>
            <div className={styles.metricLabel}>Ads Blocked</div>
          </div>
          <div className={styles.metricCard}>
            <div className={styles.metricVal}>
              {activeSession ? activeSession.totalInteractiveElements || 0 : 0}
            </div>
            <div className={styles.metricLabel}>DOM Elements</div>
          </div>
        </div>
      </div>

      {/* Anti-Checkout Shield Status Card */}
      <div className={`${styles.shieldStatusCard} ${getShieldStyle()}`}>
        <ShieldRegular style={{ fontSize: '20px', flexShrink: 0 }} />
        <div style={{ fontSize: '11px', fontWeight: '600', lineHeight: '1.4' }}>
          {getShieldText()}
        </div>
      </div>

      {/* Recent Obsidian Research Note */}
      {telemetry.recentResearchNote && (
        <div
          style={{
            fontSize: '11px',
            color: '#A0AEC0',
            backgroundColor: 'rgba(255, 255, 255, 0.02)',
            padding: '8px',
            borderRadius: '6px',
            display: 'flex',
            alignItems: 'center',
            gap: '6px',
          }}
        >
          <DocumentRegular style={{ color: '#D4B5FF' }} />
          <span>Vault Note:</span>
          <span style={{ color: '#D4B5FF', fontWeight: '600' }}>
            {telemetry.recentResearchNote.title}
          </span>
        </div>
      )}

      {/* 1-Click Interactive Operator Controls */}
      <div className={styles.actionsRow}>
        <Button
          className={styles.primaryBtn}
          size="small"
          icon={<OpenRegular />}
          onClick={onLaunchHeadful}
        >
          Launch Headful
        </Button>
        <Button
          className={styles.vaultBtn}
          size="small"
          icon={<DocumentRegular />}
          onClick={() => activeSession && onExtractVault && onExtractVault(activeSession.sessionId)}
        >
          Extract to Vault
        </Button>
        <Button
          className={styles.guardianBtn}
          size="small"
          icon={<ArrowResetRegular />}
          onClick={onEmergencyStop}
        >
          Guardian Stop
        </Button>
      </div>
    </Card>
  );
};
