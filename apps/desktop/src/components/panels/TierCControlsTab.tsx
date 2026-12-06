import React, { useEffect, useState } from 'react';
import { Card } from '@astryxdesign/core/Card';
import { Badge } from '@astryxdesign/core/Badge';
import { Button } from '@astryxdesign/core/Button';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Text } from '@astryxdesign/core/Text';
import { TextInput } from '@astryxdesign/core/TextInput';
import { apiFetch } from '../../utils/api';
import { GlitchRadioGroup } from '../uiverse/GlitchRadioGroup';

export const TierCControlsTab: React.FC = () => {
  const [displays, setDisplays] = useState<any[]>([]);
  const [pulses, setPulses] = useState<any[]>([]);
  const [audioRoom, setAudioRoom] = useState<string>('desk');
  const [sketchPrompt, setSketchPrompt] = useState('');
  const [sketchMermaid, setSketchMermaid] = useState('');
  const [focusState, setFocusState] = useState<string>('balanced');
  const [fullHud, setFullHud] = useState<boolean>(false);
  const [ghostPreview, setGhostPreview] = useState<any>(null);

  useEffect(() => {
    Promise.allSettled([
      apiFetch('/api/tier-c/displays'),
      apiFetch('/api/tier-c/globe-telemetry'),
      apiFetch('/api/tier-c/audio-profile'),
    ]).then(async ([dRes, gRes, aRes]) => {
      if (dRes.status === 'fulfilled' && dRes.value.ok) setDisplays((await dRes.value.json()).displays || []);
      if (gRes.status === 'fulfilled' && gRes.value.ok) setPulses((await gRes.value.json()).pulses || []);
      if (aRes.status === 'fulfilled' && aRes.value.ok) setAudioRoom((await aRes.value.json()).room || 'desk');
    });
  }, []);

  const toggleFullHud = () => {
    const next = !fullHud;
    setFullHud(next);
    document.documentElement.setAttribute('data-full-hud', next ? 'true' : 'false');
  };

  const handleSketch = async () => {
    if (!sketchPrompt.trim()) return;
    const res = await apiFetch('/api/tier-c/voice-sketch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt: sketchPrompt.trim() }),
    });
    if (res.ok) {
      const json = await res.json();
      setSketchMermaid(json.mermaid || '');
    }
  };

  const handleAudioSwitch = async (room: string) => {
    setAudioRoom(room);
    await apiFetch('/api/tier-c/audio-profile', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ room, output_device: room === 'headset' ? 'Headphones' : 'Default Speakers' }),
    });
  };

  const handleCreateGhostPreview = async () => {
    const res = await apiFetch('/api/tier-c/ghost-cursor/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action_label: 'Sample UI Target', target_x: 320, target_y: 240, steps: ['Hover', 'Click'] }),
    });
    if (res.ok) setGhostPreview(await res.json());
  };

  const handleResolveGhost = async (approve: boolean) => {
    if (!ghostPreview?.id) return;
    const res = await apiFetch(`/api/tier-c/ghost-cursor/${ghostPreview.id}/resolve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ approve }),
    });
    if (res.ok) setGhostPreview(await res.json());
  };

  const handleCheckFocus = async () => {
    const res = await apiFetch('/api/tier-c/focus-density', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ typing_cpm: 195, app_switches_per_min: 1.5 }),
    });
    if (res.ok) {
      const json = await res.json();
      setFocusState(`${json.focus_state} (${json.recommended_density})`);
    }
  };

  return (
    <Card variant="muted" padding={3}>
      <VStack gap={3}>
        <HStack hAlign="between" vAlign="center" gap={2} wrap="wrap">
          <Text weight="semibold" size="sm">ADVANCED DECK CONTROLS (TIER C)</Text>
          <GlitchRadioGroup
            ariaLabel="Full HUD Mode"
            value={fullHud ? 'hud' : 'std'}
            onChange={(val) => {
              const next = val === 'hud';
              if (next !== fullHud) toggleFullHud();
            }}
            options={[
              { value: 'std', label: 'STD' },
              { value: 'hud', label: 'FULL HUD' },
            ]}
          />
        </HStack>

        <HStack gap={2} wrap="wrap">
          <Badge label={`Displays: ${displays.length || 1}`} variant="cyan" />
          <Badge label={`Audio: ${audioRoom}`} variant="neutral" />
          <Badge label={`Focus: ${focusState}`} variant="green" />
        </HStack>

        <HStack gap={2} wrap="wrap">
          <Button label="Desk Audio" size="sm" variant={audioRoom === 'desk' ? 'secondary' : 'ghost'} onClick={() => handleAudioSwitch('desk')} />
          <Button label="Headset" size="sm" variant={audioRoom === 'headset' ? 'secondary' : 'ghost'} onClick={() => handleAudioSwitch('headset')} />
          <Button label="Infer Focus" size="sm" variant="ghost" onClick={handleCheckFocus} />
          <Button label="Ghost Preview" size="sm" variant="secondary" onClick={handleCreateGhostPreview} />
        </HStack>

        {ghostPreview && (
          <Card padding={2}>
            <VStack gap={2}>
              <HStack hAlign="between" vAlign="center">
                <Text size="sm" weight="semibold">Ghost Cursor: {ghostPreview.action_label}</Text>
                <Badge label={ghostPreview.status} variant={ghostPreview.status === 'confirmed' ? 'green' : 'neutral'} />
              </HStack>
              {ghostPreview.status === 'pending_approval' && (
                <HStack gap={2}>
                  <Button label="Confirm" size="sm" variant="primary" onClick={() => handleResolveGhost(true)} />
                  <Button label="Cancel" size="sm" variant="ghost" onClick={() => handleResolveGhost(false)} />
                </HStack>
              )}
            </VStack>
          </Card>
        )}

        <HStack gap={2} vAlign="end">
          <TextInput label="Voice-to-Visual Sketch" value={sketchPrompt} onChange={setSketchPrompt} placeholder="Mic then Whisper then TTS" />
          <Button label="Sketch" size="sm" variant="secondary" onClick={handleSketch} />
        </HStack>
        {sketchMermaid && (
          <Card padding={2}>
            <Text size="sm" style={{ whiteSpace: 'pre-wrap', fontFamily: 'monospace' }}>{sketchMermaid}</Text>
          </Card>
        )}

        {pulses.length > 0 && (
          <VStack gap={1}>
            <Text size="sm" weight="semibold">Globe Telemetry Pulses</Text>
            {pulses.map((p, i) => (
              <Text key={i} size="sm" color="secondary">{p.region}: {p.summary}</Text>
            ))}
          </VStack>
        )}
      </VStack>
    </Card>
  );
};
