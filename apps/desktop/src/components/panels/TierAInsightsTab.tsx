import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { apiFetch } from '../../utils/api';

type InsightSubTab = 'privacy' | 'approvals' | 'rewind' | 'digest' | 'stats';

export const TierAInsightsTab: React.FC = () => {
  const [tab, setTab] = useState<InsightSubTab>('privacy');
  const [ledger, setLedger] = useState<{ entries: any[]; cloud_calls: number; local_calls: number }>({
    entries: [],
    cloud_calls: 0,
    local_calls: 0,
  });
  const [patterns, setPatterns] = useState<any[]>([]);
  const [rewind, setRewind] = useState<any[]>([]);
  const [trace, setTrace] = useState<any[]>([]);
  const [digest, setDigest] = useState<{ title?: string; markdown?: string }>({});
  const [reminders, setReminders] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [condInput, setCondInput] = useState('');
  const [msgInput, setMsgInput] = useState('');

  const loadData = async () => {
    try {
      const [lRes, aRes, rRes, tRes, dRes, remRes, sRes] = await Promise.allSettled([
        apiFetch('/api/insights/privacy-ledger?limit=15'),
        apiFetch('/api/insights/approval-analytics'),
        apiFetch('/api/insights/rewind?limit=15'),
        apiFetch('/api/insights/reasoning-trace?limit=10'),
        apiFetch('/api/insights/weekly-digest'),
        apiFetch('/api/insights/reminders'),
        apiFetch('/api/insights/stats'),
      ]);
      if (lRes.status === 'fulfilled' && lRes.value.ok) setLedger(await lRes.value.json());
      if (aRes.status === 'fulfilled' && aRes.value.ok) setPatterns((await aRes.value.json()).patterns || []);
      if (rRes.status === 'fulfilled' && rRes.value.ok) setRewind((await rRes.value.json()).timeline || []);
      if (tRes.status === 'fulfilled' && tRes.value.ok) setTrace((await tRes.value.json()).steps || []);
      if (dRes.status === 'fulfilled' && dRes.value.ok) setDigest(await dRes.value.json());
      if (remRes.status === 'fulfilled' && remRes.value.ok) setReminders((await remRes.value.json()).reminders || []);
      if (sRes.status === 'fulfilled' && sRes.value.ok) setStats(await sRes.value.json());
    } catch {
      // keep silent when offline
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleAddReminder = async () => {
    if (!condInput.trim() || !msgInput.trim()) return;
    try {
      const res = await apiFetch('/api/insights/reminders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          trigger_type: 'project_open',
          condition: condInput.trim(),
          message: msgInput.trim(),
        }),
      });
      if (res.ok) {
        const created = await res.json();
        setReminders((prev) => [created, ...prev]);
        setCondInput('');
        setMsgInput('');
      }
    } catch {
      // ignore
    }
  };

  return (
    <Card variant="muted" padding={3}>
      <VStack gap={3}>
        <HStack hAlign="between" vAlign="center" gap={2} wrap="wrap">
          <Text weight="semibold" size="sm">INSIGHTS & TELEMETRY (TIER A)</Text>
          <Button label="Refresh" variant="ghost" size="sm" onClick={loadData} />
        </HStack>

        <HStack gap={2} wrap="wrap">
          <Button label="Privacy Ledger" size="sm" variant={tab === 'privacy' ? 'primary' : 'ghost'} onClick={() => setTab('privacy')} />
          <Button label="Approvals" size="sm" variant={tab === 'approvals' ? 'primary' : 'ghost'} onClick={() => setTab('approvals')} />
          <Button label="Rewind & Trace" size="sm" variant={tab === 'rewind' ? 'primary' : 'ghost'} onClick={() => setTab('rewind')} />
          <Button label="Digest & Reminders" size="sm" variant={tab === 'digest' ? 'primary' : 'ghost'} onClick={() => setTab('digest')} />
          <Button label="Uptime" size="sm" variant={tab === 'stats' ? 'primary' : 'ghost'} onClick={() => setTab('stats')} />
        </HStack>

        {tab === 'privacy' && (
          <VStack gap={2}>
            <HStack gap={2}>
              <Badge label={`Local: ${ledger.local_calls}`} variant="green" />
              <Badge label={`Cloud: ${ledger.cloud_calls}`} variant="neutral" />
            </HStack>
            {ledger.entries.length === 0 ? (
              <Text size="sm" color="secondary">No router decisions logged yet.</Text>
            ) : (
              ledger.entries.slice(0, 6).map((e, i) => (
                <Card key={e.id || i} padding={2}>
                  <HStack hAlign="between" vAlign="center">
                    <Text size="sm" weight="semibold">{e.provider} ({e.model})</Text>
                    <Badge label={e.privacy_label} variant={e.target === 'cloud' ? 'neutral' : 'cyan'} />
                  </HStack>
                  <Text size="sm" color="secondary">{e.reason}</Text>
                </Card>
              ))
            )}
          </VStack>
        )}

        {tab === 'approvals' && (
          <VStack gap={2}>
            {patterns.length === 0 ? (
              <Text size="sm" color="secondary">No Tier 1 approval patterns accumulated yet.</Text>
            ) : (
              patterns.slice(0, 6).map((p, i) => (
                <Card key={p.tool || i} padding={2}>
                  <HStack hAlign="between" vAlign="center">
                    <Text size="sm" weight="semibold">{p.tool}</Text>
                    <Badge
                      label={`${Math.round((p.approval_rate || 0) * 100)}%`}
                      variant={p.suggest_remember ? 'green' : 'neutral'}
                    />
                  </HStack>
                  <Text size="sm" color="secondary">{p.suggestion_text}</Text>
                </Card>
              ))
            )}
          </VStack>
        )}

        {tab === 'rewind' && (
          <VStack gap={2}>
            <Text size="sm" weight="semibold">Recent Execution Timeline (Rewind)</Text>
            {rewind.length === 0 ? (
              <Text size="sm" color="secondary">No recent actions in timeline.</Text>
            ) : (
              rewind.slice(0, 6).map((r, i) => (
                <Card key={r.id || i} padding={2}>
                  <HStack hAlign="between" vAlign="center">
                    <Text size="sm" weight="semibold">{r.tool}</Text>
                    <Badge label={`Tier ${r.tier} • ${r.result_status}`} variant={r.result_status === 'ERROR' ? 'red' : 'neutral'} />
                  </HStack>
                </Card>
              ))
            )}
            {trace.length > 0 && (
              <>
                <Text size="sm" weight="semibold">Reasoning Trace</Text>
                {trace.slice(0, 4).map((s, i) => (
                  <Text key={s.id || i} size="sm" color="secondary">
                    [{s.stage}] {s.summary} ({Math.round((s.confidence || 0.85) * 100)}%)
                  </Text>
                ))}
              </>
            )}
          </VStack>
        )}

        {tab === 'digest' && (
          <VStack gap={2}>
            <Card padding={2}>
              <Text size="sm" weight="semibold">{digest.title || 'Weekly Digest'}</Text>
              <Text size="sm" color="secondary" style={{ whiteSpace: 'pre-wrap' }}>
                {digest.markdown || 'Digest will populate as actions are logged.'}
              </Text>
            </Card>
            <Text size="sm" weight="semibold">Conditional Reminders (Tier 1)</Text>
            <HStack gap={2} vAlign="end">
              <TextInput label="Trigger" value={condInput} onChange={setCondInput} placeholder="e.g. Phenom" />
              <TextInput label="Reminder note" value={msgInput} onChange={setMsgInput} placeholder="Note" />
              <Button label="Add" size="sm" variant="secondary" onClick={handleAddReminder} />
            </HStack>
            {reminders.map((r, i) => (
              <Card key={r.id || i} padding={2}>
                <HStack hAlign="between" vAlign="center">
                  <Text size="sm">{r.condition}: {r.message}</Text>
                  <Badge label={r.triggered ? 'Triggered' : 'Armed'} variant={r.triggered ? 'green' : 'cyan'} />
                </HStack>
              </Card>
            ))}
          </VStack>
        )}

        {tab === 'stats' && (
          <Card padding={2}>
            <VStack gap={1}>
              <Text size="sm" weight="semibold">
                Uptime: {stats ? `${Math.round(stats.uptime_seconds)}s` : '—'}
              </Text>
              <Text size="sm" color="secondary">
                Logged Actions: {stats?.total_logged_actions ?? 0} • Local: {stats?.local_routes ?? 0} • Cloud: {stats?.cloud_routes ?? 0}
              </Text>
              <Text size="sm" color="secondary">
                Armed Conditional Reminders: {stats?.pending_conditional_reminders ?? 0}
              </Text>
            </VStack>
          </Card>
        )}
      </VStack>
    </Card>
  );
};
