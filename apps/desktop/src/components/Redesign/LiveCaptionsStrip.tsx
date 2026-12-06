import React from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { HStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';

interface LiveCaptionsStripProps {
  captionText: string;
  orbState: string;
  amplitude?: number;
}

function detectScriptLabel(text: string): 'HI (Devanagari)' | 'Hinglish' | 'EN' {
  if (/[\u0900-\u097F]/.test(text)) return 'HI (Devanagari)';
  if (/\b(bhai|yaar|kya|hai|hoon|kaise|theek|chalo|kar|peene|hua)\b/i.test(text)) return 'Hinglish';
  return 'EN';
}

const WAVE_FACTORS = [0.45, 0.85, 1.0, 0.72, 0.55];

export const LiveCaptionsStrip: React.FC<LiveCaptionsStripProps> = ({
  captionText,
  orbState,
  amplitude = 0.35,
}) => {
  const isVoiceActive = orbState === 'listening' || orbState === 'speaking';
  if (!captionText.trim() && !isVoiceActive) return null;
  const lang = detectScriptLabel(captionText || '');
  const barColor =
    orbState === 'speaking'
      ? 'var(--phenom-accent-lime, #ccff00)'
      : 'var(--phenom-accent-primary, #0052ff)';

  return (
    <Card variant="muted" padding={2}>
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2} style={{ minWidth: 0 }}>
          <Badge label={orbState === 'listening' ? 'HEARING' : orbState === 'speaking' ? 'SPEAKING' : 'CAPTIONS'} variant="cyan" />
          {isVoiceActive && (
            <div style={{ display: 'inline-flex', alignItems: 'center', gap: 2, height: 18 }} aria-label="Audio waveform">
              {WAVE_FACTORS.map((f, idx) => (
                <span
                  key={idx}
                  className="phenom-waveform-bar"
                  style={{
                    height: `${Math.max(4, Math.min(18, Math.round(4 + amplitude * 14 * f)))}px`,
                    background: barColor,
                  }}
                />
              ))}
            </div>
          )}
          <Text size="sm" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {captionText || (orbState === 'listening' ? 'Listening...' : 'Speaking...')}
          </Text>
        </HStack>
        <Badge label={lang} variant="neutral" />
      </HStack>
    </Card>
  );
};
