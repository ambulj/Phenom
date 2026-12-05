import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { apiFetch } from '../../utils/api';

type TierBTab = 'graph' | 'dev' | 'ops' | 'citations';

export const TierBWorkspaceTab: React.FC = () => {
  const [tab, setTab] = useState<TierBTab>('graph');
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  const [pastQuery, setPastQuery] = useState('');
  const [pastHits, setPastHits] = useState<any[]>([]);
  const [deps, setDeps] = useState<{ total: number; unpinned_count: number }>({ total: 0, unpinned_count: 0 });
  const [digest, setDigest] = useState<{ highlights: string[]; event_count: number }>({ highlights: [], event_count: 0 });
  const [commute, setCommute] = useState<{ leave_by?: string; status?: string; note?: string }>({});
  const [citTitle, setCitTitle] = useState('');
  const [citAuthor, setCitAuthor] = useState('');
  const [citOut, setCitOut] = useState('');

  const loadAll = async () => {
    const [gRes, pRes, dRes, wRes, cRes] = await Promise.allSettled([
      apiFetch('/api/tier-b/graph'),
      apiFetch(`/api/tier-b/past-self?q=${encodeURIComponent(pastQuery)}&limit=5`),
      apiFetch('/api/tier-b/deps-health'),
      apiFetch('/api/tier-b/while-you-were-out'),
      apiFetch('/api/tier-b/commute'),
    ]);
    if (gRes.status === 'fulfilled' && gRes.value.ok) setGraph(await gRes.value.json());
    if (pRes.status === 'fulfilled' && pRes.value.ok) setPastHits((await pRes.value.json()).hits || []);
    if (dRes.status === 'fulfilled' && dRes.value.ok) setDeps(await dRes.value.json());
    if (wRes.status === 'fulfilled' && wRes.value.ok) setDigest(await wRes.value.json());
    if (cRes.status === 'fulfilled' && cRes.value.ok) setCommute(await cRes.value.json());
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCitation = async () => {
    if (!citTitle.trim() || !citAuthor.trim()) return;
    const res = await apiFetch('/api/tier-b/citations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: citTitle.trim(), author: citAuthor.trim(), year: 2026 }),
    });
    if (res.ok) {
      const json = await res.json();
      setCitOut(json.apa || json.bibtex || '');
    }
  };

  return (
    <Card variant="muted" padding={3}>
      <VStack gap={3}>
        <HStack hAlign="between" vAlign="center" gap={2} wrap="wrap">
          <Text weight="semibold" size="sm">WORKSPACE OPS & KNOWLEDGE (TIER B)</Text>
          <Button label="Refresh" variant="ghost" size="sm" onClick={loadAll} />
        </HStack>

        <HStack gap={2} wrap="wrap">
          <Button label="Graph & Past Self" size="sm" variant={tab === 'graph' ? 'primary' : 'ghost'} onClick={() => setTab('graph')} />
          <Button label="Dev & Deps" size="sm" variant={tab === 'dev' ? 'primary' : 'ghost'} onClick={() => setTab('dev')} />
          <Button label="Daily Ops" size="sm" variant={tab === 'ops' ? 'primary' : 'ghost'} onClick={() => setTab('ops')} />
          <Button label="Citations" size="sm" variant={tab === 'citations' ? 'primary' : 'ghost'} onClick={() => setTab('citations')} />
        </HStack>

        {tab === 'graph' && (
          <VStack gap={2}>
            <HStack gap={2}>
              <Badge label={`Nodes: ${graph.nodes.length}`} variant="cyan" />
              <Badge label={`Edges: ${graph.edges.length}`} variant="neutral" />
            </HStack>
            <HStack gap={2} vAlign="end">
              <TextInput label="Ask My Past Self" value={pastQuery} onChange={setPastQuery} placeholder="Search past decisions..." />
              <Button label="Search" size="sm" variant="secondary" onClick={loadAll} />
            </HStack>
            {pastHits.slice(0, 4).map((h, i) => (
              <Card key={h.id || i} padding={2}>
                <Text size="sm" weight="semibold">{h.summary}</Text>
              </Card>
            ))}
          </VStack>
        )}

        {tab === 'dev' && (
          <Card padding={2}>
            <VStack gap={1}>
              <Text size="sm" weight="semibold">Dependency Health Scan</Text>
              <Text size="sm" color="secondary">
                Total scanned: {deps.total} • Unpinned: {deps.unpinned_count}
              </Text>
            </VStack>
          </Card>
        )}

        {tab === 'ops' && (
          <VStack gap={2}>
            <Card padding={2}>
              <Text size="sm" weight="semibold">Commute Nudge: {commute.leave_by || 'On time'}</Text>
              <Text size="sm" color="secondary">{commute.note || 'Ready'}</Text>
            </Card>
            <Card padding={2}>
              <Text size="sm" weight="semibold">While You Were Out ({digest.event_count} events)</Text>
              {digest.highlights.slice(0, 3).map((hl, i) => (
                <Text key={i} size="sm" color="secondary">• {hl}</Text>
              ))}
            </Card>
          </VStack>
        )}

        {tab === 'citations' && (
          <VStack gap={2}>
            <HStack gap={2} vAlign="end">
              <TextInput label="Title" value={citTitle} onChange={setCitTitle} placeholder="Paper title" />
              <TextInput label="Author" value={citAuthor} onChange={setCitAuthor} placeholder="Author name" />
              <Button label="Format" size="sm" variant="secondary" onClick={handleCitation} />
            </HStack>
            {citOut && (
              <Card padding={2}>
                <Text size="sm">{citOut}</Text>
              </Card>
            )}
          </VStack>
        )}
      </VStack>
    </Card>
  );
};
