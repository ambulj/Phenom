import React, { useState, useEffect } from 'react';
import { PlayRegular, DismissRegular } from '@fluentui/react-icons';
import styles from './ProactiveBanner.module.css';

export interface ProactiveSuggestionItem {
  suggestion_id: string;
  trigger_event_id: string;
  category: string;
  goal_title: string;
  goal_prompt: string;
  confidence: number;
  proposed_tools?: string[];
  acoustic_cue?: string;
  created_at?: number;
}

export interface ProactiveBannerProps {
  suggestion: ProactiveSuggestionItem | null;
  onAccept: (suggestion: ProactiveSuggestionItem) => void;
  onDismiss: (suggestionId: string) => void;
  onMute: () => void;
}

export const ProactiveBanner: React.FC<ProactiveBannerProps> = ({
  suggestion,
  onAccept,
  onDismiss,
  onMute
}) => {
  const [visible, setVisible] = useState<boolean>(false);

  useEffect(() => {
    if (suggestion) {
      setVisible(true);
      // Auto-dismiss after 30 seconds of inactivity
      const timer = setTimeout(() => {
        setVisible(false);
        onDismiss(suggestion.suggestion_id);
      }, 30000);
      return () => clearTimeout(timer);
    } else {
      setVisible(false);
    }
  }, [suggestion, onDismiss]);

  if (!visible || !suggestion) {
    return null;
  }

  const confidencePct = Math.round(suggestion.confidence * 100);

  return (
    <div className={styles.bannerContainer} role="alert">
      <div className={styles.header}>
        <span className={styles.categoryBadge}>{suggestion.category}</span>
        <span className={styles.confidenceBadge}>{confidencePct}% match</span>
      </div>

      <div className={styles.title}>{suggestion.goal_title}</div>
      <div className={styles.prompt} title={suggestion.goal_prompt}>
        {suggestion.goal_prompt}
      </div>

      <div className={styles.actions}>
        <button
          className={styles.acceptBtn}
          onClick={() => {
            setVisible(false);
            onAccept(suggestion);
          }}
        >
          <PlayRegular style={{ fontSize: '13px' }} />
          Accept & Run
        </button>

        <button
          className={styles.dismissBtn}
          onClick={() => {
            setVisible(false);
            onDismiss(suggestion.suggestion_id);
          }}
        >
          <DismissRegular style={{ fontSize: '13px', marginRight: '4px', verticalAlign: 'middle' }} />
          Dismiss
        </button>

        <button
          className={styles.muteBtn}
          onClick={() => {
            setVisible(false);
            onMute();
          }}
          title="Mute proactive suggestions for 1 hour"
        >
          Mute 1h
        </button>
      </div>
    </div>
  );
};
