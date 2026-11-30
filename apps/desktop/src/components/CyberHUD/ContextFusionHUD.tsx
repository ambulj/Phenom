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
  CopyRegular,
  ArrowSyncRegular,
  GlobeRegular,
  CodeRegular,
  SendRegular,
  CheckmarkCircleRegular,
  ErrorCircleRegular,
  DesktopRegular,
} from '@fluentui/react-icons';

export interface ContextFusionTelemetryPayload {
  activeWindow: {
    hwnd: number;
    title: string;
    processName: string;
    processId: number;
  } | null;
  browserContext: {
    url: string | null;
    title: string | null;
  } | null;
  editorContext: {
    filePath: string | null;
    fileName: string | null;
    editorName: string | null;
  } | null;
  latestClipboard: {
    id: string;
    text: string;
    contentType: string;
    isRedacted: boolean;
    redactionType?: string | null;
    timestamp: string;
  } | null;
  harvestLatencyMs: number;
  isGuardianHalted: boolean;
}

export interface ContextFusionHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  onHarvestContext?: () => void;
  onTransformFormat?: (targetFormat: string) => void;
  onPipeToActiveApp?: () => void;
  onEmergencyStop?: () => void;
  onClose?: () => void;
}

const useStyles = makeStyles({
  container: {
    backgroundColor: 'rgba(12, 16, 24, 0.94)',
    color: '#E0E6ED',
    ...shorthands.border('1px', 'solid', 'rgba(168, 85, 247, 0.3)'),
    ...shorthands.borderRadius('12px'),
    boxShadow: '0 8px 32px rgba(0, 0, 0, 0.6), inset 0 0 16px rgba(168, 85, 247, 0.05)',
    backdropFilter: 'blur(16px)',
    width: '460px',
    maxHeight: '620px',
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.overflow('hidden'),
    zIndex: 100,
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    ...shorthands.padding('12px', '16px'),
    backgroundColor: 'rgba(24, 20, 36, 0.8)',
    ...shorthands.borderBottom('1px', 'solid', 'rgba(168, 85, 247, 0.2)'),
  },
  headerTitle: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    fontSize: '13px',
    fontWeight: 700,
    letterSpacing: '0.08em',
    color: '#D8B4FE',
    textTransform: 'uppercase',
  },
  body: {
    ...shorthands.padding('14px', '16px'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('12px'),
    overflowY: 'auto',
  },
  section: {
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('6px'),
    backgroundColor: 'rgba(20, 24, 33, 0.6)',
    ...shorthands.borderRadius('8px'),
    ...shorthands.padding('10px', '12px'),
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.05)'),
  },
  sectionHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    fontSize: '11px',
    fontWeight: 600,
    textTransform: 'uppercase',
    letterSpacing: '0.05em',
    color: '#94A3B8',
  },
  itemRow: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    fontSize: '12px',
    color: '#CBD5E1',
  },
  label: {
    color: '#64748B',
    fontSize: '11px',
    minWidth: '65px',
  },
  value: {
    fontFamily: 'Consolas, monospace',
    fontSize: '11px',
    color: '#F8FAFC',
    wordBreak: 'break-all',
  },
  snippetBox: {
    backgroundColor: 'rgba(9, 11, 16, 0.9)',
    ...shorthands.padding('8px', '10px'),
    ...shorthands.borderRadius('6px'),
    fontFamily: 'Consolas, monospace',
    fontSize: '11px',
    color: '#A7F3D0',
    maxHeight: '75px',
    overflowY: 'auto',
    whiteSpace: 'pre-wrap',
    wordBreak: 'break-all',
    ...shorthands.border('1px', 'solid', 'rgba(168, 85, 247, 0.15)'),
  },
  buttonRow: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('6px'),
    flexWrap: 'wrap',
    marginTop: '4px',
  },
  transformBtn: {
    fontSize: '10px',
    minWidth: '55px',
    height: '24px',
    color: '#D8B4FE',
    ...shorthands.borderColor('rgba(168, 85, 247, 0.4)'),
    '&:hover': {
      backgroundColor: 'rgba(168, 85, 247, 0.15)',
      ...shorthands.borderColor('#C084FC'),
    },
  },
  actionRow: {
    display: 'flex',
    ...shorthands.gap('8px'),
    marginTop: '4px',
  },
  pipeBtn: {
    flexGrow: 1,
    height: '30px',
    fontSize: '11px',
    fontWeight: 600,
    backgroundColor: 'rgba(168, 85, 247, 0.2)',
    color: '#E9D5FF',
    ...shorthands.border('1px', 'solid', 'rgba(168, 85, 247, 0.5)'),
    '&:hover': {
      backgroundColor: 'rgba(168, 85, 247, 0.35)',
      ...shorthands.borderColor('#C084FC'),
    },
  },
  haltBtn: {
    height: '30px',
    fontSize: '11px',
    fontWeight: 600,
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    color: '#FCA5A5',
    ...shorthands.border('1px', 'solid', 'rgba(239, 68, 68, 0.4)'),
    '&:hover': {
      backgroundColor: 'rgba(239, 68, 68, 0.3)',
      ...shorthands.borderColor('#F87171'),
    },
  },
  badgeRedacted: {
    backgroundColor: 'rgba(239, 68, 68, 0.2)',
    color: '#FCA5A5',
    ...shorthands.border('1px', 'solid', 'rgba(239, 68, 68, 0.4)'),
  },
  badgeClean: {
    backgroundColor: 'rgba(16, 185, 129, 0.2)',
    color: '#6EE7B7',
    ...shorthands.border('1px', 'solid', 'rgba(16, 185, 129, 0.4)'),
  },
});

export const ContextFusionHUD: React.FC<ContextFusionHUDProps> = ({
  externalEvent,
  onHarvestContext,
  onTransformFormat,
  onPipeToActiveApp,
  onEmergencyStop,
  onClose,
}) => {
  const styles = useStyles();

  const [telemetry, setTelemetry] = useState<ContextFusionTelemetryPayload>({
    activeWindow: null,
    browserContext: null,
    editorContext: null,
    latestClipboard: null,
    harvestLatencyMs: 0,
    isGuardianHalted: false,
  });

  useEffect(() => {
    if (!externalEvent) return;

    if (
      externalEvent.type === 'CONTEXT_FUSION_TELEMETRY' ||
      externalEvent.type.startsWith('context_interop.')
    ) {
      const payload = externalEvent.payload;
      if (payload) {
        setTelemetry((prev) => ({
          ...prev,
          activeWindow: payload.activeWindow ?? prev.activeWindow,
          browserContext: payload.browserContext ?? prev.browserContext,
          editorContext: payload.editorContext ?? prev.editorContext,
          latestClipboard: payload.latestClipboard ?? prev.latestClipboard,
          harvestLatencyMs: payload.harvestLatencyMs ?? prev.harvestLatencyMs,
          isGuardianHalted: payload.isGuardianHalted ?? prev.isGuardianHalted,
        }));
      }
    }
  }, [externalEvent]);

  return (
    <Card className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.headerTitle}>
          <ArrowSyncRegular style={{ color: '#C084FC', fontSize: 16 }} />
          <span>Context Fusion & Clipboard</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {telemetry.isGuardianHalted ? (
            <Badge appearance="filled" color="danger" icon={<ErrorCircleRegular />}>
              HALTED
            </Badge>
          ) : (
            <Badge appearance="filled" color="success" icon={<CheckmarkCircleRegular />}>
              ACTIVE
            </Badge>
          )}
          {onClose && (
            <Button
              appearance="subtle"
              icon={<DismissRegular />}
              size="small"
              onClick={onClose}
              aria-label="Close"
            />
          )}
        </div>
      </div>

      {/* Body */}
      <div className={styles.body}>
        {/* Active Multi-App Context Snapshot */}
        <div className={styles.section}>
          <div className={styles.sectionHeader}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <DesktopRegular style={{ color: '#38BDF8' }} /> Active Context Snapshot
            </span>
            <span style={{ fontSize: '10px', color: '#64748B' }}>
              {telemetry.harvestLatencyMs > 0 ? `${telemetry.harvestLatencyMs.toFixed(1)}ms` : '< 5ms'}
            </span>
          </div>

          <div className={styles.itemRow}>
            <span className={styles.label}>Window:</span>
            <span className={styles.value}>
              {telemetry.activeWindow
                ? `${telemetry.activeWindow.title.slice(0, 36)} (${telemetry.activeWindow.processName})`
                : 'Desktop Idle / None'}
            </span>
          </div>

          <div className={styles.itemRow}>
            <span className={styles.label}>Browser:</span>
            <span className={styles.value}>
              <GlobeRegular style={{ fontSize: 12, marginRight: 4, verticalAlign: 'middle' }} />
              {telemetry.browserContext?.title
                ? telemetry.browserContext.title.slice(0, 38)
                : 'No active web session'}
            </span>
          </div>

          <div className={styles.itemRow}>
            <span className={styles.label}>Editor:</span>
            <span className={styles.value}>
              <CodeRegular style={{ fontSize: 12, marginRight: 4, verticalAlign: 'middle' }} />
              {telemetry.editorContext?.fileName
                ? `${telemetry.editorContext.fileName} (${telemetry.editorContext.editorName})`
                : 'No open document'}
            </span>
          </div>
        </div>

        {/* Live Encrypted Clipboard */}
        <div className={styles.section}>
          <div className={styles.sectionHeader}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <CopyRegular style={{ color: '#34D399' }} /> Live Encrypted Clipboard
            </span>
            <div style={{ display: 'flex', gap: '4px' }}>
              {telemetry.latestClipboard?.isRedacted ? (
                <Badge className={styles.badgeRedacted} size="small">
                  REDACTED
                </Badge>
              ) : (
                <Badge className={styles.badgeClean} size="small">
                  CLEAN
                </Badge>
              )}
              <Badge appearance="outline" size="small" style={{ color: '#D8B4FE', borderColor: '#A855F7' }}>
                {telemetry.latestClipboard?.contentType || 'TEXT'}
              </Badge>
            </div>
          </div>

          <div className={styles.snippetBox}>
            {telemetry.latestClipboard?.text
              ? telemetry.latestClipboard.text.slice(0, 180)
              : '// Clipboard cache empty or awaiting copy...'}
          </div>

          {/* Polyglot Format Conversion Buttons */}
          <div className={styles.buttonRow}>
            <span style={{ fontSize: '10px', color: '#94A3B8', marginRight: '4px' }}>Transform:</span>
            <Button
              className={styles.transformBtn}
              size="small"
              appearance="outline"
              onClick={() => onTransformFormat && onTransformFormat('json')}
            >
              JSON
            </Button>
            <Button
              className={styles.transformBtn}
              size="small"
              appearance="outline"
              onClick={() => onTransformFormat && onTransformFormat('csv')}
            >
              CSV
            </Button>
            <Button
              className={styles.transformBtn}
              size="small"
              appearance="outline"
              onClick={() => onTransformFormat && onTransformFormat('markdown')}
            >
              MD
            </Button>
            <Button
              className={styles.transformBtn}
              size="small"
              appearance="outline"
              onClick={() => onTransformFormat && onTransformFormat('yaml')}
            >
              YAML
            </Button>
            <Button
              className={styles.transformBtn}
              size="small"
              appearance="outline"
              onClick={() => onTransformFormat && onTransformFormat('python')}
            >
              PY
            </Button>
          </div>
        </div>

        {/* Cross-App Data Pipe & Guardian Actions */}
        <div className={styles.actionRow}>
          <Button
            className={styles.pipeBtn}
            icon={<SendRegular />}
            onClick={() => onPipeToActiveApp && onPipeToActiveApp()}
          >
            Pipe to Active App
          </Button>
          <Button
            className={styles.pipeBtn}
            icon={<ArrowSyncRegular />}
            style={{ flexGrow: 0, minWidth: '85px' }}
            onClick={() => onHarvestContext && onHarvestContext()}
          >
            Harvest
          </Button>
          <Button
            className={styles.haltBtn}
            icon={<ShieldRegular />}
            style={{ flexGrow: 0, minWidth: '60px' }}
            onClick={() => onEmergencyStop && onEmergencyStop()}
          >
            HALT
          </Button>
        </div>
      </div>
    </Card>
  );
};
