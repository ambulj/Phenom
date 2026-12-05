import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Divider } from '@astryxdesign/core/Divider';
import { Switch } from '@astryxdesign/core/Switch';
import { TextInput } from '@astryxdesign/core/TextInput';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Text, Heading } from '@astryxdesign/core/Text';
import { ArrowPathIcon, XMarkIcon, ChevronDownIcon, ChevronUpIcon } from '@heroicons/react/24/outline';
import { apiFetch } from '../../utils/api';

interface ApprovalsPanelProps {
  onClose: () => void;
}

/**
 * Section 9: Approvals Center — deliberately calm, flat, non-decorative ("legal document") UI.
 * Zero gradients, zero glow, zero playful animation.
 */
export const ApprovalsPanel: React.FC<ApprovalsPanelProps> = ({ onClose }) => {
  const [approvals, setApprovals] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [rememberFolder, setRememberFolder] = useState<Record<string, boolean>>({});
  const [tier3Phrase, setTier3Phrase] = useState<Record<string, string>>({});

  const fetchApprovals = async () => {
    setIsLoading(true);
    try {
      const res = await apiFetch('/api/approvals');
      if (res.ok) {
        const data = await res.json();
        setApprovals(Array.isArray(data) ? data : []);
      }
    } catch (e) {
      console.error('Failed to fetch approvals:', e);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchApprovals();
    // Section 9: Hourly reminder re-poll for pending approvals
    const interval = setInterval(fetchApprovals, 3600000);
    return () => clearInterval(interval);
  }, []);

  const tierBadge = (tier: number) => {
    if (tier >= 3) return { label: 'TIER 3 • BLOCKED / TYPED CONFIRMATION', variant: 'red' as const };
    if (tier === 2) return { label: 'TIER 2 • DESTRUCTIVE / EXTERNAL', variant: 'orange' as const };
    if (tier === 1) return { label: 'TIER 1 • REVERSIBLE CHANGE', variant: 'cyan' as const };
    return { label: 'TIER 0 • READ-ONLY', variant: 'neutral' as const };
  };

  return (
    <VStack
      gap={3}
      style={{
        height: '100%',
        zIndex: 'var(--phenom-z-approvals, 600)' as any,
        animation: 'none',
        transition: 'none',
      }}
    >
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2}>
          <Heading level={3}>Approvals Center</Heading>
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

      <Text size="sm" color="secondary">
        Safety-critical review queue. Actions remain paused until you explicitly approve or deny them.
      </Text>

      <Divider />

      <VStack gap={3} style={{ flex: 1, overflowY: 'auto' }}>
        {approvals.length === 0 ? (
          <Card padding={4}>
            <Text size="sm" color="secondary">
              No pending or remembered approvals. Tier 1–3 actions require explicit confirmation here or in the modal.
            </Text>
          </Card>
        ) : (
          approvals.map((app, idx) => {
            const id = String(app.id ?? idx);
            const tier = typeof app.tier === 'number' ? app.tier : 1;
            const badge = tierBadge(tier);
            const isExpanded = expandedId === id;
            const isTier3 = tier >= 3;

            return (
              <Card key={id} padding={4}>
                <VStack gap={2}>
                  <HStack hAlign="between" vAlign="center" gap={2}>
                    <Text weight="semibold" size="sm" style={{ fontFamily: 'monospace' }}>
                      {app.tool}
                    </Text>
                    <Badge label={badge.label} variant={badge.variant} />
                  </HStack>

                  <Text size="sm">
                    {app.summary || `Scope: ${app.folder_path || 'Desktop session'}`}
                  </Text>

                  <Button
                    label={isExpanded ? 'Hide full preview' : 'Show full preview'}
                    variant="ghost"
                    size="sm"
                    icon={<Icon icon={isExpanded ? ChevronUpIcon : ChevronDownIcon} size="sm" />}
                    onClick={() => setExpandedId(isExpanded ? null : id)}
                  />

                  {isExpanded && (
                    <Card variant="muted" padding={2}>
                      <Text size="sm" color="secondary" style={{ fontFamily: 'monospace' }}>
                        {JSON.stringify(app, null, 2)}
                      </Text>
                    </Card>
                  )}

                  {tier === 1 && (
                    <Switch
                      label="Remember for this folder (30 days)"
                      value={Boolean(rememberFolder[id])}
                      onChange={(checked) => setRememberFolder((prev) => ({ ...prev, [id]: checked }))}
                    />
                  )}

                  {isTier3 && (
                    <TextInput
                      label="Typed confirmation phrase (type CONFIRM TIER 3)"
                      placeholder="CONFIRM TIER 3"
                      value={tier3Phrase[id] || ''}
                      onChange={(val) => setTier3Phrase((prev) => ({ ...prev, [id]: val }))}
                    />
                  )}

                  {app.status === 'pending' && (
                    <HStack hAlign="end" gap={2}>
                      <Button label="Deny" variant="ghost" size="sm" onClick={fetchApprovals} />
                      <Button
                        label="Approve"
                        variant="secondary"
                        size="sm"
                        isDisabled={isTier3 && (tier3Phrase[id] || '').trim() !== 'CONFIRM TIER 3'}
                        onClick={fetchApprovals}
                      />
                    </HStack>
                  )}
                </VStack>
              </Card>
            );
          })
        )}
      </VStack>
    </VStack>
  );
};
