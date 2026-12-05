import React from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { HStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';

interface LiveCaptionsStripProps {
  captionText: string;
  orbState: string;
}

function detectScriptLabel(text: string): 'HI (Devanagari)' | 'Hinglish' | 'EN' {
  if (/[\u0900-\u097F]/.test(text)) return 'HI (Devanagari)';
  if (/\b(bhai|yaar|kya|hai|hoon|kaise|theek|chalo|kar|peene|hua)\b/i.test(text)) return 'Hinglish';
  return 'EN';
}

export const LiveCaptionsStrip: React.FC<LiveCaptionsStripProps> = ({ captionText, orbState }) => {
  if (!captionText.trim()) return null;
  const lang = detectScriptLabel(captionText);

  return (
    <Card variant="muted" padding={2}>
      <HStack hAlign="between" vAlign="center" gap={2}>
        <HStack vAlign="center" gap={2} style={{ minWidth: 0 }}>
          <Badge label={orbState === 'listening' ? 'HEARING' : 'CAPTIONS'} variant="cyan" />
          <Text size="sm" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {captionText}
          </Text>
        </HStack>
        <Badge label={lang} variant="neutral" />
      </HStack>
    </Card>
  );
};
