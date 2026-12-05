import React from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { DeveloperWorkspaceState } from '../../types/workspace';

interface ActivityTimelineStripProps {
  workspaceState: DeveloperWorkspaceState | null;
  currentMode: string;
}

/**
 * Metadata-only activity strip (app, branch/window, time) — zero file contents or keystrokes.
 */
export const ActivityTimelineStrip: React.FC<ActivityTimelineStripProps> = ({
  workspaceState,
  currentMode,
}) => {
  const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

  return (
    <Card variant="muted" padding={2}>
      <VStack gap={1}>
        <HStack hAlign="between" vAlign="center">
          <Text size="sm" color="secondary">Activity Timeline (Metadata Only)</Text>
          <Badge label={timeStr} variant="neutral" />
        </HStack>
        <HStack gap={2} wrap="wrap" vAlign="center">
          <Badge label={`Mode: ${currentMode.toUpperCase()}`} variant="cyan" />
          <Badge label={`IDE: ${workspaceState?.ide_name || 'Desktop'}`} variant="neutral" />
          {workspaceState?.name && (
            <Badge
              label={workspaceState.branch ? `${workspaceState.name}:${workspaceState.branch}` : workspaceState.name}
              variant="neutral"
            />
          )}
        </HStack>
      </VStack>
    </Card>
  );
};
