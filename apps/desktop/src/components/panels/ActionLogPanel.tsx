import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Divider } from '@astryxdesign/core/Divider';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Text, Heading } from '@astryxdesign/core/Text';
import { ArrowPathIcon, XMarkIcon } from '@heroicons/react/24/outline';
import { LogEntryPayload } from '../../types/protocol';
import { apiFetch } from '../../utils/api';

interface ActionLogPanelProps {
  onClose: () => void;
}

export const ActionLogPanel: React.FC<ActionLogPanelProps> = ({ onClose }) => {
  const [logs, setLogs] = useState<LogEntryPayload[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [tierFilter, setTierFilter] = useState<'all' | '0' | '1' | '2+'>('all');

  const fetchLogs = async () => {
    setIsLoading(true);
    try {
      const res = await apiFetch('/api/logs');
      if (res.ok) {
        const data = await res.json();
        setLogs(data);
      }
    } catch (e) {
      console.error('Failed to fetch logs:', e);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, []);

  const filteredLogs = logs.filter((log) => {
    if (tierFilter === 'all') return true;
    if (tierFilter === '0') return log.tier === 0;
    if (tierFilter === '1') return log.tier === 1;
    return log.tier >= 2;
  });

  return (
    <VStack gap={3} style={{ height: '100%' }}>
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2}>
          <Heading level={3}>Security Action Log</Heading>
          <Badge label={`${filteredLogs.length}`} variant="neutral" />
          <Button
            label="Refresh Action Log"
            variant="ghost"
            size="sm"
            isIconOnly
            icon={<Icon icon={ArrowPathIcon} size="sm" />}
            onClick={fetchLogs}
            isDisabled={isLoading}
          />
        </HStack>
        <Button
          label="Close Action Log"
          variant="ghost"
          size="sm"
          isIconOnly
          icon={<Icon icon={XMarkIcon} size="sm" />}
          onClick={onClose}
        />
      </HStack>

      <HStack gap={1} wrap="wrap">
        {(['all', '0', '1', '2+'] as const).map((tier) => (
          <Button
            key={tier}
            label={tier === 'all' ? 'All Tiers' : `Tier ${tier}`}
            variant={tierFilter === tier ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => setTierFilter(tier)}
          />
        ))}
      </HStack>

      <Divider />

      <VStack gap={2} style={{ flex: 1, overflowY: 'auto' }}>
        {filteredLogs.length === 0 ? (
          <Text size="sm" color="secondary">
            No actions logged for this filter yet.
          </Text>
        ) : (
          filteredLogs.map((log, idx) => (
            <Card key={log.log_id || `log-${idx}-${log.timestamp || ''}`} variant="muted" padding={3}>
              <VStack gap={1.5}>
                <HStack hAlign="between" vAlign="center" gap={2}>
                  <Text weight="semibold" size="sm" style={{ fontFamily: 'monospace' }}>
                    {log.tool}
                  </Text>
                  <HStack gap={1}>
                    <Badge
                      label={`Tier ${log.tier}`}
                      variant={log.tier === 0 ? 'cyan' : log.tier === 1 ? 'orange' : 'red'}
                    />
                    <Badge
                      label={log.result_status}
                      variant={log.result_status === 'SUCCESS' || log.result_status === 'ROUTED' ? 'green' : 'red'}
                    />
                  </HStack>
                </HStack>
                <Text size="sm" color="secondary">
                  Decision: {log.decision} | Source: {log.source}
                </Text>
                {log.arguments_redacted && (
                  <Text size="sm" color="secondary" style={{ fontFamily: 'monospace', overflowX: 'auto' }}>
                    {log.arguments_redacted}
                  </Text>
                )}
              </VStack>
            </Card>
          ))
        )}
      </VStack>
    </VStack>
  );
};
