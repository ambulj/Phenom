import React, { useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Divider } from '@astryxdesign/core/Divider';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Grid } from '@astryxdesign/core/Grid';
import { Text, Heading } from '@astryxdesign/core/Text';
import {
  CpuChipIcon,
  XMarkIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  ShieldCheckIcon,
} from '@heroicons/react/24/outline';
import { TierAInsightsTab } from './TierAInsightsTab';
import { TierBWorkspaceTab } from './TierBWorkspaceTab';
import { TierCControlsTab } from './TierCControlsTab';

interface DashboardPanelProps {
  onClose: () => void;
  onSendWs: (msg: any) => void;
  scheduledJobs?: any[];
  watchlistItems?: any[];
}

export const DashboardPanel: React.FC<DashboardPanelProps> = ({
  onClose,
  scheduledJobs = [],
  watchlistItems = [],
}) => {
  const [showMoreTiles, setShowMoreTiles] = useState<boolean>(false);

  return (
    <VStack gap={3} style={{ height: '100%' }}>
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2}>
          <Icon icon={CpuChipIcon} size="md" />
          <Heading level={3}>System Core Dashboard</Heading>
        </HStack>
        <Button
          label="Close Dashboard"
          variant="ghost"
          size="sm"
          isIconOnly
          icon={<Icon icon={XMarkIcon} size="sm" />}
          onClick={onClose}
        />
      </HStack>

      <Divider />

      <VStack gap={3} style={{ flex: 1, overflowY: 'auto' }}>
        <Card variant="muted" padding={4}>
          <VStack gap={3}>
            <HStack hAlign="between" vAlign="center">
              <Text weight="semibold" size="sm">HARDWARE & RUNTIME TELEMETRY</Text>
              <Badge label="ACTIVE & HEALTHY" variant="green" />
            </HStack>

            <Grid columns={2} gap={3}>
              <Card padding={3}>
                <VStack gap={1}>
                  <Text size="sm" color="secondary">Active Local Models</Text>
                  <Text weight="semibold" size="sm">phenom-jarvis:latest (8B)</Text>
                  <Text size="sm" color="secondary">Specialist: Qwen3.5-4B • Vision: Moondream</Text>
                </VStack>
              </Card>

              <Card padding={3}>
                <VStack gap={1}>
                  <Text size="sm" color="secondary">NVIDIA GPU / VRAM</Text>
                  <Text weight="semibold" size="sm">4.7 GB / 6.0 GB VRAM</Text>
                  <Text size="sm" color="secondary">CUDA Acceleration • 0.0% Paging</Text>
                </VStack>
              </Card>

              <Card padding={3}>
                <VStack gap={1}>
                  <Text size="sm" color="secondary">Host Memory (RAM)</Text>
                  <Text weight="semibold" size="sm">~210 MB Desktop • ~180 MB Backend</Text>
                  <Text size="sm" color="secondary">Whisper CPU int8 • Zero VRAM Contention</Text>
                </VStack>
              </Card>

              <Card padding={3}>
                <VStack gap={1}>
                  <Text size="sm" color="secondary">Guardian Safety Layer</Text>
                  <HStack vAlign="center" gap={1.5}>
                    <Icon icon={ShieldCheckIcon} size="sm" />
                    <Text weight="semibold" size="sm">ARMED & ENFORCING</Text>
                  </HStack>
                  <Text size="sm" color="secondary">Rule 8 Anti-Checkout • Tier 0-3 Gating</Text>
                </VStack>
              </Card>
            </Grid>
          </VStack>
        </Card>

        <Button
          label={showMoreTiles ? 'Hide Automation & Watchlist' : 'Show Automation & Watchlist'}
          variant="secondary"
          size="sm"
          icon={<Icon icon={showMoreTiles ? ChevronUpIcon : ChevronDownIcon} size="sm" />}
          onClick={() => setShowMoreTiles((prev) => !prev)}
        />

        {showMoreTiles && (
          <Grid columns={2} gap={3}>
            <Card variant="muted" padding={3}>
              <VStack gap={2}>
                <HStack hAlign="between" vAlign="center">
                  <Text weight="semibold" size="sm">Scheduled Jobs</Text>
                  <Badge label={`${scheduledJobs.length}`} variant="cyan" />
                </HStack>
                {scheduledJobs.length === 0 ? (
                  <Text size="sm" color="secondary">No active scheduled jobs.</Text>
                ) : (
                  scheduledJobs.map((job, i) => (
                    <Text key={job.id || i} size="sm">{job.name || job.id}</Text>
                  ))
                )}
              </VStack>
            </Card>

            <Card variant="muted" padding={3}>
              <VStack gap={2}>
                <HStack hAlign="between" vAlign="center">
                  <Text weight="semibold" size="sm">Watchlist</Text>
                  <Badge label={`${watchlistItems.length}`} variant="neutral" />
                </HStack>
                {watchlistItems.length === 0 ? (
                  <Text size="sm" color="secondary">No watchlist items configured.</Text>
                ) : (
                  watchlistItems.map((item, i) => (
                    <Text key={item.id || i} size="sm">{item.symbol || item.name || item.id}</Text>
                  ))
                )}
              </VStack>
            </Card>
          </Grid>
        )}

        <TierAInsightsTab />
        <TierBWorkspaceTab />
        <TierCControlsTab />
      </VStack>
    </VStack>
  );
};
