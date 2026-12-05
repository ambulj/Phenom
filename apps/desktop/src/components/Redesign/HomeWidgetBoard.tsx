import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Grid } from '@astryxdesign/core/Grid';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text, Heading } from '@astryxdesign/core/Text';
import { apiFetch } from '../../utils/api';

interface WidgetData {
  weather?: string;
  next_event?: string;
  news_headlines?: string[];
  watchlist?: Array<{ symbol: string; price?: string; change?: string }>;
  todos?: string[];
  greeting?: string;
  season_note?: string;
  follow_ups?: Array<{ id: string; suggestion: string }>;
}

export const HomeWidgetBoard: React.FC = () => {
  const [data, setData] = useState<WidgetData>({});

  useEffect(() => {
    let mounted = true;
    Promise.allSettled([
      apiFetch('/api/ui/widgets'),
      apiFetch('/api/briefing/morning'),
      apiFetch('/api/insights/greeting'),
      apiFetch('/api/insights/follow-ups?limit=3'),
    ]).then(async ([wRes, bRes, gRes, fRes]) => {
      if (!mounted) return;
      const next: WidgetData = {};
      if (wRes.status === 'fulfilled' && wRes.value.ok) {
        try {
          const wJson = await wRes.value.json();
          if (wJson?.weather) next.weather = String(wJson.weather);
          if (Array.isArray(wJson?.todos)) next.todos = wJson.todos.slice(0, 4);
          if (Array.isArray(wJson?.watchlist)) next.watchlist = wJson.watchlist.slice(0, 4);
        } catch {
          // ignore
        }
      }
      if (bRes.status === 'fulfilled' && bRes.value.ok) {
        try {
          const bJson = await bRes.value.json();
          if (bJson?.next_event) next.next_event = String(bJson.next_event);
          if (Array.isArray(bJson?.news)) next.news_headlines = bJson.news.slice(0, 3);
        } catch {
          // ignore
        }
      }
      if (gRes.status === 'fulfilled' && gRes.value.ok) {
        try {
          const gJson = await gRes.value.json();
          if (gJson?.greeting) next.greeting = String(gJson.greeting);
          if (gJson?.season_note) next.season_note = String(gJson.season_note);
        } catch {
          // ignore
        }
      }
      if (fRes.status === 'fulfilled' && fRes.value.ok) {
        try {
          const fJson = await fRes.value.json();
          if (Array.isArray(fJson?.nudges)) next.follow_ups = fJson.nudges;
        } catch {
          // ignore
        }
      }
      setData(next);
    });
    return () => {
      mounted = false;
    };
  }, []);

  return (
    <Card variant="muted" padding={3}>
      <VStack gap={2}>
        <HStack hAlign="between" vAlign="center">
          <VStack gap={1}>
            <Heading level={4}>{data.greeting || 'Home Command Board'}</Heading>
            {data.season_note && <Text size="sm" color="secondary">{data.season_note}</Text>}
          </VStack>
          <Badge label="Informational Only" variant="neutral" />
        </HStack>

        <Grid columns={2} gap={2}>
          <Card padding={2}>
            <VStack gap={1}>
              <Text size="sm" color="secondary">Weather & Calendar</Text>
              <Text size="sm" weight="semibold">{data.weather || 'Local telemetry ready'}</Text>
              <Text size="sm" color="secondary">{data.next_event || 'No upcoming calendar events'}</Text>
            </VStack>
          </Card>

          <Card padding={2}>
            <VStack gap={1}>
              <Text size="sm" color="secondary">Tech News Ticker</Text>
              {data.news_headlines && data.news_headlines.length > 0 ? (
                data.news_headlines.map((h, i) => (
                  <Text key={i} size="sm" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    • {h}
                  </Text>
                ))
              ) : (
                <Text size="sm" color="secondary">Feeds configured in config.toml [news]</Text>
              )}
            </VStack>
          </Card>

          <Card padding={2}>
            <VStack gap={1}>
              <Text size="sm" color="secondary">Finance Watchlist (Rule 5: Info Only)</Text>
              {data.watchlist && data.watchlist.length > 0 ? (
                data.watchlist.map((item, i) => (
                  <Text key={i} size="sm">{item.symbol}: {item.price || '—'} ({item.change || '0%'})</Text>
                ))
              ) : (
                <Text size="sm" color="secondary">No symbols pinned in watchlist</Text>
              )}
            </VStack>
          </Card>

          <Card padding={2}>
            <VStack gap={1}>
              <Text size="sm" color="secondary">Today&apos;s Focus & Follow-ups</Text>
              {data.follow_ups && data.follow_ups.length > 0 ? (
                data.follow_ups.map((f, i) => <Text key={f.id || i} size="sm">• {f.suggestion}</Text>)
              ) : data.todos && data.todos.length > 0 ? (
                data.todos.map((t, i) => <Text key={i} size="sm">• {t}</Text>)
              ) : (
                <Text size="sm" color="secondary">Zero-state: ready for your next prompt</Text>
              )}
            </VStack>
          </Card>
        </Grid>
      </VStack>
    </Card>
  );
};
