import React, { useState, useEffect } from 'react';
import {
  Card,
  Button,
  Badge,
  makeStyles,
  shorthands,
} from '@fluentui/react-components';
import {
  ShieldRegular,
  DismissRegular,
  ArrowClockwiseRegular,
  AlertUrgentRegular,
  WarningRegular,
  DesktopRegular,
  DeleteRegular,
} from '@fluentui/react-icons';

export interface ProcessItem {
  pid: number;
  name: string;
  cpuPercent: number;
  memoryMb: number;
  isProtected: boolean;
}

export interface HungWindowItem {
  hwnd: number;
  title: string;
  processName: string;
  pid: number;
  isHung: boolean;
}

export interface SystemSentinelTelemetryPayload {
  hardware?: {
    cpu?: {
      cpuPercent: number;
      coreCount: number;
      frequencyMhz: number;
    };
    ram?: {
      totalMb: number;
      usedMb: number;
      availableMb: number;
      percent: number;
    };
    disk?: {
      totalGb: number;
      usedGb: number;
      freeGb: number;
      percent: number;
    };
    gpu?: {
      name: string;
      gpuUtilizationPercent: number;
      memoryTotalMb: number;
      memoryUsedMb: number;
      memoryFreeMb: number;
      temperatureC: number;
      isWithinVramLimit: boolean;
      localModelMaxVramMb: number;
    } | null;
  };
  process_tree?: {
    topCpuProcesses?: ProcessItem[];
    topMemoryProcesses?: ProcessItem[];
    hungWindows?: HungWindowItem[];
    totalProcessCount?: number;
  };
  sentinelStatus?: 'ONLINE' | 'HALTED';
}

export interface SystemSentinelHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  onOptimizeMemory?: () => void;
  onTerminateProcess?: (pid: number, processName?: string) => void;
  onEmergencyStop?: () => void;
  onClose?: () => void;
}

const useStyles = makeStyles({
  container: {
    backgroundColor: 'rgba(12, 16, 24, 0.95)',
    color: '#E0E6ED',
    ...shorthands.border('1px', 'solid', 'rgba(16, 185, 129, 0.3)'),
    ...shorthands.borderRadius('12px'),
    boxShadow: '0 8px 32px rgba(0, 0, 0, 0.6), inset 0 0 16px rgba(16, 185, 129, 0.05)',
    backdropFilter: 'blur(16px)',
    width: '480px',
    maxHeight: '660px',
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
    backgroundColor: 'rgba(16, 28, 32, 0.85)',
    ...shorthands.borderBottom('1px', 'solid', 'rgba(16, 185, 129, 0.2)'),
  },
  titleRow: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('10px'),
  },
  title: {
    fontSize: '14px',
    fontWeight: 600,
    letterSpacing: '0.05em',
    color: '#10B981',
  },
  body: {
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('14px'),
    ...shorthands.padding('16px'),
    ...shorthands.overflow('hidden', 'auto'),
  },
  metricsGrid: {
    display: 'grid',
    gridTemplateColumns: '1fr 1fr',
    ...shorthands.gap('10px'),
  },
  metricCard: {
    backgroundColor: 'rgba(20, 30, 44, 0.6)',
    ...shorthands.padding('10px', '12px'),
    ...shorthands.borderRadius('8px'),
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.08)'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('4px'),
  },
  metricLabel: {
    fontSize: '11px',
    color: '#94A3B8',
    textTransform: 'uppercase',
    letterSpacing: '0.04em',
  },
  metricValue: {
    fontSize: '16px',
    fontWeight: 700,
    color: '#F8FAFC',
  },
  metricSubtext: {
    fontSize: '11px',
    color: '#64748B',
  },
  gpuCard: {
    backgroundColor: 'rgba(16, 32, 28, 0.6)',
    ...shorthands.padding('12px'),
    ...shorthands.borderRadius('8px'),
    ...shorthands.border('1px', 'solid', 'rgba(16, 185, 129, 0.25)'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('6px'),
  },
  gpuHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  gpuTitle: {
    fontSize: '12px',
    fontWeight: 600,
    color: '#34D399',
  },
  vramBarContainer: {
    height: '8px',
    backgroundColor: 'rgba(255, 255, 255, 0.1)',
    ...shorthands.borderRadius('4px'),
    ...shorthands.overflow('hidden'),
    position: 'relative',
    marginTop: '4px',
  },
  vramBarFill: {
    height: '100%',
    backgroundColor: '#10B981',
    transitionProperty: 'width',
    transitionDuration: '0.3s',
  },
  vramBarrierMarker: {
    position: 'absolute',
    left: '91.6%', // 5632 / 6144 ≈ 91.6%
    top: 0,
    bottom: 0,
    width: '2px',
    backgroundColor: '#F59E0B',
  },
  hungAlertCard: {
    backgroundColor: 'rgba(239, 68, 68, 0.15)',
    ...shorthands.border('1px', 'solid', 'rgba(239, 68, 68, 0.4)'),
    ...shorthands.borderRadius('8px'),
    ...shorthands.padding('10px', '12px'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('6px'),
  },
  hungAlertTitle: {
    fontSize: '12px',
    fontWeight: 700,
    color: '#F87171',
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('6px'),
  },
  hungAlertItem: {
    fontSize: '11px',
    color: '#FECACA',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  processSection: {
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('8px'),
  },
  sectionTitle: {
    fontSize: '12px',
    fontWeight: 600,
    color: '#94A3B8',
    textTransform: 'uppercase',
  },
  processList: {
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('4px'),
    maxHeight: '160px',
    ...shorthands.overflow('hidden', 'auto'),
  },
  processRow: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    ...shorthands.padding('6px', '8px'),
    backgroundColor: 'rgba(255, 255, 255, 0.03)',
    ...shorthands.borderRadius('6px'),
    fontSize: '11px',
  },
  processName: {
    color: '#F1F5F9',
    fontWeight: 500,
  },
  processStats: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    color: '#94A3B8',
  },
  footer: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    ...shorthands.padding('12px', '16px'),
    backgroundColor: 'rgba(16, 24, 34, 0.9)',
    ...shorthands.borderTop('1px', 'solid', 'rgba(255, 255, 255, 0.08)'),
  },
});

export const SystemSentinelHUD: React.FC<SystemSentinelHUDProps> = ({
  externalEvent,
  onOptimizeMemory,
  onTerminateProcess,
  onEmergencyStop,
  onClose,
}) => {
  const styles = useStyles();

  const [data, setData] = useState<SystemSentinelTelemetryPayload>({
    hardware: {
      cpu: { cpuPercent: 12.4, coreCount: 8, frequencyMhz: 3200 },
      ram: { totalMb: 16384, usedMb: 7680, availableMb: 8704, percent: 46.8 },
      disk: { totalGb: 512, usedGb: 280, freeGb: 232, percent: 54.7 },
      gpu: {
        name: 'NVIDIA GeForce RTX 3050 Laptop GPU',
        gpuUtilizationPercent: 18,
        memoryTotalMb: 6144,
        memoryUsedMb: 2450,
        memoryFreeMb: 3694,
        temperatureC: 48,
        isWithinVramLimit: true,
        localModelMaxVramMb: 5632,
      },
    },
    process_tree: {
      topCpuProcesses: [
        { pid: 1420, name: 'PhenomDesktop.exe', cpuPercent: 4.8, memoryMb: 184.2, isProtected: false },
        { pid: 2880, name: 'Code.exe', cpuPercent: 3.1, memoryMb: 420.5, isProtected: false },
        { pid: 840, name: 'explorer.exe', cpuPercent: 0.9, memoryMb: 142.0, isProtected: true },
      ],
      topMemoryProcesses: [
        { pid: 2880, name: 'Code.exe', cpuPercent: 3.1, memoryMb: 420.5, isProtected: false },
        { pid: 4890, name: 'msedge.exe', cpuPercent: 2.2, memoryMb: 380.0, isProtected: false },
        { pid: 1420, name: 'PhenomDesktop.exe', cpuPercent: 4.8, memoryMb: 184.2, isProtected: false },
      ],
      hungWindows: [],
      totalProcessCount: 284,
    },
    sentinelStatus: 'ONLINE',
  });

  useEffect(() => {
    if (externalEvent && externalEvent.payload) {
      if (externalEvent.type === 'SYSTEM_SENTINEL_TELEMETRY' || externalEvent.type === 'HARDWARE_UPDATE') {
        setData(prev => ({
          ...prev,
          ...externalEvent.payload,
        }));
      }
    }
  }, [externalEvent]);

  const cpu = data.hardware?.cpu;
  const ram = data.hardware?.ram;
  const gpu = data.hardware?.gpu;
  const procTree = data.process_tree;
  const hungWins = procTree?.hungWindows || [];

  const vramPercent = gpu && gpu.memoryTotalMb > 0
    ? Math.min(100, Math.round((gpu.memoryUsedMb / gpu.memoryTotalMb) * 100))
    : 0;

  return (
    <Card className={styles.container}>
      <div className={styles.header}>
        <div className={styles.titleRow}>
          <ShieldRegular style={{ color: '#10B981', fontSize: '20px' }} />
          <span className={styles.title}>SOVEREIGN HARDWARE SENTINEL</span>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <Badge
            color={data.sentinelStatus === 'ONLINE' ? 'success' : 'danger'}
            appearance="filled"
          >
            {data.sentinelStatus || 'ONLINE'}
          </Badge>
          {onClose && (
            <Button
              appearance="subtle"
              aria-label="Close System Sentinel"
              title="Close System Sentinel"
              icon={<DismissRegular />}
              size="small"
              onClick={onClose}
            />
          )}
        </div>
      </div>

      <div className={styles.body}>
        {/* Hardware Metrics Grid */}
        <div className={styles.metricsGrid}>
          <div className={styles.metricCard}>
            <span className={styles.metricLabel}>Host CPU</span>
            <span className={styles.metricValue}>{cpu?.cpuPercent ?? 0}%</span>
            <span className={styles.metricSubtext}>
              {cpu?.coreCount ?? 0} Cores • {cpu?.frequencyMhz ? `${Math.round(cpu.frequencyMhz)} MHz` : 'Active'}
            </span>
          </div>

          <div className={styles.metricCard}>
            <span className={styles.metricLabel}>System RAM</span>
            <span className={styles.metricValue}>{ram?.percent ?? 0}%</span>
            <span className={styles.metricSubtext}>
              {ram ? `${Math.round(ram.usedMb / 1024)}GB / ${Math.round(ram.totalMb / 1024)}GB` : 'Checking'}
            </span>
          </div>
        </div>

        {/* NVIDIA GPU & VRAM Status */}
        {gpu && (
          <div className={styles.gpuCard}>
            <div className={styles.gpuHeader}>
              <span className={styles.gpuTitle}>{gpu.name}</span>
              <Badge
                color={gpu.isWithinVramLimit ? 'success' : 'warning'}
                appearance="tint"
              >
                {gpu.isWithinVramLimit ? 'VRAM SAFE (<= 5.5GB)' : 'VRAM WARNING'}
              </Badge>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: '#94A3B8' }}>
              <span>Load: {gpu.gpuUtilizationPercent}%</span>
              <span>Temp: {gpu.temperatureC}°C</span>
              <span>Free VRAM: {Math.round(gpu.memoryFreeMb)} MB</span>
            </div>
            <div className={styles.vramBarContainer}>
              <div
                className={styles.vramBarFill}
                style={{ width: `${vramPercent}%` }}
              />
              <div
                className={styles.vramBarrierMarker}
                title="5.5 GB Local Model VRAM Limit"
              />
            </div>
          </div>
        )}

        {/* Hung Windows Alert */}
        {hungWins.length > 0 && (
          <div className={styles.hungAlertCard}>
            <div className={styles.hungAlertTitle}>
              <AlertUrgentRegular />
              <span>Unresponsive Windows Detected ({hungWins.length})</span>
            </div>
            {hungWins.map((hw, idx) => (
              <div key={idx} className={styles.hungAlertItem}>
                <span>{hw.title || hw.processName} (PID {hw.pid})</span>
                {onTerminateProcess && (
                  <Button
                    size="small"
                    appearance="subtle"
                    icon={<DeleteRegular />}
                    onClick={() => onTerminateProcess(hw.pid, hw.processName)}
                  >
                    Kill
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Active Top Resource Processes */}
        <div className={styles.processSection}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span className={styles.sectionTitle}>Top Resource Consumers</span>
            <span style={{ fontSize: '10px', color: '#64748B' }}>
              Total: {procTree?.totalProcessCount ?? 0} processes
            </span>
          </div>
          <div className={styles.processList}>
            {(procTree?.topMemoryProcesses || []).slice(0, 5).map(proc => (
              <div key={proc.pid} className={styles.processRow}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  {proc.isProtected ? (
                    <ShieldRegular style={{ color: '#10B981', fontSize: '14px' }} title="Protected System Process" />
                  ) : (
                    <DesktopRegular style={{ color: '#64748B', fontSize: '14px' }} />
                  )}
                  <span className={styles.processName}>{proc.name}</span>
                  <span style={{ color: '#64748B' }}>(PID {proc.pid})</span>
                </div>
                <div className={styles.processStats}>
                  <span>{proc.cpuPercent}% CPU</span>
                  <span>{Math.round(proc.memoryMb)} MB</span>
                  {!proc.isProtected && onTerminateProcess && (
                    <Button
                      size="small"
                      appearance="subtle"
                      aria-label={`Terminate ${proc.name}`}
                      title={`Terminate ${proc.name}`}
                      icon={<DeleteRegular />}
                      onClick={() => onTerminateProcess(proc.pid, proc.name)}
                    />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className={styles.footer}>
        <Button
          appearance="primary"
          icon={<ArrowClockwiseRegular />}
          size="small"
          onClick={onOptimizeMemory}
        >
          Optimize Working Set
        </Button>
        <Button
          appearance="secondary"
          icon={<WarningRegular style={{ color: '#EF4444' }} />}
          size="small"
          onClick={onEmergencyStop}
        >
          Guardian Kill Switch
        </Button>
      </div>
    </Card>
  );
};

export default SystemSentinelHUD;
