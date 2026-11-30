import React, { useState, useEffect, useMemo } from 'react';
import styles from './ClipboardLoomHUD.module.css';

export interface ClipboardItemDTO {
  item_id: string;
  timestamp: number;
  format: 'text' | 'code' | 'url' | 'file_path' | 'table' | 'image' | 'unknown';
  content_text: string;
  char_count: number;
  line_count: number;
  source_app?: string;
  source_title?: string;
  is_redacted: boolean;
  tags: string[];
}

interface ClipboardLoomHUDProps {
  isOpen?: boolean;
  onClose?: () => void;
  onPasteItem?: (text: string) => void;
}

export const ClipboardLoomHUD: React.FC<ClipboardLoomHUDProps> = ({
  isOpen = true,
  onClose,
  onPasteItem,
}) => {
  const [items, setItems] = useState<ClipboardItemDTO[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeCategory, setActiveCategory] = useState<string>('ALL');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    // In a live desktop session, fetch recent items from REST endpoint
    fetchRecentClips();

    // Listen to global socket events if available
    const handleSocketMessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'clipboard.item_captured' && data.payload) {
          setItems((prev) => [data.payload, ...prev.filter((i) => i.item_id !== data.payload.item_id)]);
        }
      } catch (err) {
        // silent fallback
      }
    };

    window.addEventListener('message', handleSocketMessage);
    return () => window.removeEventListener('message', handleSocketMessage);
  }, []);

  const fetchRecentClips = async () => {
    try {
      const res = await fetch('/api/clipboard/recent?limit=30');
      if (res.ok) {
        const data = await res.json();
        setItems(data);
      }
    } catch {
      // Offline fallback state
    }
  };

  const handleCopy = (text: string) => {
    navigator.clipboard?.writeText(text);
    if (onPasteItem) {
      onPasteItem(text);
    }
  };

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      const matchesCategory =
        activeCategory === 'ALL' || item.format.toLowerCase() === activeCategory.toLowerCase();
      const matchesQuery =
        !searchQuery ||
        item.content_text.toLowerCase().includes(searchQuery.toLowerCase()) ||
        (item.source_app && item.source_app.toLowerCase().includes(searchQuery.toLowerCase()));
      return matchesCategory && matchesQuery;
    });
  }, [items, activeCategory, searchQuery]);

  if (!isOpen) return null;

  return (
    <div className={styles.loomContainer}>
      <div className={styles.header}>
        <div className={styles.titleArea}>
          <span className={styles.titleText}>Clipboard Loom</span>
          <span className={styles.badge}>{items.length} items</span>
        </div>
        {onClose && (
          <button className={styles.closeBtn} onClick={onClose} title="Close HUD">
            &times;
          </button>
        )}
      </div>

      <div className={styles.searchBar}>
        <input
          type="text"
          className={styles.searchInput}
          placeholder="Semantic search clips (text, code, urls)..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
      </div>

      <div className={styles.categoryTabs}>
        {['ALL', 'CODE', 'URL', 'TABLE', 'TEXT'].map((cat) => (
          <button
            key={cat}
            className={`${styles.tabBtn} ${activeCategory === cat ? styles.activeTab : ''}`}
            onClick={() => setActiveCategory(cat)}
          >
            {cat}
          </button>
        ))}
      </div>

      <div className={styles.listArea}>
        {filteredItems.length === 0 ? (
          <div className={styles.emptyState}>No clipboard clips found.</div>
        ) : (
          filteredItems.map((item) => {
            let formatClass = styles.formatTag;
            if (item.format === 'code') formatClass += ` ${styles.formatCode}`;
            if (item.format === 'url') formatClass += ` ${styles.formatUrl}`;
            if (item.format === 'table') formatClass += ` ${styles.formatTable}`;

            return (
              <div
                key={item.item_id}
                className={`${styles.clipCard} ${selectedId === item.item_id ? styles.activeCard : ''}`}
                onClick={() => setSelectedId(selectedId === item.item_id ? null : item.item_id)}
              >
                <div className={styles.cardHeader}>
                  <span className={formatClass}>{item.format}</span>
                  <span className={styles.timeText}>
                    {item.source_app ? item.source_app : 'System'} • {item.char_count} chars
                  </span>
                </div>
                <div className={styles.previewText}>{item.content_text}</div>
                <div className={styles.cardActions}>
                  <button
                    className={styles.actionBtn}
                    onClick={(e) => {
                      e.stopPropagation();
                      handleCopy(item.content_text);
                    }}
                  >
                    Paste / Copy
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
