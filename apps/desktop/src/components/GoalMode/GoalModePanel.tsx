import React, { useState, useEffect, useRef } from 'react';
import { DismissRegular, StopRegular, ArrowSyncRegular } from '@fluentui/react-icons';
import styles from './GoalModePanel.module.css';
import { apiFetch } from '../../utils/api';
import { GoalHistory } from './GoalHistory';

export interface GoalStepItem {
  step_id: string;
  step_index?: number;
  sub_goal_name?: string;
  step_type: 'thought' | 'action' | 'observation' | 'status' | 'sub_goal';
  tool_name?: string;
  tool_args?: any;
  thought?: string;
  observation?: any;
  duration_ms?: number;
  timestamp?: number;
}

export interface GoalModePanelProps {
  externalEvent?: { type: string; payload?: any } | null;
  onClose: () => void;
  onCancelGoal?: (goalId: string) => void;
}

export const GoalModePanel: React.FC<GoalModePanelProps> = ({
  externalEvent,
  onClose,
  onCancelGoal
}) => {
  const [goalId, setGoalId] = useState<string>('Goal Orchestrator');
  const [status, setStatus] = useState<string>('RUNNING');
  const [steps, setSteps] = useState<GoalStepItem[]>([]);
  const [softWarning, setSoftWarning] = useState<{
    tool_name: string;
    seconds_remaining: number;
    message: string;
  } | null>(null);

  const terminalEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom as new steps arrive
  useEffect(() => {
    terminalEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [steps, softWarning]);

  // Handle incoming WebSocket events
  useEffect(() => {
    if (!externalEvent) return;
    const { type, payload } = externalEvent;

    if (type === 'goal.stream' && payload) {
      if (payload.goal_id) {
        setGoalId(payload.goal_id);
      }
      setSteps((prev) => {
        // Prevent duplicate step IDs
        if (prev.some((s) => s.step_id === payload.step_id)) {
          return prev;
        }
        return [...prev, payload];
      });
      // Clear soft warning if action/observation completed
      if (payload.step_type === 'action' || payload.step_type === 'observation') {
        setSoftWarning(null);
      }
    } else if (type === 'goal.status' && payload) {
      if (payload.goal_id) setGoalId(payload.goal_id);
      if (payload.status) setStatus(payload.status.toUpperCase());
      setSoftWarning(null);
    } else if (type === 'goal.soft_warning' && payload) {
      setSoftWarning({
        tool_name: payload.tool_name,
        seconds_remaining: payload.seconds_remaining,
        message: payload.message
      });
    }
  }, [externalEvent]);

  // Optional log recovery on reconnect
  const fetchHistory = async (targetId: string) => {
    try {
      const res = await apiFetch(`/api/goals/${targetId}/steps`);
      if (res.ok) {
        const data = await res.json();
        if (Array.isArray(data) && data.length > 0) {
          setSteps(data);
        }
      }
    } catch {
      // Non-blocking fallback
    }
  };

  const handleCancel = () => {
    if (onCancelGoal && goalId) {
      onCancelGoal(goalId);
      setStatus('CANCELLING...');
    }
  };

  return (
    <div className={styles.container}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.titleArea}>
          <div className={styles.terminalDot} />
          <span className={styles.title}>{goalId}</span>
        </div>
        <div className={styles.controls}>
          <button
            onClick={() => fetchHistory(goalId)}
            title="Refresh history from server"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              marginRight: 6
            }}
          >
            <ArrowSyncRegular fontSize={14} />
          </button>
          <button
            onClick={onClose}
            title="Close Panel"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center'
            }}
          >
            <DismissRegular fontSize={16} />
          </button>
        </div>
      </div>

      {/* Terminal Body */}
      <div className={styles.terminalBody}>
        {steps.length === 0 && !softWarning && (
          <div style={{ color: '#64748b', fontStyle: 'italic', padding: 10 }}>
            Initializing ReAct goal loop...
          </div>
        )}

        {steps.map((step, idx) => {
          const isNewSubGoal =
            step.sub_goal_name &&
            (idx === 0 || steps[idx - 1].sub_goal_name !== step.sub_goal_name);

          return (
            <React.Fragment key={step.step_id || idx}>
              {isNewSubGoal && (
                <div className={styles.subGoalDivider}>
                  === Sub-Goal: {step.sub_goal_name} ===
                </div>
              )}

              <div className={styles.logEntry}>
                {step.step_type === 'thought' && (
                  <div>
                    <span className={styles.thoughtTag}>[THOUGHT]&nbsp;</span>
                    <span className={styles.thoughtContent}>{step.thought}</span>
                  </div>
                )}

                {step.step_type === 'action' && (
                  <div>
                    <span className={styles.actionTag}>[ACTION]&nbsp;</span>
                    <span className={styles.actionTool}>{step.tool_name}</span>
                    {step.tool_args && (
                      <span className={styles.actionArgs}>
                        &nbsp;({JSON.stringify(step.tool_args)})
                      </span>
                    )}
                  </div>
                )}

                {step.step_type === 'observation' && (
                  <div>
                    <span className={styles.observationTag}>[OBSERVATION]</span>
                    {step.duration_ms !== undefined && (
                      <span style={{ fontSize: 10, color: '#64748b', marginLeft: 6 }}>
                        ({step.duration_ms.toFixed(1)}ms)
                      </span>
                    )}
                    <div className={styles.observationContent}>
                      {typeof step.observation === 'object'
                        ? JSON.stringify(step.observation, null, 2)
                        : String(step.observation)}
                    </div>
                  </div>
                )}

                {step.step_type === 'sub_goal' && (
                  <div style={{ color: '#a78bfa' }}>
                    [SUB-GOAL COMPLETE]&nbsp;{step.sub_goal_name}:&nbsp;
                    {typeof step.observation?.result === 'object'
                      ? JSON.stringify(step.observation.result)
                      : String(step.observation?.result || '')}
                  </div>
                )}
              </div>
            </React.Fragment>
          );
        })}

        {/* Soft-Warning Banner */}
        {softWarning && (
          <div className={styles.warningBox}>
            <div className={styles.warningText}>
              ⚠️ {softWarning.message}
            </div>
            <div className={styles.countdownBadge}>
              {softWarning.seconds_remaining}s
            </div>
          </div>
        )}

        <div ref={terminalEndRef} />
      </div>

      <GoalHistory />

      {/* Footer Controls */}
      <div className={styles.footer}>
        <div className={styles.statusText}>
          STATUS:&nbsp;
          <span
            style={{
              fontWeight: 700,
              color:
                status === 'COMPLETED'
                  ? '#34d399'
                  : status === 'RUNNING'
                  ? '#38bdf8'
                  : status === 'CANCELLED' || status === 'FAILED'
                  ? '#f43f5e'
                  : '#fbbf24'
            }}
          >
            {status}
          </span>
        </div>

        <button
          className={styles.cancelBtn}
          onClick={handleCancel}
          disabled={status === 'COMPLETED' || status === 'CANCELLED' || status === 'FAILED'}
        >
          <StopRegular style={{ marginRight: 4, verticalAlign: 'middle' }} />
          Cancel Goal
        </button>
      </div>
    </div>
  );
};
