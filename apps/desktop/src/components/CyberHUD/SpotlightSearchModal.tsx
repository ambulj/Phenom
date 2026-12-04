import React, { useState, useEffect, useRef } from 'react';
import {
  Card,
  Input,
  Button,
  Badge,
  TabList,
  Tab,
  makeStyles,
  shorthands,
} from '@fluentui/react-components';
import {
  SearchRegular,
  DismissRegular,
  DocumentRegular,
  CodeRegular,
  NoteRegular,
  ImageRegular,
  SettingsRegular,
  FolderOpenRegular,
  CopyRegular,
  ShieldRegular,
  WrenchRegular,
  CheckmarkCircleRegular,
} from '@fluentui/react-icons';
import { apiFetch } from '../../utils/api';

export interface SearchResultItemPayload {
  doc_id: string;
  path: string;
  title: string;
  doc_type: 'CODE' | 'NOTE' | 'DOCUMENT' | 'CONFIG' | 'PHOTO' | 'TOOL' | 'UNKNOWN';
  score: number;
  tier?: number;
  bm25_rank?: number | null;
  vector_rank?: number | null;
  snippet: string;
  match_highlights: string[];
  metadata?: Record<string, any>;
}

export interface SearchTelemetryPayload {
  query?: string;
  total_results?: number;
  results?: SearchResultItemPayload[];
  execution_time_ms?: number;
  intent_explanation?: string;
}

export interface SpotlightSearchModalProps {
  isOpen: boolean;
  onClose: () => void;
  externalEvent?: {
    type: string;
    payload?: any;
  } | null;
  sendMessage?: (msg: any) => void;
}

const useStyles = makeStyles({
  backdrop: {
    position: 'fixed',
    top: 0,
    left: 0,
    width: '100vw',
    height: '100vh',
    backgroundColor: 'rgba(0, 0, 0, 0.65)',
    backdropFilter: 'blur(6px)',
    display: 'flex',
    alignItems: 'flex-start',
    justifyContent: 'center',
    paddingTop: '80px',
    zIndex: 10000,
  },
  modalCard: {
    width: '880px',
    maxHeight: '620px',
    backgroundColor: 'rgba(20, 22, 28, 0.95)',
    ...shorthands.border('1px', 'solid', 'rgba(0, 212, 255, 0.35)'),
    ...shorthands.borderRadius('12px'),
    boxShadow: '0 16px 40px rgba(0, 0, 0, 0.8), 0 0 20px rgba(0, 212, 255, 0.2)',
    display: 'flex',
    flexDirection: 'column',
    overflow: 'hidden',
    color: '#e2e8f0',
  },
  headerRow: {
    display: 'flex',
    alignItems: 'center',
    ...shorthands.padding('16px', '20px'),
    borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
    gap: '12px',
  },
  searchInput: {
    flexGrow: 1,
    backgroundColor: 'rgba(30, 35, 45, 0.8)',
    ...shorthands.border('1px', 'solid', 'rgba(0, 212, 255, 0.3)'),
    ...shorthands.borderRadius('8px'),
    color: '#ffffff',
    fontSize: '15px',
  },
  tabsRow: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    ...shorthands.padding('6px', '20px'),
    borderBottom: '1px solid rgba(255, 255, 255, 0.06)',
    backgroundColor: 'rgba(15, 17, 22, 0.6)',
  },
  bodyLayout: {
    display: 'flex',
    flexDirection: 'row',
    height: '460px',
    overflow: 'hidden',
  },
  resultsColumn: {
    width: '50%',
    borderRight: '1px solid rgba(255, 255, 255, 0.08)',
    overflowY: 'auto',
    ...shorthands.padding('8px'),
    display: 'flex',
    flexDirection: 'column',
    gap: '6px',
  },
  resultRow: {
    display: 'flex',
    alignItems: 'flex-start',
    ...shorthands.padding('10px', '12px'),
    ...shorthands.borderRadius('8px'),
    cursor: 'pointer',
    backgroundColor: 'rgba(255, 255, 255, 0.03)',
    ...shorthands.border('1px', 'solid', 'transparent'),
    transition: 'all 0.15s ease',
    ':hover': {
      backgroundColor: 'rgba(0, 212, 255, 0.08)',
      ...shorthands.border('1px', 'solid', 'rgba(0, 212, 255, 0.25)'),
    },
  },
  resultRowActive: {
    backgroundColor: 'rgba(0, 212, 255, 0.14) !important',
    ...shorthands.border('1px', 'solid', 'rgba(0, 212, 255, 0.5) !important'),
  },
  previewColumn: {
    width: '50%',
    ...shorthands.padding('16px', '20px'),
    overflowY: 'auto',
    display: 'flex',
    flexDirection: 'column',
    gap: '12px',
    backgroundColor: 'rgba(10, 12, 16, 0.5)',
  },
  snippetBox: {
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
    ...shorthands.border('1px', 'solid', 'rgba(255, 255, 255, 0.1)'),
    ...shorthands.borderRadius('6px'),
    ...shorthands.padding('10px'),
    fontFamily: 'Consolas, monospace',
    fontSize: '12px',
    lineHeight: '1.5',
    color: '#cbd5e1',
    whiteSpace: 'pre-wrap',
    maxHeight: '180px',
    overflowY: 'auto',
  },
  footerRow: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    ...shorthands.padding('10px', '20px'),
    borderTop: '1px solid rgba(255, 255, 255, 0.08)',
    backgroundColor: 'rgba(12, 14, 18, 0.8)',
    fontSize: '12px',
    color: '#94a3b8',
  },
});

export const SpotlightSearchModal: React.FC<SpotlightSearchModalProps> = ({
  isOpen,
  onClose,
  externalEvent,
  sendMessage,
}) => {
  const styles = useStyles();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');
  const [results, setResults] = useState<SearchResultItemPayload[]>([]);
  const [selectedIndex, setSelectedIndex] = useState<number>(0);
  const [latencyMs, setLatencyMs] = useState<number>(3.2);
  const [explanation, setExplanation] = useState<string>('Ready for input');

  useEffect(() => {
    if (isOpen) {
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  // Handle incoming WebSocket telemetry events
  useEffect(() => {
    if (!externalEvent) return;
    if (externalEvent.type === 'DESKTOP_SEARCH_TELEMETRY' || externalEvent.type === 'spotlight.results') {
      const payload: SearchTelemetryPayload = externalEvent.payload || {};
      if (payload.results) {
        setResults(payload.results);
      }
      if (payload.execution_time_ms !== undefined) {
        setLatencyMs(payload.execution_time_ms);
      }
      if (payload.intent_explanation) {
        setExplanation(payload.intent_explanation);
      }
    }
  }, [externalEvent]);

  // Handle query change with live debounced dispatch + REST tool palette lookup
  const handleQueryChange = (val: string) => {
    setQuery(val);
    if (!val.trim()) {
      setResults([]);
      return;
    }

    if (sendMessage) {
      sendMessage({
        type: 'desktop_search.query',
        payload: {
          query: val,
          category: selectedCategory !== 'ALL' ? selectedCategory : undefined,
        },
      });
    }

    apiFetch('/api/spotlight/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: val, limit: 8 }),
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!data || !Array.isArray(data.items)) return;
        const toolResults: SearchResultItemPayload[] = data.items.map((it: any) => ({
          doc_id: `tool:${it.item_id}`,
          path: it.item_id,
          title: it.title,
          doc_type: 'TOOL',
          score: it.score || 1.0,
          tier: typeof it.tier === 'number' ? it.tier : 0,
          snippet: it.preview_summary || it.description || '',
          match_highlights: [],
        }));
        if (typeof data.elapsed_ms === 'number') setLatencyMs(data.elapsed_ms);
        setResults((prev) => [...toolResults, ...prev.filter((p) => p.doc_type !== 'TOOL')]);
      })
      .catch(() => {});
  };

  const filteredResults = results.filter((r) => {
    if (selectedCategory === 'ALL') return true;
    return r.doc_type === selectedCategory;
  });

  const selectedItem = filteredResults[selectedIndex] || filteredResults[0];

  const getDocIcon = (type: string) => {
    switch (type) {
      case 'CODE': return <CodeRegular style={{ color: '#38bdf8' }} />;
      case 'NOTE': return <NoteRegular style={{ color: '#a78bfa' }} />;
      case 'PHOTO': return <ImageRegular style={{ color: '#34d399' }} />;
      case 'CONFIG': return <SettingsRegular style={{ color: '#fbbf24' }} />;
      case 'TOOL': return <WrenchRegular style={{ color: '#38bdf8' }} />;
      default: return <DocumentRegular style={{ color: '#94a3b8' }} />;
    }
  };

  if (!isOpen) return null;

  return (
    <div className={styles.backdrop} onClick={onClose}>
      <Card className={styles.modalCard} onClick={(e) => e.stopPropagation()}>
        {/* Header Row: Search Input */}
        <div className={styles.headerRow}>
          <SearchRegular style={{ color: '#00d4ff', fontSize: '20px' }} />
          <Input
            ref={inputRef}
            className={styles.searchInput}
            placeholder="Search code, notes, photos, documents... (e.g. 'python files modified this week')"
            value={query}
            onChange={(_, data) => handleQueryChange(data.value)}
          />
          <Button
            appearance="subtle"
            icon={<DismissRegular />}
            onClick={onClose}
            aria-label="Close spotlight"
          />
        </div>

        {/* Category Tabs */}
        <div className={styles.tabsRow}>
          <TabList
            selectedValue={selectedCategory}
            onTabSelect={(_, data) => setSelectedCategory(data.value as string)}
          >
            <Tab value="ALL">All</Tab>
            <Tab value="CODE">Code</Tab>
            <Tab value="NOTE">Notes</Tab>
            <Tab value="PHOTO">Photos</Tab>
            <Tab value="DOCUMENT">Documents</Tab>
            <Tab value="TOOL">Tools</Tab>
            <Tab value="CONFIG">Config</Tab>
          </TabList>
          <Badge appearance="outline" color={latencyMs < 50 ? 'success' : 'warning'}>
            ⚡ {latencyMs.toFixed(1)} ms
          </Badge>
        </div>

        {/* Body: Results & Preview */}
        <div className={styles.bodyLayout}>
          {/* Left Column: Results */}
          <div className={styles.resultsColumn}>
            {filteredResults.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '40px', color: '#64748b' }}>
                {query ? 'No matching documents found' : 'Type to search across Phenom workspace'}
              </div>
            ) : (
              filteredResults.map((item, idx) => {
                const isActive = idx === selectedIndex;
                return (
                  <div
                    key={item.doc_id}
                    className={`${styles.resultRow} ${isActive ? styles.resultRowActive : ''}`}
                    onClick={() => setSelectedIndex(idx)}
                  >
                    <div style={{ marginRight: '10px', marginTop: '2px' }}>
                      {getDocIcon(item.doc_type)}
                    </div>
                    <div style={{ flexGrow: 1, overflow: 'hidden' }}>
                      <div style={{ fontWeight: 600, fontSize: '13px', color: '#f1f5f9' }}>
                        {item.title}
                      </div>
                      <div
                        style={{
                          fontSize: '11px',
                          color: '#64748b',
                          whiteSpace: 'nowrap',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                        }}
                      >
                        {item.path}
                      </div>
                    </div>
                    <Badge size="small" appearance="tint">
                      {Math.round(item.score * 1000) / 1000}
                    </Badge>
                  </div>
                );
              })
            )}
          </div>

          {/* Right Column: Preview Panel */}
          <div className={styles.previewColumn}>
            {selectedItem ? (
              <>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  {getDocIcon(selectedItem.doc_type)}
                  <span style={{ fontWeight: 700, fontSize: '15px' }}>{selectedItem.title}</span>
                  <Badge size="small" color="brand">{selectedItem.doc_type}</Badge>
                </div>

                <div style={{ fontSize: '12px', color: '#64748b', wordBreak: 'break-all' }}>
                  {selectedItem.path}
                </div>

                {selectedItem.snippet && (
                  <div>
                    <div style={{ fontSize: '11px', color: '#94a3b8', marginBottom: '4px' }}>Context Snippet:</div>
                    <div className={styles.snippetBox}>{selectedItem.snippet}</div>
                  </div>
                )}

                {selectedItem.metadata && Object.keys(selectedItem.metadata).length > 0 && (
                  <div style={{ fontSize: '11px', color: '#94a3b8' }}>
                    <div>Aspect: {selectedItem.metadata.aspect_ratio_type || 'N/A'}</div>
                    {selectedItem.metadata.camera_model && (
                      <div>Camera: {selectedItem.metadata.camera_model}</div>
                    )}
                    {selectedItem.metadata.dominant_color && (
                      <div>Color Palette: {selectedItem.metadata.dominant_color}</div>
                    )}
                  </div>
                )}

                <div style={{ display: 'flex', gap: '8px', marginTop: 'auto', flexWrap: 'wrap' }}>
                  {selectedItem.doc_type === 'TOOL' && (
                    <Button
                      size="small"
                      appearance="primary"
                      icon={<CheckmarkCircleRegular />}
                      onClick={async () => {
                        const tierVal = selectedItem.tier ?? 0;
                        try {
                          const res = await apiFetch('/api/spotlight/execute', {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({
                              item_id: selectedItem.path,
                              approved_tier1: tierVal === 1,
                            }),
                          });
                          const data = await res.json();
                          setExplanation(data.message || data.status || 'Dispatched');
                        } catch {
                          setExplanation('Spotlight dispatch failed');
                        }
                      }}
                    >
                      {(selectedItem.tier ?? 0) === 1
                        ? 'Approve Tier 1 & Run'
                        : (selectedItem.tier ?? 0) >= 2
                          ? `Sync Tier ${selectedItem.tier} to Telegram`
                          : 'Run Tier 0'}
                    </Button>
                  )}
                  <Button
                    size="small"
                    icon={<FolderOpenRegular />}
                    onClick={() => {
                      if (sendMessage) {
                        sendMessage({
                          type: 'desktop_search.reveal_file',
                          payload: { path: selectedItem.path },
                        });
                      }
                    }}
                  >
                    Reveal in Explorer
                  </Button>
                  <Button
                    size="small"
                    icon={<CopyRegular />}
                    onClick={() => navigator.clipboard?.writeText(selectedItem.path)}
                  >
                    Copy Path
                  </Button>
                </div>
              </>
            ) : (
              <div style={{ textAlign: 'center', padding: '60px 20px', color: '#64748b' }}>
                Select a document to preview
              </div>
            )}
          </div>
        </div>

        {/* Footer Row: Status & Guardian Stop */}
        <div className={styles.footerRow}>
          <span>{explanation}</span>
          <Button
            size="small"
            appearance="subtle"
            style={{ color: '#ef4444' }}
            icon={<ShieldRegular />}
            onClick={() => {
              if (sendMessage) {
                sendMessage({ type: 'guardian.emergency_halt' });
              }
            }}
          >
            Guardian Emergency Stop
          </Button>
        </div>
      </Card>
    </div>
  );
};
