import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Divider } from '@astryxdesign/core/Divider';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Text, Heading } from '@astryxdesign/core/Text';
import { ArrowPathIcon, XMarkIcon } from '@heroicons/react/24/outline';
import { apiFetch } from '../../utils/api';

interface ApprovalsPanelProps {
  onClose: () => void;
}

export const ApprovalsPanel: React.FC<ApprovalsPanelProps> = ({ onClose }) => {
  const [approvals, setApprovals] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  const fetchApprovals = async () => {
    setIsLoading(true);
    try {
      const res = await apiFetch('/api/approvals');
      if (res.ok) {
        const data = await res.json();
        setApprovals(data);
      }
    } catch (e) {
      console.error('Failed to fetch approvals:', e);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchApprovals();
  }, []);

  return (
    <VStack gap={3} style={{ height: '100%' }}>
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2}>
          <Heading level={3}>Remembered Approvals</Heading>
          <Badge label={`${approvals.length}`} variant="neutral" />
          <Button
            label="Refresh Approvals"
            variant="ghost"
            size="sm"
            isIconOnly
            icon={<Icon icon={ArrowPathIcon} size="sm" />}
            onClick={fetchApprovals}
            isDisabled={isLoading}
          />
        </HStack>
        <Button
          label="Close Approvals"
          variant="ghost"
          size="sm"
          isIconOnly
          icon={<Icon icon={XMarkIcon} size="sm" />}
          onClick={onClose}
        />
      </HStack>

      <Divider />

      <VStack gap={2} style={{ flex: 1, overflowY: 'auto' }}>
        {approvals.length === 0 ? (
          <Text size="sm" color="secondary">
            No remembered approvals. Tier 1 actions will ask for confirmation unless saved for a folder.
          </Text>
        ) : (
          approvals.map((app) => (
            <Card key={app.id} variant="muted" padding={3}>
              <HStack hAlign="between" vAlign="center" gap={2}>
                <VStack gap={1}>
                  <Text weight="semibold" size="sm" style={{ fontFamily: 'monospace' }}>
                    {app.tool}
                  </Text>
                  <Text size="sm" color="secondary">
                    {app.folder_path}
                  </Text>
                </VStack>
                <Badge label="Folder Scoped" variant="cyan" />
              </HStack>
            </Card>
          ))
        )}
      </VStack>
    </VStack>
  );
};
