import React, { useState } from 'react';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Switch } from '@astryxdesign/core/Switch';
import { CodeBlock } from '@astryxdesign/core/CodeBlock';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import {
  ShieldExclamationIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  CheckIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline';
import { ConfirmRequestPayload } from '../types/protocol';

interface ConfirmationModalProps {
  request: ConfirmRequestPayload | null;
  onRespond: (decision: 'approved' | 'denied', rememberChoice: boolean) => void;
}

export const ConfirmationModal: React.FC<ConfirmationModalProps> = ({ request, onRespond }) => {
  const [remember, setRemember] = useState(false);
  const [showDetails, setShowDetails] = useState(false);

  if (!request) return null;

  const isTier1 = request.tier === 1;
  const isTier2 = request.tier === 2;
  const isTier3 = request.tier === 3;

  const rawArgs = request.args || {};
  const target =
    rawArgs.target ||
    rawArgs.path ||
    rawArgs.dest ||
    rawArgs.src ||
    rawArgs.url ||
    rawArgs.app_name ||
    rawArgs.filename ||
    request.tool;

  let itemCount = 1;
  if (Array.isArray(rawArgs.files)) itemCount = rawArgs.files.length;
  else if (Array.isArray(rawArgs.items)) itemCount = rawArgs.items.length;
  else if (Array.isArray(rawArgs.file_paths)) itemCount = rawArgs.file_paths.length;
  else if (typeof rawArgs.wordlist_size === 'number') itemCount = rawArgs.wordlist_size;

  const getTierLabel = () => {
    if (isTier3) return 'TIER 3 • BLOCKED / SYSTEM RESTRICTED';
    if (isTier2) return 'TIER 2 • DESTRUCTIVE / EXTERNAL';
    if (isTier1) return 'TIER 1 • REVERSIBLE CHANGE';
    return `TIER ${request.tier} • READ-ONLY`;
  };

  const getTierVariant = (): 'red' | 'orange' | 'cyan' | 'green' => {
    if (isTier3) return 'red';
    if (isTier2) return 'orange';
    if (isTier1) return 'cyan';
    return 'green';
  };

  return (
    <Dialog
      isOpen={true}
      onOpenChange={(open) => {
        if (!open) onRespond('denied', false);
      }}
      purpose="required"
      width={560}
      padding={5}
    >
      <VStack gap={4}>
        <DialogHeader
          title="Security Confirmation Required"
          subtitle={request.tool}
          startContent={<ShieldExclamationIcon width={20} height={20} />}
          endContent={<Badge label={getTierLabel()} variant={getTierVariant()} />}
        />

        <Card variant="muted" padding={3}>
          <VStack gap={2}>
            <HStack hAlign="between" vAlign="center">
              <Text size="sm" color="secondary">Target</Text>
              <Text size="sm" weight="semibold">{String(target)}</Text>
            </HStack>
            <HStack hAlign="between" vAlign="center">
              <Text size="sm" color="secondary">Scope</Text>
              <Badge label={`${itemCount} item${itemCount === 1 ? '' : 's'}`} variant="neutral" />
            </HStack>
            {request.preview && (
              <VStack gap={1}>
                <Text size="sm" color="secondary">Action Preview</Text>
                <Text size="sm">{request.preview}</Text>
              </VStack>
            )}
          </VStack>
        </Card>

        <Button
          label={showDetails ? 'Hide Raw Arguments' : 'Show Raw Arguments'}
          variant="ghost"
          size="sm"
          icon={<Icon icon={showDetails ? ChevronUpIcon : ChevronDownIcon} size="sm" />}
          onClick={() => setShowDetails((prev) => !prev)}
        />

        {showDetails && (
          <CodeBlock code={JSON.stringify(rawArgs, null, 2)} language="json" />
        )}

        {request.can_remember && (
          <Switch
            label="Remember this approval for this folder"
            value={remember}
            onChange={setRemember}
          />
        )}

        <HStack hAlign="end" gap={2}>
          <Button
            label="Deny"
            variant="destructive"
            icon={<Icon icon={XMarkIcon} size="sm" />}
            onClick={() => onRespond('denied', false)}
          />
          {!isTier3 && (
            <Button
              label="Approve"
              variant="primary"
              icon={<Icon icon={CheckIcon} size="sm" />}
              onClick={() => onRespond('approved', remember)}
            />
          )}
        </HStack>
      </VStack>
    </Dialog>
  );
};
