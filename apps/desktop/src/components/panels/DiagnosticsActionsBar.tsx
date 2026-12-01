import React from 'react';
import { Button } from '@fluentui/react-components';
import { WrenchRegular } from '@fluentui/react-icons';
import { apiFetch } from '../../utils/api';

interface DiagnosticsActionsBarProps {
  diagnosticsRunning: boolean;
  onRunDiagnostics: () => void;
  onSetResult: (data: any) => void;
  onSetStatusMessage: (msg: string) => void;
}

export const DiagnosticsActionsBar: React.FC<DiagnosticsActionsBarProps> = ({
  diagnosticsRunning,
  onRunDiagnostics,
  onSetResult,
  onSetStatusMessage,
}) => {
  return (
    <>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <Button
          appearance="primary"
          size="small"
          icon={<WrenchRegular />}
          disabled={diagnosticsRunning}
          onClick={onRunDiagnostics}
        >
          {diagnosticsRunning ? 'Running Subsystem Diagnostics...' : 'Execute Comprehensive Diagnostics'}
        </Button>
        <Button
          appearance="secondary"
          size="small"
          onClick={async () => {
            try {
              const res = await apiFetch('/api/system/diagnostics/export', { method: 'POST' });
              onSetResult(await res.json());
            } catch {
              onSetStatusMessage('Diagnostics export failed — ensure backend is running.');
            }
          }}
        >
          Export Redacted Zip
        </Button>
        <Button
          appearance="secondary"
          size="small"
          onClick={async () => {
            try {
              const res = await apiFetch('/api/system/hardware-benchmark');
              onSetResult(await res.json());
            } catch {
              onSetStatusMessage('Hardware benchmark failed.');
            }
          }}
        >
          RTX 3050 Benchmark
        </Button>
        <Button
          appearance="secondary"
          size="small"
          onClick={async () => {
            try {
              const res = await apiFetch('/api/system/security-health');
              onSetResult(await res.json());
            } catch {
              onSetStatusMessage('Security health check failed.');
            }
          }}
        >
          Security Health
        </Button>
      </div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>
        {(['coding_mode', 'study_mode', 'focus_mode'] as const).map((pid) => (
          <Button
            key={pid}
            appearance="subtle"
            size="small"
            onClick={async () => {
              try {
                const res = await apiFetch(`/api/productivity/workspace-profile?profile_id=${pid}`, { method: 'POST' });
                onSetResult(await res.json());
              } catch {
                onSetStatusMessage(`Failed to activate ${pid}`);
              }
            }}
          >
            {pid.replace('_', ' ')}
          </Button>
        ))}
        <Button
          appearance="subtle"
          size="small"
          onClick={async () => {
            try {
              const res = await apiFetch('/api/productivity/generate-doc', {
                method: 'POST',
                body: JSON.stringify({
                  fmt: 'pdf',
                  filename: 'phenom_status_summary',
                  title: 'Phenom Status Summary',
                  sections: ['Generated from Settings -> Diagnostics'],
                }),
              });
              onSetResult(await res.json());
            } catch {
              onSetStatusMessage('PDF generation failed.');
            }
          }}
        >
          Generate Status PDF
        </Button>
      </div>
    </>
  );
};
