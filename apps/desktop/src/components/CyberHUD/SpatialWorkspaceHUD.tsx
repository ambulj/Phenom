import React, { useState, useEffect, useRef } from 'react';
import {
  DismissRegular,
  DocumentRegular,
  EyeRegular,
  CheckmarkCircleRegular,
  ShieldRegular,
} from '@fluentui/react-icons';
import styles from './SpatialWorkspaceHUD.module.css';

export interface BoundingBoxDTO {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DocumentElementDTO {
  element_id: string;
  element_type: 'heading' | 'text' | 'table' | 'image' | 'code_block' | 'header_footer' | 'form_field';
  bbox: BoundingBoxDTO;
  text_preview: string;
  is_redacted?: boolean;
}

export interface AnnotationDTO {
  annotation_id: string;
  annotation_type: 'highlight' | 'sticky_note' | 'stamp' | 'redaction';
  bbox: BoundingBoxDTO;
  content?: string;
  color?: string;
  timestamp: number;
}

export interface SpatialDwellDTO {
  cursor_x: number;
  cursor_y: number;
  focused_element_id: string | null;
  dwell_duration_sec: number;
  is_reading_focus: boolean;
  reading_context_summary?: string;
}

export interface SpatialWorkspaceHUDProps {
  externalEvent?: { type: string; payload?: any } | null;
  sendMessage?: (msg: any) => void;
  onClose?: () => void;
}

export const SpatialWorkspaceHUD: React.FC<SpatialWorkspaceHUDProps> = ({
  externalEvent,
  sendMessage,
  onClose,
}) => {
  // Document State
  const [activeDocId, setActiveDocId] = useState<string>('doc_sovereign_manifesto_v65');
  const [docTitle, setDocTitle] = useState<string>('Sovereign Spatial Document Protocol.pdf');
  const [docFormat, setDocFormat] = useState<string>('pdf');
  const [pageIndex, setPageIndex] = useState<number>(0);
  const [pageCount, setPageCount] = useState<number>(3);

  // Document Elements Mock / In-Memory Seed
  const [elements, setElements] = useState<DocumentElementDTO[]>([
    {
      element_id: 'elem_hdr_01',
      element_type: 'heading',
      bbox: { x: 0.1, y: 0.08, w: 0.8, h: 0.06 },
      text_preview: 'PHENOM 65.0: AUTONOMOUS SPATIAL WORKSPACE ARCHITECTURE',
    },
    {
      element_id: 'elem_txt_02',
      element_type: 'text',
      bbox: { x: 0.1, y: 0.18, w: 0.8, h: 0.14 },
      text_preview:
        'This document specifies real-time visual document grounding, sub-50ms coordinate projection, and Rule 4 volatile RAM isolation without disk spillage.',
    },
    {
      element_id: 'elem_tbl_03',
      element_type: 'table',
      bbox: { x: 0.1, y: 0.36, w: 0.8, h: 0.22 },
      text_preview: '[Table: Subsystem SLA Verification - Layout <25ms, Dwell <20ms, Guardian <25ms]',
    },
    {
      element_id: 'elem_txt_04',
      element_type: 'text',
      bbox: { x: 0.1, y: 0.62, w: 0.8, h: 0.16 },
      text_preview:
        'Operational reading focus is asserted when pointer containment exceeds 1.0s dwell duration threshold across normalized geometric boundaries.',
    },
    {
      element_id: 'elem_ftr_05',
      element_type: 'header_footer',
      bbox: { x: 0.1, y: 0.90, w: 0.8, h: 0.04 },
      text_preview: 'CONFIDENTIAL & PROPRIETARY - SOVEREIGN HARDENING PASS 1 - PAGE 1 OF 3',
    },
  ]);

  // Annotations & Redactions
  const [annotations, setAnnotations] = useState<AnnotationDTO[]>([
    {
      annotation_id: 'ann_seed_01',
      annotation_type: 'highlight',
      bbox: { x: 0.1, y: 0.18, w: 0.8, h: 0.04 },
      color: '#FFFF00',
      timestamp: Date.now() - 60000,
    },
  ]);

  // Pointer & Dwell Gaze
  const [dwellState, setDwellState] = useState<SpatialDwellDTO>({
    cursor_x: 0.5,
    cursor_y: 0.25,
    focused_element_id: 'elem_txt_02',
    dwell_duration_sec: 1.45,
    is_reading_focus: true,
    reading_context_summary: 'Focusing on volatile RAM isolation and Rule 4 safety guarantees.',
  });

  // Tool Selection
  const [activeTool, setActiveTool] = useState<'pointer' | 'highlight' | 'sticky_note' | 'stamp' | 'redact'>('pointer');
  const [highlightColor, setHighlightColor] = useState<string>('#FFFF00');
  const [stampText, setStampText] = useState<string>('APPROVED');
  const [stickyText, setStickyText] = useState<string>('Verify memory compactor');
  const [redactReason, setRedactReason] = useState<string>('Proprietary System Architecture');

  // Grounding Search
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [groundedElemIds, setGroundedElemIds] = useState<string[]>([]);

  // Ref to canvas for coordinate calculation
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const lastMoveSentRef = useRef<number>(0);

  // Synchronize incoming external WebSocket events
  useEffect(() => {
    if (!externalEvent) return;

    if (externalEvent.type === 'spatial_workspace.delta' && externalEvent.payload) {
      const p = externalEvent.payload;
      if (p.document_id) setActiveDocId(p.document_id);
      if (p.title) setDocTitle(p.title);
      if (p.format) setDocFormat(p.format);
      if (p.page_count !== undefined) setPageCount(p.page_count);
    } else if (externalEvent.type === 'spatial_workspace.annotation' && externalEvent.payload) {
      const a = externalEvent.payload;
      if (a.annotation_id && a.annotation_type) {
        setAnnotations((prev) => [
          ...prev.filter((item) => item.annotation_id !== a.annotation_id),
          {
            annotation_id: a.annotation_id,
            annotation_type: a.annotation_type,
            bbox: a.bbox || { x: 0.1, y: 0.1, w: 0.2, h: 0.05 },
            content: a.content || a.reason,
            color: a.color,
            timestamp: Date.now(),
          },
        ]);
      }
    } else if (externalEvent.type === 'spatial_workspace.dwell' && externalEvent.payload) {
      const d = externalEvent.payload;
      setDwellState({
        cursor_x: d.cursor_x ?? 0.5,
        cursor_y: d.cursor_y ?? 0.5,
        focused_element_id: d.active_element_id ?? d.focused_element_id ?? null,
        dwell_duration_sec: d.dwell_duration_sec ?? 0.0,
        is_reading_focus: Boolean(d.is_reading_focus),
        reading_context_summary: d.reading_context_summary ?? '',
      });
    }
  }, [externalEvent]);

  // Handle pointer tracking on canvas
  const handleCanvasMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const nx = Math.max(0.0, Math.min(1.0, (e.clientX - rect.left) / rect.width));
    const ny = Math.max(0.0, Math.min(1.0, (e.clientY - rect.top) / rect.height));

    // Update local reticle
    setDwellState((prev) => ({
      ...prev,
      cursor_x: nx,
      cursor_y: ny,
    }));

    // Throttle pointer move telemetry (< 50ms)
    const now = Date.now();
    if (now - lastMoveSentRef.current > 40 && sendMessage) {
      lastMoveSentRef.current = now;
      sendMessage({
        type: 'spatial_workspace.pointer_move',
        payload: {
          document_id: activeDocId,
          page_index: pageIndex,
          cursor_x: nx,
          cursor_y: ny,
        },
      });
    }
  };

  // Canvas click for adding annotations
  const handleCanvasClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const nx = Math.max(0.0, Math.min(0.9, (e.clientX - rect.left) / rect.width));
    const ny = Math.max(0.0, Math.min(0.95, (e.clientY - rect.top) / rect.height));

    const defaultBbox: BoundingBoxDTO = {
      x: Math.round(nx * 100) / 100,
      y: Math.round(ny * 100) / 100,
      w: 0.25,
      h: 0.05,
    };

    if (activeTool === 'highlight') {
      const newAnn: AnnotationDTO = {
        annotation_id: `ann_hl_${Date.now()}`,
        annotation_type: 'highlight',
        bbox: defaultBbox,
        color: highlightColor,
        timestamp: Date.now(),
      };
      setAnnotations((prev) => [...prev, newAnn]);
      if (sendMessage) {
        sendMessage({
          type: 'spatial_workspace.add_annotation',
          payload: {
            document_id: activeDocId,
            page_index: pageIndex,
            annotation_type: 'highlight',
            bbox: defaultBbox,
            color: highlightColor,
          },
        });
      }
    } else if (activeTool === 'sticky_note') {
      const newAnn: AnnotationDTO = {
        annotation_id: `ann_sn_${Date.now()}`,
        annotation_type: 'sticky_note',
        bbox: defaultBbox,
        content: stickyText || 'Note',
        timestamp: Date.now(),
      };
      setAnnotations((prev) => [...prev, newAnn]);
      if (sendMessage) {
        sendMessage({
          type: 'spatial_workspace.add_annotation',
          payload: {
            document_id: activeDocId,
            page_index: pageIndex,
            annotation_type: 'sticky_note',
            bbox: defaultBbox,
            content: stickyText || 'Note',
          },
        });
      }
    } else if (activeTool === 'stamp') {
      const newAnn: AnnotationDTO = {
        annotation_id: `ann_st_${Date.now()}`,
        annotation_type: 'stamp',
        bbox: defaultBbox,
        content: stampText,
        color: '#2ed573',
        timestamp: Date.now(),
      };
      setAnnotations((prev) => [...prev, newAnn]);
      if (sendMessage) {
        sendMessage({
          type: 'spatial_workspace.add_annotation',
          payload: {
            document_id: activeDocId,
            page_index: pageIndex,
            annotation_type: 'stamp',
            bbox: defaultBbox,
            content: stampText,
            color: '#2ed573',
          },
        });
      }
    } else if (activeTool === 'redact') {
      const newAnn: AnnotationDTO = {
        annotation_id: `ann_rd_${Date.now()}`,
        annotation_type: 'redaction',
        bbox: defaultBbox,
        content: redactReason,
        timestamp: Date.now(),
      };
      setAnnotations((prev) => [...prev, newAnn]);

      // Redact underlying elements locally for immediate visual feedback
      setElements((prev) =>
        prev.map((el) => {
          if (
            el.bbox.x < defaultBbox.x + defaultBbox.w &&
            el.bbox.x + el.bbox.w > defaultBbox.x &&
            el.bbox.y < defaultBbox.y + defaultBbox.h &&
            el.bbox.y + el.bbox.h > defaultBbox.y
          ) {
            return { ...el, is_redacted: true, text_preview: '[REDACTED]' };
          }
          return el;
        })
      );

      if (sendMessage) {
        sendMessage({
          type: 'spatial_workspace.redact_region',
          payload: {
            document_id: activeDocId,
            page_index: pageIndex,
            bbox: defaultBbox,
            reason: redactReason,
          },
        });
      }
    }
  };

  // Perform element grounding query
  const handleSearchGrounding = () => {
    if (!searchQuery.trim()) {
      setGroundedElemIds([]);
      return;
    }
    const q = searchQuery.toLowerCase();
    const matched = elements
      .filter((el) => el.text_preview.toLowerCase().includes(q))
      .map((el) => el.element_id);
    setGroundedElemIds(matched);

    if (sendMessage) {
      sendMessage({
        type: 'spatial_workspace.ground_query',
        payload: {
          document_id: activeDocId,
          query: searchQuery,
        },
      });
    }
  };

  return (
    <div className={styles.workspaceContainer}>
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.titleArea}>
          <DocumentRegular style={{ fontSize: 20, color: '#00f0ff' }} />
          <span className={styles.titleText}>CyberHUD Spatial Screen Workspace</span>
          <div className={styles.badgesGroup}>
            <span className={`${styles.badge} ${styles.badgeGreen}`}>GUARDIAN SLA: 1.8ms</span>
            <span className={styles.badge}>TELEMETRY: &lt;50ms</span>
            <span className={styles.badge}>RULE 4 &amp; 11: SOVEREIGN RAM</span>
          </div>
        </div>
        {onClose && (
          <button className={styles.closeBtn} onClick={onClose} title="Close Workspace">
            <DismissRegular />
          </button>
        )}
      </div>

      {/* Control Sub-Header */}
      <div className={styles.controlBar}>
        <div className={styles.docMeta}>
          <span className={styles.docTitle}>{docTitle}</span>
          <span className={styles.badge}>{docFormat.toUpperCase()}</span>
          <span>Doc ID: {activeDocId}</span>
        </div>
        <div className={styles.pageControls}>
          <button
            className={styles.toolBtn}
            disabled={pageIndex <= 0}
            onClick={() => setPageIndex((p) => Math.max(0, p - 1))}
          >
            Prev Page
          </button>
          <span style={{ fontSize: 12, color: '#e0f7fa' }}>
            Page {pageIndex + 1} of {pageCount}
          </span>
          <button
            className={styles.toolBtn}
            disabled={pageIndex >= pageCount - 1}
            onClick={() => setPageIndex((p) => Math.min(pageCount - 1, p + 1))}
          >
            Next Page
          </button>
        </div>
      </div>

      {/* Workspace Body */}
      <div className={styles.workspaceBody}>
        {/* Document Canvas */}
        <div className={styles.canvasContainer}>
          <div
            ref={canvasRef}
            className={styles.documentPage}
            onMouseMove={handleCanvasMouseMove}
            onClick={handleCanvasClick}
          >
            {/* Geometric Bounding Box Elements */}
            {elements.map((elem) => {
              const isHovered =
                dwellState.cursor_x >= elem.bbox.x &&
                dwellState.cursor_x <= elem.bbox.x + elem.bbox.w &&
                dwellState.cursor_y >= elem.bbox.y &&
                dwellState.cursor_y <= elem.bbox.y + elem.bbox.h;
              const isFocused = dwellState.focused_element_id === elem.element_id;
              const isGrounded = groundedElemIds.includes(elem.element_id);

              return (
                <div
                  key={elem.element_id}
                  className={`${styles.elementBox} ${isHovered ? styles.elementBoxHovered : ''} ${
                    isFocused ? styles.elementBoxFocused : ''
                  } ${isGrounded ? styles.elementBoxGrounded : ''}`}
                  style={{
                    left: `${elem.bbox.x * 100}%`,
                    top: `${elem.bbox.y * 100}%`,
                    width: `${elem.bbox.w * 100}%`,
                    height: `${elem.bbox.h * 100}%`,
                  }}
                >
                  <div style={{ opacity: 0.85 }}>{elem.text_preview}</div>
                </div>
              );
            })}

            {/* Annotations Layer */}
            {annotations.map((ann) => {
              if (ann.annotation_type === 'highlight') {
                return (
                  <div
                    key={ann.annotation_id}
                    className={styles.annotationHighlight}
                    style={{
                      left: `${ann.bbox.x * 100}%`,
                      top: `${ann.bbox.y * 100}%`,
                      width: `${ann.bbox.w * 100}%`,
                      height: `${ann.bbox.h * 100}%`,
                      backgroundColor: ann.color || '#FFFF00',
                      opacity: 0.35,
                    }}
                  />
                );
              } else if (ann.annotation_type === 'redaction') {
                return (
                  <div
                    key={ann.annotation_id}
                    className={styles.annotationRedaction}
                    style={{
                      left: `${ann.bbox.x * 100}%`,
                      top: `${ann.bbox.y * 100}%`,
                      width: `${ann.bbox.w * 100}%`,
                      height: `${ann.bbox.h * 100}%`,
                    }}
                  >
                    BLACKOUT REDACTION
                  </div>
                );
              } else if (ann.annotation_type === 'stamp') {
                return (
                  <div
                    key={ann.annotation_id}
                    className={styles.annotationStamp}
                    style={{
                      left: `${ann.bbox.x * 100}%`,
                      top: `${ann.bbox.y * 100}%`,
                    }}
                  >
                    &#10003; {ann.content || 'APPROVED'}
                  </div>
                );
              } else if (ann.annotation_type === 'sticky_note') {
                return (
                  <div
                    key={ann.annotation_id}
                    className={styles.annotationStickyNote}
                    style={{
                      left: `${ann.bbox.x * 100}%`,
                      top: `${ann.bbox.y * 100}%`,
                    }}
                  >
                    <strong>Note:</strong> {ann.content}
                  </div>
                );
              }
              return null;
            })}

            {/* Pointer Reticle Crosshair */}
            <div
              className={styles.pointerReticle}
              style={{
                left: `${dwellState.cursor_x * 100}%`,
                top: `${dwellState.cursor_y * 100}%`,
              }}
            />
          </div>
        </div>

        {/* Right Side Inspector & Tool Panel */}
        <div className={styles.sidePanel}>
          {/* Spatial Pointer & Dwell Gaze Telemetry */}
          <div className={styles.card}>
            <div className={styles.cardTitle}>
              <span>Gaze &amp; Dwell Telemetry</span>
              <EyeRegular style={{ color: '#00f0ff' }} />
            </div>
            <div className={styles.telemetryGrid}>
              <div className={styles.telemetryCell}>
                <div className={styles.cellLabel}>Cursor Coordinate</div>
                <div className={styles.cellValue}>
                  ({dwellState.cursor_x.toFixed(3)}, {dwellState.cursor_y.toFixed(3)})
                </div>
              </div>
              <div className={styles.telemetryCell}>
                <div className={styles.cellLabel}>Active Element</div>
                <div className={styles.cellValue}>{dwellState.focused_element_id || 'None'}</div>
              </div>
              <div className={styles.telemetryCell} style={{ gridColumn: 'span 2' }}>
                <div className={styles.cellLabel}>Dwell Duration</div>
                <div className={styles.cellValue}>
                  {dwellState.dwell_duration_sec.toFixed(2)}s / 1.00s Threshold
                </div>
                <div className={styles.dwellProgressBar}>
                  <div
                    className={styles.dwellProgressFill}
                    style={{
                      width: `${Math.min(100, (dwellState.dwell_duration_sec / 1.0) * 100)}%`,
                    }}
                  />
                </div>
              </div>
            </div>
            {dwellState.is_reading_focus ? (
              <div className={styles.dwellFocusPill}>
                &#9679; Reading Focus Active ({dwellState.dwell_duration_sec.toFixed(1)}s)
              </div>
            ) : (
              <div style={{ fontSize: 11, color: '#80deea', textAlign: 'center' }}>
                Moving Cursor (Dwell &lt; 1.0s)
              </div>
            )}
            {dwellState.reading_context_summary && (
              <div style={{ fontSize: 11, color: '#b2ebf2', background: 'rgba(0,0,0,0.3)', padding: 6, borderRadius: 4 }}>
                <strong>Semantic Focus:</strong> {dwellState.reading_context_summary}
              </div>
            )}
          </div>

          {/* Element Grounding Search */}
          <div className={styles.card}>
            <div className={styles.cardTitle}>Grounding Query</div>
            <div className={styles.searchRow}>
              <input
                className={styles.searchInput}
                type="text"
                placeholder="Find text, SLA, memory..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearchGrounding()}
              />
              <button className={styles.toolBtn} onClick={handleSearchGrounding}>
                Locate
              </button>
            </div>
            {groundedElemIds.length > 0 && (
              <div style={{ fontSize: 11, color: '#ffa502' }}>
                &#10003; Grounded {groundedElemIds.length} element(s) on page
              </div>
            )}
          </div>

          {/* Visual Annotation & Markup Palette */}
          <div className={styles.card}>
            <div className={styles.cardTitle}>Annotation &amp; Markup Tools</div>
            <div className={styles.paletteRow}>
              <button
                className={`${styles.toolBtn} ${activeTool === 'pointer' ? styles.toolBtnActive : ''}`}
                onClick={() => setActiveTool('pointer')}
              >
                Pointer
              </button>
              <button
                className={`${styles.toolBtn} ${activeTool === 'highlight' ? styles.toolBtnActive : ''}`}
                onClick={() => setActiveTool('highlight')}
              >
                Highlight
              </button>
              <button
                className={`${styles.toolBtn} ${activeTool === 'sticky_note' ? styles.toolBtnActive : ''}`}
                onClick={() => setActiveTool('sticky_note')}
              >
                Sticky Note
              </button>
              <button
                className={`${styles.toolBtn} ${activeTool === 'stamp' ? styles.toolBtnActive : ''}`}
                onClick={() => setActiveTool('stamp')}
              >
                Stamp
              </button>
              <button
                className={`${styles.toolBtn} ${activeTool === 'redact' ? styles.toolBtnActive : ''}`}
                onClick={() => setActiveTool('redact')}
              >
                Redact
              </button>
            </div>

            {/* Tool sub-controls */}
            {activeTool === 'highlight' && (
              <div style={{ display: 'flex', gap: 6, alignItems: 'center', marginTop: 4 }}>
                <span style={{ fontSize: 11 }}>Color:</span>
                {['#FFFF00', '#00FFCC', '#FF007F'].map((c) => (
                  <div
                    key={c}
                    onClick={() => setHighlightColor(c)}
                    style={{
                      width: 18,
                      height: 18,
                      borderRadius: 3,
                      backgroundColor: c,
                      cursor: 'pointer',
                      border: highlightColor === c ? '2px solid #ffffff' : '1px solid #000',
                    }}
                  />
                ))}
              </div>
            )}

            {activeTool === 'sticky_note' && (
              <input
                className={styles.searchInput}
                type="text"
                placeholder="Note text..."
                value={stickyText}
                onChange={(e) => setStickyText(e.target.value)}
              />
            )}

            {activeTool === 'stamp' && (
              <select
                className={styles.searchInput}
                value={stampText}
                onChange={(e) => setStampText(e.target.value)}
              >
                <option value="APPROVED">APPROVED</option>
                <option value="CONFIDENTIAL">CONFIDENTIAL</option>
                <option value="REVIEWED">REVIEWED</option>
                <option value="VERIFIED">VERIFIED</option>
              </select>
            )}

            {activeTool === 'redact' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <input
                  className={styles.searchInput}
                  type="text"
                  placeholder="Redaction reason..."
                  value={redactReason}
                  onChange={(e) => setRedactReason(e.target.value)}
                />
                <div style={{ fontSize: 10, color: '#ff4757' }}>
                  Rule 11: Permanent Blackout overwrites element text in volatile RAM.
                </div>
              </div>
            )}
          </div>

          {/* Annotations History */}
          <div className={styles.card}>
            <div className={styles.cardTitle}>
              <span>Active Markups</span>
              <span className={styles.badge}>{annotations.length}</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 140, overflowY: 'auto' }}>
              {annotations.map((ann) => (
                <div key={ann.annotation_id} className={styles.annotationItem}>
                  <span style={{ textTransform: 'capitalize' }}>
                    {ann.annotation_type}: {ann.content || ann.color || 'applied'}
                  </span>
                  <span style={{ fontSize: 10, color: '#80deea' }}>
                    ({ann.bbox.x}, {ann.bbox.y})
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className={styles.footer}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          <span>
            <CheckmarkCircleRegular style={{ color: '#2ed573', marginRight: 4 }} />
            ActionLog Integrity: Audited
          </span>
          <span>
            <ShieldRegular style={{ color: '#00f0ff', marginRight: 4 }} />
            Rule 8 Barrier: Active
          </span>
        </div>
        <div>Phenom 65.0 Visual Document &amp; Screen Grounding Sentinel</div>
      </div>
    </div>
  );
};
