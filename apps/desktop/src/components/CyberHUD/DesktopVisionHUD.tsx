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
  EyeRegular,
  DocumentRegular,
  RecordRegular,
  StopRegular,
  CheckmarkCircleRegular,
  ErrorCircleRegular,
  DesktopRegular,
} from '@fluentui/react-icons';

export interface ActiveWindowTelemetry {
  hwnd: number;
  title: string;
  processName: string;
  processId: number;
  bounds: {
    width: number;
    height: number;
    centerX: number;
    centerY: number;
  };
}

export interface DesktopVisionTelemetryPayload {
  activeWindow: ActiveWindowTelemetry | null;
  totalControls: number;
  totalOcrTokens: number;
  antiCheckoutStatus: 'SECURE_ACTIVE' | 'CART_DETECTED' | 'CHECKOUT_BLOCKED';
  isRecordingWorkflow: boolean;
  activeWorkflowTitle?: string | null;
  isGuardianHalted: boolean;
  recentWorkflowNote?: {
    slug: string;
    title: string;
    stepCount: number;
    vaultPath: string;
  } | null;
}

export interface DesktopVisionHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  onPerceiveScreen?: () => void;
  onInspectActiveWindow?: () => void;
  onToggleWorkflowRecording?: (isRecording: boolean) => void;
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
  titleText: {
    fontSize: '13px',
    fontWeight: 700,
    letterSpacing: '1px',
    color: '#00F0FF',
    textTransform: 'uppercase',
  },
  statusBadge: {
    fontSize: '11px',
    fontWeight: 600,
  },
  contentBody: {
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('12px'),
  },
  cardSection: {
    backgroundColor: 'rgba(255, 255, 255, 0.03)',
    ...shorthands.borderRadius('8px'),
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.06)'),
    ...shorthands.padding('10px 12px'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('6px'),
  },
  sectionTitle: {
    fontSize: '11px',
    fontWeight: 600,
    color: '#8A99AD',
    textTransform: 'uppercase',
    letterSpacing: '0.5px',
  },
  detailRow: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    fontSize: '12px',
  },
  detailLabel: {
    color: '#8A99AD',
  },
  detailValue: {
    color: '#FFFFFF',
    fontWeight: 500,
  },
  metricsGrid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(3, 1fr)',
    ...shorthands.gap('8px'),
  },
  metricCard: {
    backgroundColor: 'rgba(255, 255, 255, 0.02)',
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.05)'),
    ...shorthands.borderRadius('6px'),
    ...shorthands.padding('8px'),
    textAlign: 'center',
  },
  metricValue: {
    fontSize: '16px',
    fontWeight: 700,
    color: '#00F0FF',
  },
  metricLabel: {
    fontSize: '10px',
    color: '#8A99AD',
    textTransform: 'uppercase',
  },
  shieldStatusActive: {
    ...shorthands.borderColor('rgba(16, 185, 129, 0.4)'),
    backgroundColor: 'rgba(16, 185, 129, 0.08)',
  },
  shieldStatusWarning: {
    ...shorthands.borderColor('rgba(0, 240, 255, 0.4)'),
    backgroundColor: 'rgba(0, 240, 255, 0.08)',
  },
  shieldStatusBlocked: {
    ...shorthands.borderColor('rgba(239, 68, 68, 0.5)'),
    backgroundColor: 'rgba(239, 68, 68, 0.1)',
  },
  controlsRow: {
    display: 'flex',
    ...shorthands.gap('8px'),
    marginTop: '4px',
  },
  emergencyBtn: {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    color: '#FF6B6B',
    ...shorthands.borderColor('rgba(239, 68, 68, 0.4)'),
    '&:hover': {
      backgroundColor: 'rgba(239, 68, 68, 0.25)',
      ...shorthands.borderColor('rgba(239, 68, 68, 0.8)'),
    },
  },
});

export const DesktopVisionHUD: React.FC<DesktopVisionHUDProps> = ({
  externalEvent,
  onPerceiveScreen,
  onInspectActiveWindow,
  onToggleWorkflowRecording,
  onEmergencyStop,
  onClose,
}) => {
  const styles = useStyles();

  const [telemetry, setTelemetry] = useState<DesktopVisionTelemetryPayload>({
    activeWindow: {
      hwnd: 1048576,
      title: 'Phenom Sovereign Assistant - Windows 11',
      processName: 'phenom.exe',
      processId: 4120,
      bounds: {
        width: 1440,
        height: 900,
        centerX: 720,
        centerY: 450,
      },
    },
    totalControls: 48,
    totalOcrTokens: 112,
    antiCheckoutStatus: 'SECURE_ACTIVE',
    isRecordingWorkflow: false,
    activeWorkflowTitle: null,
    isGuardianHalted: false,
    recentWorkflowNote: {
      slug: 'monthly-report-export',
      title: 'Monthly Report Export',
      stepCount: 4,
      vaultPath: 'vault/workflows/monthly-report-export.md',
    },
  });

  useEffect(() => {
    if (externalEvent?.type === 'DESKTOP_VISION_TELEMETRY' && externalEvent.payload) {
      setTelemetry((prev) => ({
        ...prev,
        ...externalEvent.payload,
      }));
    }
  }, [externalEvent]);

  const getShieldStyle = (status: string) => {
    switch (status) {
      case 'CHECKOUT_BLOCKED':
        return styles.shieldStatusBlocked;
      case 'CART_DETECTED':
        return styles.shieldStatusWarning;
      case 'SECURE_ACTIVE':
      default:
        return styles.shieldStatusActive;
    }
  };

  const getShieldLabel = (status: string) => {
    switch (status) {
      case 'CHECKOUT_BLOCKED':
        return 'CHECKOUT CTA BLOCKED (RULE 8)';
      case 'CART_DETECTED':
        return 'CART DETECTED (FILL & STOP)';
      case 'SECURE_ACTIVE':
      default:
        return 'RULE 8 SHIELD ACTIVE';
    }
  };

  return (
    <Card className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.titleGroup}>
          <DesktopRegular style={{ color: '#00F0FF', fontSize: '18px' }} />
          <span className={styles.titleText}>Desktop Vision & UIA Shield</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Badge
            appearance="filled"
            color={telemetry.isGuardianHalted ? 'danger' : 'success'}
            className={styles.statusBadge}
          >
            {telemetry.isGuardianHalted ? 'GUARDIAN HALTED' : 'UIA ONLINE'}
          </Badge>
          {onClose && (
            <Button
              appearance="subtle"
              icon={<DismissRegular />}
              size="small"
              onClick={onClose}
              title="Close HUD"
            />
          )}
        </div>
      </div>

      <div className={styles.contentBody}>
        {/* Active Window Section */}
        <div className={styles.cardSection}>
          <span className={styles.sectionTitle}>Active Desktop Focus</span>
          {telemetry.activeWindow ? (
            <>
              <div className={styles.detailRow}>
                <span className={styles.detailLabel}>Title:</span>
                <span
                  className={styles.detailValue}
                  style={{ maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                >
                  {telemetry.activeWindow.title}
                </span>
              </div>
              <div className={styles.detailRow}>
                <span className={styles.detailLabel}>Process / PID:</span>
                <span className={styles.detailValue}>
                  {telemetry.activeWindow.processName} ({telemetry.activeWindow.processId})
                </span>
              </div>
              <div className={styles.detailRow}>
                <span className={styles.detailLabel}>Coordinates:</span>
                <span className={styles.detailValue}>
                  {telemetry.activeWindow.bounds.width}x{telemetry.activeWindow.bounds.height} @ ({telemetry.activeWindow.bounds.centerX}, {telemetry.activeWindow.bounds.centerY})
                </span>
              </div>
            </>
          ) : (
            <div className={styles.detailRow}>
              <span className={styles.detailLabel}>No interactive window focused</span>
            </div>
          )}
        </div>

        {/* Metrics Grid */}
        <div className={styles.metricsGrid}>
          <div className={styles.metricCard}>
            <div className={styles.metricValue}>{telemetry.totalControls}</div>
            <div className={styles.metricLabel}>UIA Controls</div>
          </div>
          <div className={styles.metricCard}>
            <div className={styles.metricValue}>{telemetry.totalOcrTokens}</div>
            <div className={styles.metricLabel}>OCR Tokens</div>
          </div>
          <div className={styles.metricCard}>
            <div className={styles.metricValue}>
              {telemetry.isRecordingWorkflow ? 'REC' : 'IDLE'}
            </div>
            <div className={styles.metricLabel}>Workflow Scribe</div>
          </div>
        </div>

        {/* Rule 8 Shield Badge Section */}
        <div className={`${styles.cardSection} ${getShieldStyle(telemetry.antiCheckoutStatus)}`}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ShieldRegular style={{ color: '#00F0FF', fontSize: '16px' }} />
              <span style={{ fontSize: '11px', fontWeight: 700, color: '#FFFFFF', letterSpacing: '0.5px' }}>
                {getShieldLabel(telemetry.antiCheckoutStatus)}
              </span>
            </div>
            {telemetry.antiCheckoutStatus === 'CHECKOUT_BLOCKED' ? (
              <ErrorCircleRegular style={{ color: '#FF6B6B', fontSize: '16px' }} />
            ) : (
              <CheckmarkCircleRegular style={{ color: '#10B981', fontSize: '16px' }} />
            )}
          </div>
        </div>

        {/* Recent Workflow Scribe Note */}
        {telemetry.recentWorkflowNote && (
          <div className={styles.cardSection}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <DocumentRegular style={{ color: '#00F0FF', fontSize: '14px' }} />
              <span className={styles.sectionTitle}>Distilled Obsidian Procedure</span>
            </div>
            <div className={styles.detailRow}>
              <span className={styles.detailLabel}>Title:</span>
              <span className={styles.detailValue}>{telemetry.recentWorkflowNote.title}</span>
            </div>
            <div className={styles.detailRow}>
              <span className={styles.detailLabel}>Path:</span>
              <span
                className={styles.detailValue}
                style={{ fontSize: '11px', color: '#8A99AD', maxWidth: '280px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
              >
                {telemetry.recentWorkflowNote.vaultPath}
              </span>
            </div>
          </div>
        )}

        {/* 1-Click Action Controls */}
        <div className={styles.controlsRow}>
          <Button
            appearance="secondary"
            size="small"
            icon={<DesktopRegular />}
            onClick={onInspectActiveWindow}
            style={{ flex: 1 }}
          >
            Inspect
          </Button>
          <Button
            appearance="secondary"
            size="small"
            icon={<EyeRegular />}
            onClick={onPerceiveScreen}
            style={{ flex: 1 }}
          >
            Perceive
          </Button>
          <Button
            appearance="secondary"
            size="small"
            icon={telemetry.isRecordingWorkflow ? <StopRegular /> : <RecordRegular />}
            onClick={() => onToggleWorkflowRecording?.(!telemetry.isRecordingWorkflow)}
            style={{ flex: 1 }}
          >
            {telemetry.isRecordingWorkflow ? 'Stop' : 'Record'}
          </Button>
          <Button
            appearance="outline"
            size="small"
            className={styles.emergencyBtn}
            onClick={onEmergencyStop}
            style={{ flex: 1 }}
          >
            Halt
          </Button>
        </div>
      </div>
    </Card>
  );
};
