import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Badge, Button } from '@fluentui/react-components';
import { DismissRegular, BranchForkRegular, CubeRegular, CheckmarkCircleFilled } from '@fluentui/react-icons';

export interface GoalDAGNode {
  node_id: string;
  title: string;
  tool_name: string;
  tier: number;
  status: 'pending' | 'ready' | 'running' | 'completed' | 'failed' | 'skipped' | 'halted' | string;
  depends_on: string[];
  arguments?: Record<string, unknown>;
  result_preview?: string | null;
  error?: string | null;
}

export interface GoalDAGData {
  mission_id: string;
  goal: string;
  progress_pct: number;
  completed_count: number;
  total_count: number;
  halted?: boolean;
  nodes: GoalDAGNode[];
  edges: Array<{ source: string; target: string }>;
}

interface GoalDAGVisualizer3DProps {
  dag: GoalDAGData | null;
  isHalted?: boolean;
  gamingModeActive?: boolean;
  onClose: () => void;
}

const STATUS_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  pending: { bg: 'rgba(245, 158, 11, 0.16)', border: '#f59e0b', text: '#fcd34d' },
  ready: { bg: 'rgba(56, 189, 248, 0.16)', border: '#38bdf8', text: '#7dd3fc' },
  running: { bg: 'rgba(6, 182, 212, 0.24)', border: '#22d3ee', text: '#67e8f9' },
  completed: { bg: 'rgba(16, 185, 129, 0.18)', border: '#10b981', text: '#6ee7b7' },
  failed: { bg: 'rgba(239, 68, 68, 0.22)', border: '#ef4444', text: '#fca5a5' },
  halted: { bg: 'rgba(239, 68, 68, 0.22)', border: '#ef4444', text: '#fca5a5' },
  skipped: { bg: 'rgba(148, 163, 184, 0.16)', border: '#94a3b8', text: '#cbd5e1' },
};

const DEMO_DAG: GoalDAGData = {
  mission_id: 'preview-66-02',
  goal: 'Awaiting active Mission DAG — live ReAct steps stream here automatically.',
  progress_pct: 50,
  completed_count: 1,
  total_count: 2,
  nodes: [
    { node_id: 'n1', title: 'Ground Context & Safety Tiers', tool_name: 'safety_audit', tier: 0, status: 'completed', depends_on: [] },
    { node_id: 'n2', title: 'Execute Verified Plan', tool_name: 'orchestrator_step', tier: 1, status: 'running', depends_on: ['n1'] },
  ],
  edges: [{ source: 'n1', target: 'n2' }],
};

export const GoalDAGVisualizer3D: React.FC<GoalDAGVisualizer3DProps> = ({
  dag,
  isHalted = false,
  gamingModeActive = false,
  onClose,
}) => {
  const activeDag = dag || DEMO_DAG;
  const [layoutMode, setLayoutMode] = useState<'tree' | 'force3d'>('tree');
  const [selectedNode, setSelectedNode] = useState<GoalDAGNode | null>(activeDag.nodes[0] || null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Compute topological depth layers for Hierarchical Tree layout
  const layeredNodes = useMemo(() => {
    const depthMap: Record<string, number> = {};
    const getDepth = (id: string, visited = new Set<string>()): number => {
      if (depthMap[id] !== undefined) return depthMap[id];
      if (visited.has(id)) return 0;
      visited.add(id);
      const node = activeDag.nodes.find((n) => n.node_id === id);
      if (!node || node.depends_on.length === 0) {
        depthMap[id] = 0;
        return 0;
      }
      const d = 1 + Math.max(...node.depends_on.map((dep) => getDepth(dep, visited)));
      depthMap[id] = d;
      return d;
    };
    activeDag.nodes.forEach((n) => getDepth(n.node_id));

    const layerBuckets: Record<number, GoalDAGNode[]> = {};
    activeDag.nodes.forEach((n) => {
      const d = depthMap[n.node_id] || 0;
      if (!layerBuckets[d]) layerBuckets[d] = [];
      layerBuckets[d].push(n);
    });

    const positions: Record<string, { x: number; y: number }> = {};
    Object.entries(layerBuckets).forEach(([layerStr, nodes]) => {
      const layer = Number(layerStr);
      const y = 60 + layer * 108;
      const stepX = 640 / (nodes.length + 1);
      nodes.forEach((n, idx) => {
        positions[n.node_id] = { x: stepX * (idx + 1), y };
      });
    });
    return positions;
  }, [activeDag]);

  // Lightweight 3D Force-Directed projection on 2D Canvas (< 5 MB VRAM, auto-freezes when halted/gaming)
  useEffect(() => {
    if (layoutMode !== 'force3d') return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId = 0;
    let angle = 0;
    const count = activeDag.nodes.length || 1;
    const pts = activeDag.nodes.map((n, i) => {
      const theta = (i / count) * Math.PI * 2;
      return {
        node: n,
        x: Math.cos(theta) * 140,
        y: ((i % 3) - 1) * 55,
        z: Math.sin(theta) * 140,
      };
    });

    const render = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const cx = canvas.width / 2;
      const cy = canvas.height / 2;
      const cosA = Math.cos(angle);
      const sinA = Math.sin(angle);

      const projected: Record<string, { sx: number; sy: number; scale: number }> = {};
      pts.forEach((p) => {
        const rx = p.x * cosA - p.z * sinA;
        const rz = p.x * sinA + p.z * cosA;
        const scale = 320 / (320 + rz + 120);
        projected[p.node.node_id] = { sx: cx + rx * scale, sy: cy + p.y * scale, scale };
      });

      // Draw edges
      activeDag.edges.forEach((e) => {
        const a = projected[e.source];
        const b = projected[e.target];
        if (!a || !b) return;
        ctx.strokeStyle = isHalted ? 'rgba(239, 68, 68, 0.5)' : 'rgba(56, 189, 248, 0.55)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(a.sx, a.sy);
        ctx.lineTo(b.sx, b.sy);
        ctx.stroke();
      });

      // Draw nodes
      pts.forEach((p) => {
        const proj = projected[p.node.node_id];
        if (!proj) return;
        const style = STATUS_COLORS[p.node.status] || STATUS_COLORS.pending;
        const r = Math.max(12, 18 * proj.scale);
        ctx.fillStyle = isHalted ? '#ef4444' : style.border;
        ctx.beginPath();
        ctx.arc(proj.sx, proj.sy, r, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#f8fafc';
        ctx.font = '11px Segoe UI, sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(p.node.title.slice(0, 22), proj.sx, proj.sy + r + 14);
      });

      if (!isHalted && !gamingModeActive) {
        angle += 0.008;
        animId = requestAnimationFrame(render);
      }
    };

    render();
    return () => cancelAnimationFrame(animId);
  }, [layoutMode, activeDag, isHalted, gamingModeActive]);

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9200,
        background: 'rgba(7, 11, 20, 0.88)',
        backdropFilter: 'blur(18px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 16,
      }}
    >
      <div
        style={{
          width: 'min(960px, 100%)',
          maxHeight: '88vh',
          background: 'rgba(15, 23, 42, 0.96)',
          border: '1px solid rgba(56, 189, 248, 0.3)',
          borderRadius: 14,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
          color: '#f8fafc',
        }}
      >
        {/* Header */}
        <div
          style={{
            padding: '14px 18px',
            borderBottom: '1px solid rgba(255,255,255,0.08)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <BranchForkRegular style={{ fontSize: 18, color: '#38bdf8' }} />
            <div>
              <div style={{ fontSize: 14, fontWeight: 700 }}>Visual Goal DAG (Phase 66-02)</div>
              <div style={{ fontSize: 11, color: '#94a3b8' }}>{activeDag.goal}</div>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Badge appearance="tint" color={isHalted ? 'danger' : 'brand'}>
              {isHalted ? 'HALTED' : `${activeDag.completed_count}/${activeDag.total_count} (${activeDag.progress_pct}%)`}
            </Badge>
            <Button
              size="small"
              appearance={layoutMode === 'tree' ? 'primary' : 'subtle'}
              icon={<BranchForkRegular />}
              onClick={() => setLayoutMode('tree')}
            >
              Tree
            </Button>
            <Button
              size="small"
              appearance={layoutMode === 'force3d' ? 'primary' : 'subtle'}
              icon={<CubeRegular />}
              onClick={() => setLayoutMode('force3d')}
            >
              3D Force
            </Button>
            <Button size="small" appearance="subtle" icon={<DismissRegular />} onClick={onClose} aria-label="Close Goal DAG" />
          </div>
        </div>

        {/* Body: Graph + Node Inspector */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 290px', minHeight: 360, overflow: 'auto' }}>
          <div style={{ position: 'relative', padding: 12, borderRight: '1px solid rgba(255,255,255,0.08)' }}>
            {layoutMode === 'tree' ? (
              <svg width="100%" viewBox="0 0 640 360" style={{ minHeight: 320 }}>
                {activeDag.edges.map((e) => {
                  const a = layeredNodes[e.source];
                  const b = layeredNodes[e.target];
                  if (!a || !b) return null;
                  return (
                    <line
                      key={`${e.source}-${e.target}`}
                      x1={a.x}
                      y1={a.y}
                      x2={b.x}
                      y2={b.y}
                      stroke={isHalted ? '#ef4444' : '#38bdf8'}
                      strokeWidth={2}
                      strokeDasharray="6 4"
                    />
                  );
                })}
                {activeDag.nodes.map((n) => {
                  const pos = layeredNodes[n.node_id] || { x: 320, y: 60 };
                  const st = STATUS_COLORS[n.status] || STATUS_COLORS.pending;
                  const isSel = selectedNode?.node_id === n.node_id;
                  return (
                    <g key={n.node_id} onClick={() => setSelectedNode(n)} style={{ cursor: 'pointer' }}>
                      <rect
                        x={pos.x - 105}
                        y={pos.y - 26}
                        width={210}
                        height={52}
                        rx={8}
                        fill={st.bg}
                        stroke={isSel ? '#ffffff' : st.border}
                        strokeWidth={isSel ? 2.5 : 1.5}
                      />
                      <text x={pos.x} y={pos.y - 4} fill="#f8fafc" fontSize={12} fontWeight={600} textAnchor="middle">
                        {n.title.slice(0, 26)}
                      </text>
                      <text x={pos.x} y={pos.y + 14} fill={st.text} fontSize={10} textAnchor="middle">
                        {`${n.status.toUpperCase()} • Tier ${n.tier} • ${n.tool_name}`}
                      </text>
                    </g>
                  );
                })}
              </svg>
            ) : (
              <canvas ref={canvasRef} width={640} height={360} style={{ width: '100%', height: 340 }} />
            )}
          </div>

          {/* Node Inspection Drawer */}
          <div style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 10, fontSize: 12 }}>
            <div style={{ fontWeight: 700, color: '#38bdf8', display: 'flex', alignItems: 'center', gap: 6 }}>
              <CheckmarkCircleFilled />
              <span>Node Inspector</span>
            </div>
            {selectedNode ? (
              <>
                <div><strong>Title:</strong> {selectedNode.title}</div>
                <div><strong>ID:</strong> <code>{selectedNode.node_id}</code></div>
                <div><strong>Tool:</strong> <code>{selectedNode.tool_name}</code></div>
                <div><strong>Status:</strong> {selectedNode.status} (Tier {selectedNode.tier})</div>
                <div><strong>Depends on:</strong> {selectedNode.depends_on.length ? selectedNode.depends_on.join(', ') : 'None'}</div>
                {selectedNode.result_preview && (
                  <div style={{ background: 'rgba(16,185,129,0.1)', padding: 8, borderRadius: 6, fontSize: 11 }}>
                    <strong>Result:</strong> {selectedNode.result_preview}
                  </div>
                )}
                {selectedNode.error && (
                  <div style={{ background: 'rgba(239,68,68,0.15)', padding: 8, borderRadius: 6, fontSize: 11, color: '#fca5a5' }}>
                    <strong>Error:</strong> {selectedNode.error}
                  </div>
                )}
              </>
            ) : (
              <div style={{ color: '#94a3b8' }}>Click any node in the graph to inspect its tool call and output.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
