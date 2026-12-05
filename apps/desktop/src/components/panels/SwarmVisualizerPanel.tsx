import React from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { Divider } from '@astryxdesign/core/Divider';
import { ProgressBar } from '@astryxdesign/core/ProgressBar';
import { StatusDot } from '@astryxdesign/core/StatusDot';
import { VStack, HStack } from '@astryxdesign/core/Stack';
import { Text, Heading } from '@astryxdesign/core/Text';
import {
  PlayIcon,
  PauseIcon,
  StopIcon,
  XMarkIcon,
  CpuChipIcon,
} from '@heroicons/react/24/outline';

export interface SwarmAgentNode {
  role: 'architect' | 'coder' | 'security_auditor' | 'web_scout';
  displayName: string;
  status: 'idle' | 'bidding' | 'executing' | 'reviewing' | 'vetoed';
  activeTask?: string;
  bidFitness?: number;
}

export interface SwarmVisualizerPanelProps {
  onClose: () => void;
  onHalt?: () => void;
  onPause?: () => void;
  onResume?: () => void;
  isPaused?: boolean;
  agents?: SwarmAgentNode[];
  quorumApproved?: boolean;
  coderSigned?: boolean;
  securitySigned?: boolean;
  vramUsedMb?: number;
  maxVramMb?: number;
  missionGoal?: string;
  elapsedSeconds?: number;
}

export const SwarmVisualizerPanel: React.FC<SwarmVisualizerPanelProps> = ({
  onClose,
  onHalt,
  onPause,
  onResume,
  isPaused = false,
  agents = [
    { role: 'architect', displayName: 'Architect', status: 'reviewing', activeTask: 'DAG Wave Decomposition', bidFitness: 0.95 },
    { role: 'coder', displayName: 'Coder', status: 'executing', activeTask: 'AST Syntax Validation', bidFitness: 0.88 },
    { role: 'security_auditor', displayName: 'Security Auditor', status: 'reviewing', activeTask: 'Path Guard Audit', bidFitness: 0.92 },
    { role: 'web_scout', displayName: 'Web Scout', status: 'idle', activeTask: 'Standby for Research', bidFitness: 0.65 },
  ],
  quorumApproved = true,
  coderSigned = true,
  securitySigned = true,
  vramUsedMb = 4850,
  maxVramMb = 6144,
  missionGoal = 'Autonomous Multi-Agent Workspace Inspection',
  elapsedSeconds = 0,
}) => {
  const statusVariant = (status: SwarmAgentNode['status']) => {
    if (status === 'executing') return 'cyan';
    if (status === 'reviewing') return 'green';
    if (status === 'vetoed') return 'red';
    if (status === 'bidding') return 'orange';
    return 'neutral';
  };

  const dotVariant = (status: SwarmAgentNode['status']) => {
    if (status === 'executing') return 'accent';
    if (status === 'reviewing') return 'success';
    if (status === 'vetoed') return 'error';
    if (status === 'bidding') return 'warning';
    return 'neutral';
  };

  const roleCue = (role: SwarmAgentNode['role']) => {
    switch (role) {
      case 'architect':
        return { tag: 'SYS-OP', prefix: 'Runtime telemetry:' };
      case 'coder':
        return { tag: 'CODE', prefix: 'Patching cleanly:' };
      case 'security_auditor':
        return { tag: 'VERIFY', prefix: 'Checking invariants:' };
      default:
        return { tag: 'RESEARCH', prefix: 'Digging through context:' };
    }
  };

  return (
    <VStack gap={3} style={{ height: '100%' }}>
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2}>
          <Icon icon={CpuChipIcon} size="md" />
          <Heading level={3}>Mission Control & Swarm Board</Heading>
          <Badge label={isPaused ? 'PAUSED' : 'ACTIVE'} variant={isPaused ? 'orange' : 'green'} />
        </HStack>

        <HStack gap={1.5} vAlign="center">
          {isPaused ? (
            <Button
              label="Resume"
              variant="secondary"
              size="sm"
              icon={<Icon icon={PlayIcon} size="sm" />}
              onClick={onResume}
            />
          ) : (
            <Button
              label="Pause"
              variant="secondary"
              size="sm"
              icon={<Icon icon={PauseIcon} size="sm" />}
              onClick={onPause}
            />
          )}
          <Button
            label="HALT"
            variant="destructive"
            size="sm"
            icon={<Icon icon={StopIcon} size="sm" />}
            onClick={onHalt}
          />
          <Button
            label="Close Swarm Visualizer"
            variant="ghost"
            size="sm"
            isIconOnly
            icon={<Icon icon={XMarkIcon} size="sm" />}
            onClick={onClose}
          />
        </HStack>
      </HStack>

      <Divider />

      <Card variant="muted" padding={3}>
        <VStack gap={2}>
          <HStack hAlign="between" vAlign="center">
            <Text size="sm" color="secondary">Active Goal</Text>
            <Text size="sm" weight="semibold">{missionGoal}</Text>
          </HStack>
          <ProgressBar
            label={`VRAM Budget (${vramUsedMb} MB / ${maxVramMb} MB)`}
            value={vramUsedMb}
            max={maxVramMb}
            hasValueLabel
          />
          <HStack gap={2} wrap="wrap">
            <Badge label={quorumApproved ? 'Quorum Approved' : 'Quorum Pending'} variant={quorumApproved ? 'green' : 'orange'} />
            <Badge label={coderSigned ? 'Coder Signed' : 'Coder Unsigned'} variant={coderSigned ? 'cyan' : 'neutral'} />
            <Badge label={securitySigned ? 'Security Signed' : 'Security Unsigned'} variant={securitySigned ? 'green' : 'red'} />
            <Badge label={`${elapsedSeconds}s elapsed`} variant="neutral" />
          </HStack>
        </VStack>
      </Card>

      <VStack gap={2} style={{ flex: 1, overflowY: 'auto' }}>
        {agents.map((agent) => {
          const cue = roleCue(agent.role);
          return (
            <Card key={agent.role} variant="muted" padding={3}>
              <HStack hAlign="between" vAlign="center" gap={2}>
                <VStack gap={1}>
                  <HStack vAlign="center" gap={2}>
                    <StatusDot variant={dotVariant(agent.status)} label={agent.status} />
                    <Text weight="semibold" size="sm">{agent.displayName}</Text>
                    <Badge label={cue.tag} variant="cyan" />
                  </HStack>
                  {agent.activeTask && (
                    <Text size="sm" color="secondary">{cue.prefix} {agent.activeTask}</Text>
                  )}
                </VStack>
                <HStack gap={2} vAlign="center">
                  {typeof agent.bidFitness === 'number' && (
                    <Badge label={`Fit ${(agent.bidFitness * 100).toFixed(0)}%`} variant="neutral" />
                  )}
                  <Badge label={agent.status.toUpperCase()} variant={statusVariant(agent.status)} />
                </HStack>
              </HStack>
            </Card>
          );
        })}
      </VStack>
    </VStack>
  );
};
