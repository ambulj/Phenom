import React, { useEffect, useState } from 'react';
import { Button } from '@astryxdesign/core/Button';
import { Icon } from '@astryxdesign/core/Icon';
import { HStack, VStack } from '@astryxdesign/core/Stack';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { TextInput } from '@astryxdesign/core/TextInput';
import { Text } from '@astryxdesign/core/Text';
import {
  MicrophoneIcon,
  CameraIcon,
  BoltIcon,
  ShieldExclamationIcon,
  Squares2X2Icon,
} from '@heroicons/react/24/outline';
import { OrbState } from '../../types/protocol';
import { STATE_CSS_HEX } from '../Orb';
import { HoloTooltip } from './HoloPrimitives';

export interface FloatingDockProps {
  orbState: OrbState;
  isMuted: boolean;
  currentMode: string;
  onToggleMic: () => void;
  onCaptureScreenshot: () => void;
  onCycleMode: () => void;
  onConfirmKillSwitch: () => void;
  onOpenLauncher: () => void;
}

export const FloatingDock: React.FC<FloatingDockProps> = ({
  orbState,
  isMuted,
  currentMode,
  onToggleMic,
  onCaptureScreenshot,
  onCycleMode,
  onConfirmKillSwitch,
  onOpenLauncher,
}) => {
  const [isExpanded, setIsExpanded] = useState(true);
  const [isKillConfirmOpen, setIsKillConfirmOpen] = useState(false);
  const [killPhrase, setKillPhrase] = useState('');

  // Auto-collapse to a thin state-colored pill after 10s idle
  useEffect(() => {
    const timer = setTimeout(() => setIsExpanded(false), 10000);
    return () => clearTimeout(timer);
  }, [orbState, isMuted, currentMode]);

  const stateColor = STATE_CSS_HEX[orbState] || '#0052FF';

  return (
    <>
      <div
        role="toolbar"
        aria-label="Phenom Floating Dock"
        onMouseEnter={() => setIsExpanded(true)}
        onFocus={() => setIsExpanded(true)}
        style={{
          position: 'fixed',
          bottom: 14,
          left: '50%',
          transform: 'translateX(-50%)',
          zIndex: 'var(--phenom-z-dock, 200)' as any,
          background: 'var(--phenom-surface-elevated, rgba(20, 27, 42, 0.90))',
          backdropFilter: 'blur(20px)',
          border: `1px solid ${stateColor}66`,
          borderRadius: 'var(--phenom-radius-pill, 999px)',
          padding: isExpanded ? '6px 12px' : '4px 18px',
          boxShadow: `0 8px 24px rgba(0,0,0,0.45), 0 0 16px ${stateColor}33`,
          transition: 'transform var(--phenom-dur-standard, 240ms) var(--phenom-ease-enter), opacity var(--phenom-dur-standard, 240ms)',
        }}
      >
        {!isExpanded ? (
          <button
            type="button"
            aria-label="Expand Floating Dock"
            onClick={() => setIsExpanded(true)}
            style={{
              width: 48,
              height: 6,
              borderRadius: 999,
              border: 'none',
              background: stateColor,
              cursor: 'pointer',
              display: 'block',
            }}
          />
        ) : (
          <HStack gap={2} vAlign="center">
            <HoloTooltip label={isMuted ? 'Unmute Mic' : 'Mute Mic'}>
              <Button
                label={isMuted ? 'Unmute Mic (Dock)' : 'Mute Mic (Dock)'}
                variant={orbState === 'listening' ? 'primary' : 'ghost'}
                size="sm"
                isIconOnly
                icon={<Icon icon={MicrophoneIcon} size="sm" />}
                onClick={onToggleMic}
              />
            </HoloTooltip>
            <HoloTooltip label="Capture Screenshot">
              <Button
                label="Capture Screenshot"
                variant="ghost"
                size="sm"
                isIconOnly
                icon={<Icon icon={CameraIcon} size="sm" />}
                onClick={onCaptureScreenshot}
              />
            </HoloTooltip>
            <HoloTooltip label="Cycle Assistant Mode">
              <Button
                label={`Mode: ${currentMode.toUpperCase()}`}
                variant="secondary"
                size="sm"
                icon={<Icon icon={BoltIcon} size="sm" />}
                onClick={onCycleMode}
              />
            </HoloTooltip>
            <HoloTooltip label="Guardian Kill Switch">
              <Button
                label="Kill Switch"
                variant="destructive"
                size="sm"
                isIconOnly
                icon={<Icon icon={ShieldExclamationIcon} size="sm" />}
                onClick={() => {
                  setKillPhrase('');
                  setIsKillConfirmOpen(true);
                }}
              />
            </HoloTooltip>
            <HoloTooltip label="Open Panel Launcher">
              <Button
                label="Panel Launcher"
                variant="ghost"
                size="sm"
                isIconOnly
                icon={<Icon icon={Squares2X2Icon} size="sm" />}
                onClick={onOpenLauncher}
              />
            </HoloTooltip>
          </HStack>
        )}
      </div>

      <Dialog
        isOpen={isKillConfirmOpen}
        onOpenChange={setIsKillConfirmOpen}
        purpose="required"
        width={420}
        padding={5}
      >
        <VStack gap={3}>
          <DialogHeader
            title="Confirm Guardian Kill Switch"
            subtitle="Immediately halts all streams, tools, and automation."
          />
          <Text size="sm" color="secondary">
            Type <strong>HALT</strong> below to confirm triggering the Guardian Kill Switch.
          </Text>
          <TextInput
            label="Confirmation Phrase"
            placeholder="Type HALT"
            value={killPhrase}
            onChange={setKillPhrase}
          />
          <HStack hAlign="end" gap={2}>
            <Button label="Cancel" variant="secondary" onClick={() => setIsKillConfirmOpen(false)} />
            <Button
              label="Trigger Halt"
              variant="destructive"
              isDisabled={killPhrase.trim().toUpperCase() !== 'HALT'}
              onClick={() => {
                setIsKillConfirmOpen(false);
                onConfirmKillSwitch();
              }}
            />
          </HStack>
        </VStack>
      </Dialog>
    </>
  );
};
