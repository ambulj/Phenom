import React, { useEffect, useState } from 'react';
import { Badge } from '@fluentui/react-components';
import { apiFetch } from '../../utils/api';

interface SentinelVitals {
  cpu_percent: number;
  ram_used_mb: number;
  ram_total_mb: number;
  vram_used_mb: number;
  vram_total_mb: number;
  ollama_online: boolean;
  voicestudio_online: boolean;
  telegram_configured: boolean;
  guardian_halted: boolean;
}

export const SystemSentinelStrip: React.FC = () => {
  const [vitals, setVitals] = useState<SentinelVitals | null>(null);

  useEffect(() => {
    let active = true;
    const poll = () => {
      apiFetch('/api/system/sentinel-strip')
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => {
          if (active && data && typeof data.ram_total_mb === 'number') {
            setVitals(data);
          }
        })
        .catch(() => {});
    };
    poll();
    const timer = setInterval(poll, 5000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <div
      data-testid="system-sentinel-strip"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: 8,
        padding: '4px 14px',
        fontSize: 11,
        background: 'rgba(10, 14, 24, 0.85)',
        borderBottom: '1px solid rgba(56, 189, 248, 0.14)',
        color: '#94a3b8',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <span>CPU: <strong style={{ color: '#e2e8f0' }}>{vitals ? `${vitals.cpu_percent}%` : '--'}</strong></span>
        <span>
          RAM:{' '}
          <strong style={{ color: '#e2e8f0' }}>
            {vitals ? `${vitals.ram_used_mb}/${vitals.ram_total_mb} MB` : '--'}
          </strong>
        </span>
        <span>
          VRAM:{' '}
          <strong style={{ color: '#38bdf8' }}>
            {vitals && vitals.vram_total_mb > 0 ? `${vitals.vram_used_mb}/${vitals.vram_total_mb} MB` : 'N/A'}
          </strong>
        </span>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        <Badge size="small" appearance="tint" color={vitals?.ollama_online ? 'success' : 'warning'}>
          Ollama {vitals?.ollama_online ? 'ON' : 'OFF'}
        </Badge>
        <Badge size="small" appearance="tint" color={vitals?.voicestudio_online ? 'success' : 'subtle'}>
          VoiceStudio {vitals?.voicestudio_online ? 'ON' : 'OFF'}
        </Badge>
        <Badge size="small" appearance="tint" color={vitals?.telegram_configured ? 'brand' : 'subtle'}>
          Telegram {vitals?.telegram_configured ? 'READY' : 'UNSET'}
        </Badge>
      </div>
    </div>
  );
};
