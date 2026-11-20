import React, { useState, useEffect } from 'react';
import {
  Card,
  Button,
  Badge,
  makeStyles,
  shorthands,
} from '@fluentui/react-components';
import {
  SoundWaveCircleRegular,
  DismissRegular,
  ShieldRegular,
  Speaker2Regular,
  MicRegular,
  MicOffRegular,
  CheckmarkCircleRegular,
  ErrorCircleRegular,
  DesktopRegular,
} from '@fluentui/react-icons';

export interface AudioSessionItem {
  sessionId: string;
  processName: string;
  displayName: string;
  volumeLevel: number;
  isMuted: boolean;
  isActive: boolean;
}

export interface AudioEnvironmentTelemetryPayload {
  teleconference: {
    isInCall: boolean;
    callState: 'IDLE' | 'IN_CALL' | 'MUTED_IN_CALL';
    appName?: string | null;
    meetingTitle?: string | null;
    micActive: boolean;
    interruptionSafe: boolean;
  };
  acousticScene: {
    scene: 'SPEECH' | 'MUSIC' | 'NOTIFICATION' | 'SILENCE_QUIET' | 'NOISY_BACKGROUND';
    interruptionRiskScore: number;
    rmsEnergy: number;
    zeroCrossingRate: number;
    spectralCentroidHz: number;
  };
  endpoints: {
    defaultOutputName?: string | null;
    defaultInputName?: string | null;
    totalDevices: number;
  };
  duckingState: {
    isDucked: boolean;
    currentAttenuation: number;
  };
  activeSessions: AudioSessionItem[];
  isGuardianHalted: boolean;
}

export interface AudioEnvironmentHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  onToggleDucking?: (shouldDuck: boolean) => void;
  onScanEnvironment?: () => void;
  onEmergencyStop?: () => void;
  onClose?: () => void;
}

const useStyles = makeStyles({
  container: {
    backgroundColor: 'rgba(12, 16, 24, 0.94)',
    color: '#E0E6ED',
    ...shorthands.border('1px', 'solid', 'rgba(14, 165, 233, 0.3)'),
    ...shorthands.borderRadius('12px'),
    boxShadow: '0 8px 32px rgba(0, 0, 0, 0.6), inset 0 0 16px rgba(14, 165, 233, 0.05)',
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
    backgroundColor: 'rgba(16, 24, 38, 0.8)',
    ...shorthands.borderBottom('1px', 'solid', 'rgba(14, 165, 233, 0.2)'),
  },
  headerTitle: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    fontSize: '13px',
    fontWeight: 700,
    letterSpacing: '0.08em',
    color: '#38BDF8',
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
    backgroundColor: 'rgba(18, 24, 36, 0.6)',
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
  callBannerInCall: {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    ...shorthands.border('1px', 'solid', 'rgba(239, 68, 68, 0.4)'),
    ...shorthands.borderRadius('8px'),
    ...shorthands.padding('10px', '12px'),
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  callBannerIdle: {
    backgroundColor: 'rgba(16, 185, 129, 0.12)',
    ...shorthands.border('1px', 'solid', 'rgba(16, 185, 129, 0.3)'),
    ...shorthands.borderRadius('8px'),
    ...shorthands.padding('10px', '12px'),
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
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
    minWidth: '75px',
  },
  value: {
    fontFamily: 'Consolas, monospace',
    fontSize: '11px',
    color: '#F8FAFC',
    wordBreak: 'break-all',
  },
  riskMeterTrack: {
    height: '6px',
    backgroundColor: 'rgba(255, 255, 255, 0.1)',
    ...shorthands.borderRadius('3px'),
    overflowX: 'hidden',
    overflowY: 'hidden',
    position: 'relative',
    marginTop: '4px',
  },
  riskMeterFill: {
    height: '100%',
    ...shorthands.borderRadius('3px'),
    transitionProperty: 'all',
    transitionDuration: '0.3s',
  },
  actionRow: {
    display: 'flex',
    ...shorthands.gap('8px'),
    marginTop: '4px',
  },
  duckBtn: {
    flexGrow: 1,
    height: '30px',
    fontSize: '11px',
    fontWeight: 600,
    backgroundColor: 'rgba(14, 165, 233, 0.2)',
    color: '#BAE6FD',
    ...shorthands.border('1px', 'solid', 'rgba(14, 165, 233, 0.5)'),
    '&:hover': {
      backgroundColor: 'rgba(14, 165, 233, 0.35)',
      ...shorthands.borderColor('#38BDF8'),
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
});

export const AudioEnvironmentHUD: React.FC<AudioEnvironmentHUDProps> = ({
  externalEvent,
  onToggleDucking,
  onScanEnvironment,
  onEmergencyStop,
  onClose,
}) => {
  const styles = useStyles();

  const [telemetry, setTelemetry] = useState<AudioEnvironmentTelemetryPayload>({
    teleconference: {
      isInCall: false,
      callState: 'IDLE',
      appName: null,
      meetingTitle: null,
      micActive: false,
      interruptionSafe: true,
    },
    acousticScene: {
      scene: 'SILENCE_QUIET',
      interruptionRiskScore: 0.05,
      rmsEnergy: 0.005,
      zeroCrossingRate: 0.015,
      spectralCentroidHz: 420.0,
    },
    endpoints: {
      defaultOutputName: 'Speakers (Realtek(R) Audio)',
      defaultInputName: 'Microphone Array (Realtek(R) Audio)',
      totalDevices: 6,
    },
    duckingState: {
      isDucked: false,
      currentAttenuation: 1.0,
    },
    activeSessions: [],
    isGuardianHalted: false,
  });

  useEffect(() => {
    if (!externalEvent) return;

    if (
      externalEvent.type === 'AUDIO_ENVIRONMENT_TELEMETRY' ||
      externalEvent.type.startsWith('acoustic.')
    ) {
      const payload = externalEvent.payload;
      if (payload) {
        setTelemetry((prev) => ({
          ...prev,
          teleconference: payload.teleconference ?? prev.teleconference,
          acousticScene: payload.acousticScene ?? prev.acousticScene,
          endpoints: payload.endpoints ?? prev.endpoints,
          duckingState: payload.duckingState ?? prev.duckingState,
          activeSessions: payload.activeSessions ?? prev.activeSessions,
          isGuardianHalted: payload.isGuardianHalted ?? prev.isGuardianHalted,
        }));
      }
    }
  }, [externalEvent]);

  const risk = telemetry.acousticScene.interruptionRiskScore;
  const riskColor = risk > 0.7 ? '#EF4444' : risk > 0.3 ? '#F59E0B' : '#10B981';

  return (
    <Card className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.headerTitle}>
          <SoundWaveCircleRegular style={{ color: '#38BDF8', fontSize: 16 }} />
          <span>Acoustic Sentinel & Audio Canvas</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {telemetry.isGuardianHalted ? (
            <Badge appearance="filled" color="danger" icon={<ErrorCircleRegular />}>
              HALTED
            </Badge>
          ) : (
            <Badge appearance="filled" color="success" icon={<CheckmarkCircleRegular />}>
              ONLINE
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
        {/* Teleconference Call Banner */}
        <div className={telemetry.teleconference.isInCall ? styles.callBannerInCall : styles.callBannerIdle}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
            <span style={{ fontSize: '11px', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
              {telemetry.teleconference.isInCall ? 'Active Teleconference Detected' : 'Teleconference Idle'}
            </span>
            <span style={{ fontSize: '10px', color: '#94A3B8' }}>
              {telemetry.teleconference.isInCall
                ? `${telemetry.teleconference.appName || 'Meeting'} - ${telemetry.teleconference.meetingTitle || 'In Call'}`
                : 'No voice calls active (Barge-in safe)'}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
            {telemetry.teleconference.micActive ? (
              <Badge appearance="filled" color="important" icon={<MicRegular />}>
                MIC LIVE
              </Badge>
            ) : (
              <Badge appearance="outline" icon={<MicOffRegular />}>
                MIC MUTED
              </Badge>
            )}
          </div>
        </div>

        {/* Interruption Risk & Acoustic Scene */}
        <div className={styles.section}>
          <div className={styles.sectionHeader}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <DesktopRegular style={{ color: '#38BDF8' }} /> Interruption Risk & Scene
            </span>
            <Badge appearance="filled" style={{ backgroundColor: riskColor, color: '#FFFFFF' }}>
              {telemetry.acousticScene.scene}
            </Badge>
          </div>

          <div className={styles.itemRow}>
            <span className={styles.label}>Risk Score:</span>
            <span className={styles.value} style={{ color: riskColor, fontWeight: 700 }}>
              {(risk * 100).toFixed(0)}% {risk > 0.7 ? '(DO NOT DISTURB)' : risk > 0.3 ? '(MODERATE)' : '(SAFE TO SPEAK)'}
            </span>
          </div>

          <div className={styles.riskMeterTrack}>
            <div
              className={styles.riskMeterFill}
              style={{
                width: `${Math.min(100, Math.max(5, risk * 100))}%`,
                backgroundColor: riskColor,
              }}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px', color: '#64748B', marginTop: '4px' }}>
            <span>RMS: {telemetry.acousticScene.rmsEnergy.toFixed(3)}</span>
            <span>ZCR: {telemetry.acousticScene.zeroCrossingRate.toFixed(3)}</span>
            <span>Centroid: {telemetry.acousticScene.spectralCentroidHz.toFixed(0)} Hz</span>
          </div>
        </div>

        {/* Audio Endpoints & Ducking Status */}
        <div className={styles.section}>
          <div className={styles.sectionHeader}>
            <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
              <Speaker2Regular style={{ color: '#34D399' }} /> Audio Endpoints & Attenuation
            </span>
            <Badge appearance="outline" size="small" style={{ color: '#38BDF8', borderColor: '#0284C7' }}>
              {telemetry.duckingState.isDucked ? `DUCKED (${(telemetry.duckingState.currentAttenuation * 100).toFixed(0)}%)` : '100% FULL'}
            </Badge>
          </div>

          <div className={styles.itemRow}>
            <span className={styles.label}>Speaker:</span>
            <span className={styles.value}>
              {telemetry.endpoints.defaultOutputName || 'Default System Output'}
            </span>
          </div>

          <div className={styles.itemRow}>
            <span className={styles.label}>Microphone:</span>
            <span className={styles.value}>
              {telemetry.endpoints.defaultInputName || 'Default System Input'}
            </span>
          </div>
        </div>

        {/* Controls */}
        <div className={styles.actionRow}>
          <Button
            className={styles.duckBtn}
            icon={<Speaker2Regular />}
            onClick={() => onToggleDucking && onToggleDucking(!telemetry.duckingState.isDucked)}
          >
            {telemetry.duckingState.isDucked ? 'Unduck Audio' : 'Duck Media'}
          </Button>
          <Button
            className={styles.duckBtn}
            icon={<SoundWaveCircleRegular />}
            style={{ flexGrow: 0, minWidth: '75px' }}
            onClick={() => onScanEnvironment && onScanEnvironment()}
          >
            Scan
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
