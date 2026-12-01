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
  NavigationRegular,
  ShieldRegular,
  Speaker2Regular,
  DesktopRegular,
} from '@fluentui/react-icons';

export interface SpatialAudioTelemetryPayload {
  vadState: 'SILENCE' | 'SPEECH_ONSET' | 'ACTIVE_SPEECH' | 'SPEECH_OFFSET';
  energyDb: number;
  isSpeech: boolean;
  bargeInActive: boolean;
  ttfaMs: number;
  timbre: string;
  coordinates: { x: number; y: number; z: number };
  azimuthDeg: number;
  elevationDeg: number;
  panStereo: number;
  monitorId: number;
  isCenteredFallback: boolean;
  activeWindowTitle?: string;
  frequencyBands?: {
    bass: number;
    mid: number;
    treble: number;
    overall: number;
  };
}

export interface SpatialAudioHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  sendMessage?: (msg: any) => void;
  onClose?: () => void;
}

const useStyles = makeStyles({
  container: {
    position: 'fixed',
    bottom: '24px',
    right: '24px',
    width: '520px',
    backgroundColor: 'rgba(10, 14, 23, 0.95)',
    backdropFilter: 'blur(20px)',
    border: '1px solid rgba(0, 229, 255, 0.35)',
    boxShadow: '0 12px 40px rgba(0, 0, 0, 0.75), 0 0 20px rgba(0, 229, 255, 0.2)',
    ...shorthands.borderRadius('12px'),
    ...shorthands.padding('16px'),
    color: '#e2e8f0',
    fontFamily: 'Segoe UI, system-ui, sans-serif',
    zIndex: 1200,
    userSelect: 'none',
  },
  header: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: '12px',
    paddingBottom: '8px',
    borderBottom: '1px solid rgba(0, 229, 255, 0.15)',
  },
  headerTitle: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    fontWeight: 600,
    fontSize: '13px',
    letterSpacing: '0.8px',
    color: '#00e5ff',
    textTransform: 'uppercase',
  },
  badgeRow: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('6px'),
    marginBottom: '14px',
    flexWrap: 'wrap',
  },
  mainGrid: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr',
    ...shorthands.gap('14px'),
  },
  panelCard: {
    backgroundColor: 'rgba(15, 23, 42, 0.65)',
    border: '1px solid rgba(255, 255, 255, 0.08)',
    ...shorthands.borderRadius('8px'),
    ...shorthands.padding('10px'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('8px'),
  },
  panelLabel: {
    fontSize: '11px',
    fontWeight: 600,
    color: '#94a3b8',
    textTransform: 'uppercase',
    letterSpacing: '0.5px',
  },
  spectrumContainer: {
    display: 'flex',
    alignItems: 'flex-end',
    justifyContent: 'space-between',
    height: '68px',
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
    ...shorthands.borderRadius('6px'),
    ...shorthands.padding('4px 8px'),
    ...shorthands.gap('3px'),
  },
  spectrumBar: {
    flex: 1,
    backgroundColor: '#00e5ff',
    ...shorthands.borderRadius('2px 2px 0 0'),
    transition: 'height 80ms ease-out',
    minHeight: '4px',
  },
  radarDisplay: {
    position: 'relative',
    height: '90px',
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
    ...shorthands.borderRadius('6px'),
    ...shorthands.overflow('hidden'),
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    border: '1px solid rgba(0, 229, 255, 0.12)',
  },
  radarCircle: {
    position: 'absolute',
    ...shorthands.borderRadius('50%'),
    border: '1px dashed rgba(0, 229, 255, 0.25)',
  },
  listenerCenter: {
    width: '8px',
    height: '8px',
    backgroundColor: '#38bdf8',
    ...shorthands.borderRadius('50%'),
    boxShadow: '0 0 8px #38bdf8',
    zIndex: 2,
  },
  targetBlip: {
    position: 'absolute',
    width: '10px',
    height: '10px',
    backgroundColor: '#10b981',
    ...shorthands.borderRadius('50%'),
    boxShadow: '0 0 10px #10b981',
    transform: 'translate(-50%, -50%)',
    transition: 'all 120ms ease-out',
    zIndex: 3,
  },
  panMeterTrack: {
    position: 'relative',
    height: '6px',
    backgroundColor: 'rgba(255, 255, 255, 0.1)',
    ...shorthands.borderRadius('3px'),
    marginTop: '6px',
    overflow: 'hidden',
  },
  panThumb: {
    position: 'absolute',
    top: 0,
    width: '10px',
    height: '6px',
    backgroundColor: '#00e5ff',
    ...shorthands.borderRadius('3px'),
    transform: 'translateX(-50%)',
    transition: 'left 100ms ease-out',
  },
  metricsRow: {
    display: 'flex',
    justifyContent: 'space-between',
    fontSize: '11px',
    color: '#cbd5e1',
    marginTop: '2px',
  },
});

export const SpatialAudioHUD: React.FC<SpatialAudioHUDProps> = ({
  externalEvent,
  sendMessage,
  onClose,
}) => {
  const styles = useStyles();
  const [telemetry, setTelemetry] = useState<SpatialAudioTelemetryPayload>({
    vadState: 'SILENCE',
    energyDb: -52.0,
    isSpeech: false,
    bargeInActive: false,
    ttfaMs: 22.4,
    timbre: 'JARVIS_BRITISH_BUTLER',
    coordinates: { x: 0.0, y: 0.0, z: 0.75 },
    azimuthDeg: 0.0,
    elevationDeg: 0.0,
    panStereo: 0.0,
    monitorId: 0,
    isCenteredFallback: true,
    activeWindowTitle: 'Ready',
    frequencyBands: { bass: 0.2, mid: 0.35, treble: 0.15, overall: 0.25 },
  });

  const [minimized, setMinimized] = useState<boolean>(false);

  // Ingest incoming WebSocket telemetry
  useEffect(() => {
    if (!externalEvent) return;
    const { type, payload } = externalEvent;
    if (type === 'SPATIAL_AUDIO_TELEMETRY' && payload) {
      setTelemetry((prev) => ({
        ...prev,
        ...payload,
      }));
    }
  }, [externalEvent]);

  // Generate 16 animated spectrum bars
  const renderSpectrumBars = () => {
    const barsCount = 16;
    const overall = telemetry.frequencyBands?.overall || 0.15;
    return Array.from({ length: barsCount }, (_, i) => {
      // Simulate frequency curve across 16 bands
      const factor = Math.sin((i / (barsCount - 1)) * Math.PI);
      const heightPercent = Math.min(100, Math.max(8, Math.round((overall * factor * 100) + (i % 3) * 5)));
      const isHigh = heightPercent > 70;
      return (
        <div
          key={i}
          className={styles.spectrumBar}
          style={{
            height: `${heightPercent}%`,
            backgroundColor: isHigh ? '#f59e0b' : '#00e5ff',
          }}
        />
      );
    });
  };

  const blipLeftPercent = 50 + (telemetry.panStereo * 40); // 10% to 90%
  const blipTopPercent = 50 - (telemetry.elevationDeg * 0.8);

  return (
    <Card className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.headerTitle}>
          <SoundWaveCircleRegular fontSize={18} />
          <span>Spatial Neural Audio Soundstage</span>
        </div>
        <div style={{ display: 'flex', gap: '6px' }}>
          <Button
            size="small"
            appearance="subtle"
            onClick={() => setMinimized(!minimized)}
            style={{ minWidth: '24px', padding: '2px 6px', color: '#94a3b8' }}
          >
            {minimized ? '+' : '-'}
          </Button>
          {onClose && (
            <Button
              size="small"
              appearance="subtle"
              aria-label="Close Spatial Audio HUD"
              title="Close Spatial Audio HUD"
              icon={<DismissRegular />}
              onClick={onClose}
              style={{ minWidth: '24px', padding: '2px 6px', color: '#94a3b8' }}
            />
          )}
        </div>
      </div>

      {!minimized && (
        <>
          {/* Badge Row */}
          <div className={styles.badgeRow}>
            <Badge
              color={
                telemetry.vadState === 'ACTIVE_SPEECH'
                  ? 'informative'
                  : telemetry.vadState === 'SPEECH_ONSET'
                  ? 'warning'
                  : 'subtle'
              }
              shape="rounded"
            >
              VAD: {telemetry.vadState}
            </Badge>

            <Badge color="success" shape="rounded">
              TTFA: {telemetry.ttfaMs.toFixed(1)}ms (&lt;50ms SLA)
            </Badge>

            <Badge color="important" shape="rounded" icon={<Speaker2Regular />}>
              Jarvis Butler (en-GB)
            </Badge>

            <Badge color="subtle" shape="rounded" icon={<ShieldRegular />}>
              100% Offline (Rule 4)
            </Badge>
          </div>

          {/* Main Grid: Frequency Spectrum + Spatial Radar */}
          <div className={styles.mainGrid}>
            {/* Frequency Spectrum Analyzer */}
            <div className={styles.panelCard}>
              <div className={styles.panelLabel}>Acoustic Frequency Spectrum</div>
              <div className={styles.spectrumContainer}>{renderSpectrumBars()}</div>
              <div className={styles.metricsRow}>
                <span>Bass: {Math.round((telemetry.frequencyBands?.bass || 0) * 100)}%</span>
                <span>Mid: {Math.round((telemetry.frequencyBands?.mid || 0) * 100)}%</span>
                <span>Treble: {Math.round((telemetry.frequencyBands?.treble || 0) * 100)}%</span>
              </div>
            </div>

            {/* Spatial Soundstage Radar & Compass */}
            <div className={styles.panelCard}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div className={styles.panelLabel}>3D Spatial Soundstage</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '4px', fontSize: '10px', color: '#38bdf8' }}>
                  <DesktopRegular fontSize={12} />
                  <span>Mon {telemetry.monitorId}</span>
                </div>
              </div>

              <div className={styles.radarDisplay}>
                <div className={styles.radarCircle} style={{ width: '40px', height: '40px' }} />
                <div className={styles.radarCircle} style={{ width: '75px', height: '75px' }} />
                <div className={styles.listenerCenter} title="Listener Origin (0,0)" />
                <div
                  className={styles.targetBlip}
                  style={{
                    left: `${blipLeftPercent}%`,
                    top: `${blipTopPercent}%`,
                  }}
                  title={`Target: ${telemetry.activeWindowTitle || 'Window'}`}
                />
              </div>

              {/* Stereo Panning Indicator */}
              <div>
                <div className={styles.metricsRow}>
                  <span>L ({Math.round(-telemetry.panStereo * 100)}%)</span>
                  <span>
                    {telemetry.isCenteredFallback ? 'Centered Fallback' : `${telemetry.azimuthDeg.toFixed(1)}° Azimuth`}
                  </span>
                  <span>R ({Math.round(telemetry.panStereo * 100)}%)</span>
                </div>
                <div className={styles.panMeterTrack}>
                  <div className={styles.panThumb} style={{ left: `${blipLeftPercent}%` }} />
                </div>
              </div>
            </div>
          </div>

          {/* Quick Controls */}
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', marginTop: '12px' }}>
            <Button
              size="small"
              appearance="secondary"
              icon={<NavigationRegular />}
              onClick={() => {
                if (sendMessage) {
                  sendMessage({ action: 'recenter_soundstage' });
                }
                setTelemetry((prev) => ({
                  ...prev,
                  coordinates: { x: 0, y: 0, z: 0.75 },
                  panStereo: 0,
                  azimuthDeg: 0,
                  elevationDeg: 0,
                  isCenteredFallback: true,
                }));
              }}
            >
              Recenter Stage
            </Button>
          </div>
        </>
      )}
    </Card>
  );
};
