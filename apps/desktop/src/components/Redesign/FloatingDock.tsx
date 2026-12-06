import React, { useEffect, useRef, useState } from 'react';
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
  const [dragOffset, setDragOffset] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const dragRef = useRef<{ active: boolean; startX: number; startY: number; x: number; y: number; vx: number; vy: number }>({
    active: false,
    startX: 0,
    startY: 0,
    x: 0,
    y: 0,
    vx: 0,
    vy: 0,
  });

  // Critically-damped spring return when user drags and releases the Floating Dock
  useEffect(() => {
    let rafId = 0;
    let last = performance.now();

    const stepSpring = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const d = dragRef.current;
      if (!d.active && (Math.abs(d.x) > 0.25 || Math.abs(d.y) > 0.25 || Math.abs(d.vx) > 0.5 || Math.abs(d.vy) > 0.5)) {
        const stiffness = 260;
        const damping = 32; // critically damped (~2*sqrt(260) = 32.25)
        const ax = -stiffness * d.x - damping * d.vx;
        const ay = -stiffness * d.y - damping * d.vy;
        d.vx += ax * dt;
        d.vy += ay * dt;
        d.x += d.vx * dt;
        d.y += d.vy * dt;
        setDragOffset({ x: d.x, y: d.y });
      } else if (!d.active && (d.x !== 0 || d.y !== 0)) {
        d.x = 0;
        d.y = 0;
        d.vx = 0;
        d.vy = 0;
        setDragOffset({ x: 0, y: 0 });
      }
      rafId = requestAnimationFrame(stepSpring);
    };
    rafId = requestAnimationFrame(stepSpring);
    return () => cancelAnimationFrame(rafId);
  }, []);

  useEffect(() => {
    const onPointerMove = (e: PointerEvent) => {
      if (!dragRef.current.active) return;
      const nx = Math.max(-140, Math.min(140, e.clientX - dragRef.current.startX));
      const ny = Math.max(-80, Math.min(20, e.clientY - dragRef.current.startY));
      dragRef.current.x = nx;
      dragRef.current.y = ny;
      setDragOffset({ x: nx, y: ny });
    };
    const onPointerUp = () => {
      dragRef.current.active = false;
    };
    window.addEventListener('pointermove', onPointerMove);
    window.addEventListener('pointerup', onPointerUp);
    return () => {
      window.removeEventListener('pointermove', onPointerMove);
      window.removeEventListener('pointerup', onPointerUp);
    };
  }, []);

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
        onPointerDown={(e) => {
          if ((e.target as HTMLElement).closest('button')) return;
          dragRef.current.active = true;
          dragRef.current.startX = e.clientX - dragRef.current.x;
          dragRef.current.startY = e.clientY - dragRef.current.y;
        }}
        style={{
          position: 'fixed',
          bottom: 14,
          left: '50%',
          transform: `translate(calc(-50% + ${dragOffset.x}px), ${dragOffset.y}px)`,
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
