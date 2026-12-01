import React, { useState, useEffect } from 'react';
import {
  Card,
  Button,
  Badge,
  makeStyles,
  shorthands,
} from '@fluentui/react-components';
import {
  DismissRegular,
  ShieldRegular,
  ArrowResetRegular,
  BranchRegular,
  CheckmarkRegular,
} from '@fluentui/react-icons';

export interface AgentNode {
  agentId: string;
  role: 'ARCHITECT' | 'CODER' | 'REVIEWER' | 'TESTER';
  status: 'PENDING' | 'AUCTIONING' | 'ASSIGNED' | 'IN_PROGRESS' | 'COMPLETED' | 'FAILED';
  modelName: string;
  vramMb: number;
}

export interface EphemeralWorktree {
  enclaveId: string;
  branchName: string;
  worktreePath: string;
  isSandboxed: boolean;
}

export interface SwarmRefactorTelemetryPayload {
  activeAgents: AgentNode[];
  worktrees: EphemeralWorktree[];
  allocatedVramMb: number;
  totalVramBudgetMb: number;
  activeProposal?: {
    proposalId: string;
    title: string;
    status: 'DRAFT' | 'DEBATING' | 'CONSENSUS_REACHED' | 'REJECTED' | 'DEADLOCKED' | 'ESCALATED_TO_OPERATOR';
    approvalRatio: number;
    consensusThreshold: number;
    diffSnippet: string;
    mutations: Array<{ mutationType: string; targetNode: string; details: string }>;
  };
  isGuardianHalted: boolean;
}

export interface SwarmRefactorHUDProps {
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  sendMessage?: (msg: any) => void;
  onClose?: () => void;
}

const useStyles = makeStyles({
  container: {
    position: 'fixed',
    bottom: '24px',
    left: '24px',
    width: '580px',
    backgroundColor: 'rgba(10, 14, 23, 0.95)',
    backdropFilter: 'blur(20px)',
    border: '1px solid rgba(0, 229, 255, 0.35)',
    boxShadow: '0 12px 40px rgba(0, 0, 0, 0.75), 0 0 20px rgba(0, 229, 255, 0.2)',
    ...shorthands.borderRadius('12px'),
    ...shorthands.padding('16px'),
    color: '#e0f7fa',
    fontFamily: '"Segoe UI", system-ui, sans-serif',
    zIndex: 9999,
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '12px',
    borderBottom: '1px solid rgba(0, 229, 255, 0.15)',
    paddingBottom: '8px',
  },
  title: {
    fontSize: '15px',
    fontWeight: 600,
    color: '#00e5ff',
    display: 'flex',
    alignItems: 'center',
    ...shorthands.gap('8px'),
    letterSpacing: '0.5px',
  },
  section: {
    marginBottom: '12px',
  },
  sectionTitle: {
    fontSize: '11px',
    textTransform: 'uppercase',
    color: 'rgba(255, 255, 255, 0.6)',
    letterSpacing: '1px',
    marginBottom: '6px',
  },
  meterTrack: {
    width: '100%',
    height: '8px',
    backgroundColor: 'rgba(255, 255, 255, 0.08)',
    ...shorthands.borderRadius('4px'),
    overflow: 'hidden',
    position: 'relative',
    marginTop: '4px',
  },
  meterFill: {
    height: '100%',
    transitionDuration: '300ms',
    transitionProperty: 'width, background-color',
  },
  nodesRow: {
    display: 'grid',
    gridTemplateColumns: 'repeat(4, 1fr)',
    ...shorthands.gap('8px'),
  },
  nodeCard: {
    backgroundColor: 'rgba(255, 255, 255, 0.03)',
    border: '1px solid rgba(255, 255, 255, 0.08)',
    ...shorthands.borderRadius('6px'),
    ...shorthands.padding('8px'),
    display: 'flex',
    flexDirection: 'column',
    ...shorthands.gap('4px'),
  },
  nodeHeader: {
    fontSize: '10px',
    fontWeight: 600,
    color: '#80deea',
  },
  nodeDetail: {
    fontSize: '9px',
    color: 'rgba(255, 255, 255, 0.7)',
  },
  diffCard: {
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    border: '1px solid rgba(0, 229, 255, 0.2)',
    ...shorthands.borderRadius('6px'),
    ...shorthands.padding('8px'),
    fontFamily: '"Cascadia Code", Consolas, monospace',
    fontSize: '10px',
    maxHeight: '120px',
    overflowY: 'auto',
    whiteSpace: 'pre-wrap',
  },
  controlsRow: {
    display: 'flex',
    ...shorthands.gap('8px'),
    marginTop: '12px',
    borderTop: '1px solid rgba(0, 229, 255, 0.15)',
    paddingTop: '10px',
  },
});

export const SwarmRefactorHUD: React.FC<SwarmRefactorHUDProps> = ({
  externalEvent,
  sendMessage,
  onClose,
}) => {
  const styles = useStyles();

  // Telemetry State
  const [telemetry, setTelemetry] = useState<SwarmRefactorTelemetryPayload>({
    activeAgents: [
      { agentId: 'agent_arch', role: 'ARCHITECT', status: 'IN_PROGRESS', modelName: 'phenom-jarvis:8b', vramMb: 1024 },
      { agentId: 'agent_coder', role: 'CODER', status: 'ASSIGNED', modelName: 'phenom-jarvis:8b', vramMb: 2048 },
      { agentId: 'agent_rev', role: 'REVIEWER', status: 'PENDING', modelName: 'phenom-jarvis:8b', vramMb: 1024 },
      { agentId: 'agent_test', role: 'TESTER', status: 'PENDING', modelName: 'phenom-jarvis:8b', vramMb: 1024 },
    ],
    worktrees: [
      { enclaveId: 'enc_active', branchName: 'phenom-swarm/refactor-models', worktreePath: '.phenom_worktrees/enc_active', isSandboxed: true }
    ],
    allocatedVramMb: 3072,
    totalVramBudgetMb: 5632,
    activeProposal: {
      proposalId: 'prop_current',
      title: 'Prune Dead Imports & Inject Types',
      status: 'DEBATING',
      approvalRatio: 0.625,
      consensusThreshold: 0.67,
      diffSnippet: '- import math\n+ from typing import List, Dict\n+ def calculate(x: int) -> float:',
      mutations: [
        { mutationType: 'PRUNED_IMPORT', targetNode: 'math', details: 'Unused import removed' },
        { mutationType: 'INJECTED_ANNOTATION', targetNode: 'calculate', details: 'x: int -> float' },
      ],
    },
    isGuardianHalted: false,
  });

  // Listen for WebSocket Telemetry Events
  useEffect(() => {
    if (externalEvent?.type === 'SWARM_REFACTOR_TELEMETRY' && externalEvent.payload) {
      setTelemetry((prev) => ({
        ...prev,
        ...externalEvent.payload,
      }));
    }
  }, [externalEvent]);

  const vramPercent = Math.min(100, Math.round((telemetry.allocatedVramMb / telemetry.totalVramBudgetMb) * 100));
  const vramColor = vramPercent > 80 ? '#ff5252' : vramPercent > 60 ? '#ffd700' : '#00e5ff';

  const approvalPercent = Math.round((telemetry.activeProposal?.approvalRatio || 0) * 100);
  const consensusReached = approvalPercent >= 67;

  // 1-Click Interactive Operator Actions (SWARM-05.2)
  const handleOperatorApprove = () => {
    if (sendMessage && telemetry.activeProposal) {
      sendMessage({
        type: 'TOOL_INVOKE',
        name: 'operator_resolve_quorum',
        args: {
          proposal_id: telemetry.activeProposal.proposalId,
          approve: true,
          reason: 'Interactive operator CyberHUD 1-click merge approval.',
        },
      });
    }
    setTelemetry((prev) => ({
      ...prev,
      activeProposal: prev.activeProposal ? {
        ...prev.activeProposal,
        status: 'CONSENSUS_REACHED',
        approvalRatio: 1.0,
      } : undefined,
    }));
  };

  const handleOperatorVeto = () => {
    if (sendMessage && telemetry.activeProposal) {
      sendMessage({
        type: 'TOOL_INVOKE',
        name: 'operator_resolve_quorum',
        args: {
          proposal_id: telemetry.activeProposal.proposalId,
          approve: false,
          reason: 'Interactive operator CyberHUD 1-click veto override.',
        },
      });
    }
    setTelemetry((prev) => ({
      ...prev,
      activeProposal: prev.activeProposal ? {
        ...prev.activeProposal,
        status: 'REJECTED',
        approvalRatio: 0.0,
      } : undefined,
    }));
  };

  const handleRollback = () => {
    if (sendMessage && telemetry.worktrees.length > 0) {
      sendMessage({
        type: 'TOOL_INVOKE',
        name: 'rollback_worktree_enclave',
        args: {
          enclave_id: telemetry.worktrees[0].enclaveId,
        },
      });
    }
  };

  const handleGuardianHalt = () => {
    if (sendMessage) {
      sendMessage({
        type: 'GUARDIAN_HALT',
        reason: 'Operator emergency killswitch triggered from Swarm Refactor HUD.',
      });
    }
    setTelemetry((prev) => ({
      ...prev,
      isGuardianHalted: true,
      allocatedVramMb: 0,
    }));
  };

  return (
    <Card className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.title}>
          <BranchRegular />
          <span>SWARM REFACING CO-PILOT</span>
          <Badge
            appearance="filled"
            color={telemetry.isGuardianHalted ? 'danger' : 'brand'}
            size="small"
          >
            {telemetry.isGuardianHalted ? 'HALTED' : 'ACTIVE MESH'}
          </Badge>
        </div>
        <Button
          appearance="subtle"
          aria-label="Close Swarm Co-Pilot"
          title="Close Swarm Co-Pilot"
          icon={<DismissRegular />}
          size="small"
          onClick={onClose}
        />
      </div>

      {/* VRAM Hardware Budget Meter (SWARM-02.1) */}
      <div className={styles.section}>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '10px' }}>
          <span className={styles.sectionTitle}>RTX 3050 VRAM Budget (5.5 GB Ceiling)</span>
          <span style={{ color: vramColor, fontWeight: 600 }}>
            {telemetry.allocatedVramMb} / {telemetry.totalVramBudgetMb} MB ({vramPercent}%)
          </span>
        </div>
        <div className={styles.meterTrack}>
          <div
            className={styles.meterFill}
            style={{ width: `${vramPercent}%`, backgroundColor: vramColor }}
          />
        </div>
      </div>

      {/* Multi-Agent Topology Nodes (SWARM-05.1) */}
      <div className={styles.section}>
        <div className={styles.sectionTitle}>Specialist Subagent Roster</div>
        <div className={styles.nodesRow}>
          {telemetry.activeAgents.map((agent) => (
            <div key={agent.agentId} className={styles.nodeCard}>
              <div className={styles.nodeHeader}>{agent.role}</div>
              <div className={styles.nodeDetail}>
                <Badge
                  size="extra-small"
                  color={
                    agent.status === 'IN_PROGRESS' ? 'informative' :
                    agent.status === 'ASSIGNED' ? 'brand' :
                    agent.status === 'COMPLETED' ? 'success' : 'subtle'
                  }
                >
                  {agent.status}
                </Badge>
              </div>
              <div className={styles.nodeDetail}>{agent.vramMb} MB</div>
            </div>
          ))}
        </div>
      </div>

      {/* Active Proposal & Consensus Quorum (SWARM-02.2 & SWARM-05.1) */}
      {telemetry.activeProposal && (
        <div className={styles.section}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '4px' }}>
            <span className={styles.sectionTitle}>Refactor Proposal: {telemetry.activeProposal.title}</span>
            <Badge
              size="small"
              color={consensusReached ? 'success' : telemetry.activeProposal.status === 'DEADLOCKED' ? 'danger' : 'warning'}
            >
              {telemetry.activeProposal.status}
            </Badge>
          </div>

          {/* Voting progress against 67% threshold */}
          <div style={{ fontSize: '9px', marginBottom: '2px', display: 'flex', justifyContent: 'space-between' }}>
            <span>Consensus Approval: {approvalPercent}%</span>
            <span>Target Threshold: 67%</span>
          </div>
          <div className={styles.meterTrack}>
            <div
              className={styles.meterFill}
              style={{
                width: `${approvalPercent}%`,
                backgroundColor: consensusReached ? '#00e676' : '#ffd700',
              }}
            />
          </div>

          {/* AST Diff Preview (SWARM-05.2) */}
          <div style={{ marginTop: '8px' }}>
            <div className={styles.sectionTitle}>AST Semantic Diff Preview</div>
            <div className={styles.diffCard}>
              {telemetry.activeProposal.diffSnippet.split('\n').map((line, idx) => (
                <div
                  key={idx}
                  style={{
                    color: line.startsWith('+') ? '#69f0ae' : line.startsWith('-') ? '#ff5252' : '#e0e0e0',
                  }}
                >
                  {line}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Interactive 1-Click Operator Takeover Controls (SWARM-05.2) */}
      <div className={styles.controlsRow}>
        <Button
          appearance="primary"
          icon={<CheckmarkRegular />}
          size="small"
          onClick={handleOperatorApprove}
        >
          Merge & Apply
        </Button>
        <Button
          appearance="secondary"
          icon={<DismissRegular />}
          size="small"
          onClick={handleOperatorVeto}
        >
          Veto Proposal
        </Button>
        <Button
          appearance="subtle"
          icon={<ArrowResetRegular />}
          size="small"
          onClick={handleRollback}
        >
          Rollback Worktree
        </Button>
        <Button
          appearance="subtle"
          icon={<ShieldRegular />}
          size="small"
          style={{ color: '#ff5252' }}
          onClick={handleGuardianHalt}
        >
          Guardian Stop
        </Button>
      </div>
    </Card>
  );
};
