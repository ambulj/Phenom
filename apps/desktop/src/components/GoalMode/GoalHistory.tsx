import React, { useState, useEffect } from 'react';
import { ArrowSyncRegular, ChevronDownRegular, ChevronRightRegular } from '@fluentui/react-icons';
import { apiFetch } from '../../utils/api';

export interface PastGoalRecord {
  id: string;
  goal_text: string;
  status: string;
  model_used?: string;
  started_at: number;
  completed_at?: number;
  duration_ms?: number;
}

export interface PastGoalStep {
  id: string;
  goal_id: string;
  sub_goal_name?: string;
  step_type: string;
  tool_name?: string;
  tool_args?: any;
  result?: any;
  timestamp: number;
}

export const GoalHistory: React.FC = () => {
  const [goals, setGoals] = useState<PastGoalRecord[]>([]);
  const [expandedGoalId, setExpandedGoalId] = useState<string | null>(null);
  const [stepsMap, setStepsMap] = useState<Record<string, PastGoalStep[]>>({});
  const [loading, setLoading] = useState<boolean>(false);

  const fetchGoals = async () => {
    setLoading(true);
    try {
      const res = await apiFetch('/api/goals?limit=25');
      if (res.ok) {
        const data = await res.json();
        setGoals(data || []);
      }
    } catch {
      // Ignored
    } finally {
      setLoading(false);
    }
  };

  const toggleExpand = async (goalId: string) => {
    if (expandedGoalId === goalId) {
      setExpandedGoalId(null);
      return;
    }
    setExpandedGoalId(goalId);
    if (!stepsMap[goalId]) {
      try {
        const res = await apiFetch(`/api/goals/${goalId}/steps`);
        if (res.ok) {
          const stepData = await res.json();
          setStepsMap(prev => ({ ...prev, [goalId]: stepData || [] }));
        }
      } catch {
        // Ignored
      }
    }
  };

  useEffect(() => {
    fetchGoals();
  }, []);

  return (
    <div style={{ padding: '12px', borderTop: '1px solid #1a2333', background: '#0a0d14' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
        <span style={{ fontSize: '11px', fontWeight: 600, color: '#88a0c0', textTransform: 'uppercase', letterSpacing: '1px' }}>
          Prior Goals Memory ({goals.length})
        </span>
        <button
          onClick={fetchGoals}
          style={{ background: 'transparent', border: 'none', color: '#5b82a6', cursor: 'pointer', padding: '2px 4px' }}
          title="Refresh History"
        >
          <ArrowSyncRegular style={{ fontSize: '14px', animation: loading ? 'spin 1s linear infinite' : 'none' }} />
        </button>
      </div>

      <div style={{ maxHeight: '200px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '6px' }}>
        {goals.length === 0 ? (
          <div style={{ fontSize: '11px', color: '#4a5d78', fontStyle: 'italic', padding: '6px 0' }}>
            No prior goal records stored in memory.
          </div>
        ) : (
          goals.map(g => {
            const isExpanded = expandedGoalId === g.id;
            const steps = stepsMap[g.id] || [];
            const isDone = g.status.toLowerCase() === 'completed';
            const isFailed = ['failed', 'stuck'].includes(g.status.toLowerCase());

            return (
              <div
                key={g.id}
                style={{
                  border: '1px solid #162030',
                  borderRadius: '4px',
                  background: '#0d131d',
                  padding: '6px 8px',
                  fontSize: '11px',
                  fontFamily: 'monospace'
                }}
              >
                <div
                  onClick={() => toggleExpand(g.id)}
                  style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', cursor: 'pointer' }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', overflow: 'hidden' }}>
                    {isExpanded ? <ChevronDownRegular style={{ fontSize: '12px' }} /> : <ChevronRightRegular style={{ fontSize: '12px' }} />}
                    <span style={{ color: '#e6edf3', fontWeight: 500, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '200px' }}>
                      {g.goal_text}
                    </span>
                  </div>
                  <span
                    style={{
                      fontSize: '9px',
                      padding: '2px 6px',
                      borderRadius: '3px',
                      textTransform: 'uppercase',
                      background: isDone ? '#0e3a24' : isFailed ? '#401318' : '#222d3d',
                      color: isDone ? '#4ade80' : isFailed ? '#f87171' : '#94a3b8'
                    }}
                  >
                    {g.status}
                  </span>
                </div>

                {isExpanded && (
                  <div style={{ marginTop: '8px', paddingTop: '6px', borderTop: '1px solid #162030', fontSize: '10px' }}>
                    <div style={{ color: '#64748b', marginBottom: '4px' }}>
                      ID: {g.id} | Model: {g.model_used || 'unknown'} | Duration: {g.duration_ms ? `${Math.round(g.duration_ms)}ms` : 'N/A'}
                    </div>
                    {steps.length === 0 ? (
                      <div style={{ color: '#475569', fontStyle: 'italic' }}>No steps recorded.</div>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '3px' }}>
                        {steps.map((st, i) => (
                          <div key={st.id || i} style={{ color: '#94a3b8' }}>
                            <span style={{ color: '#38bdf8' }}>[{st.step_type}]</span> {st.tool_name ? `${st.tool_name}()` : ''} {st.sub_goal_name ? `(${st.sub_goal_name})` : ''}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
