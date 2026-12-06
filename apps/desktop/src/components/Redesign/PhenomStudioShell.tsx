import React, { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { AppShell } from '@astryxdesign/core/AppShell';
import {
  SideNav,
  SideNavHeading,
  SideNavItem,
  SideNavSection,
} from '@astryxdesign/core/SideNav';
import { NavIcon } from '@astryxdesign/core/NavIcon';
import { Icon } from '@astryxdesign/core/Icon';
import { Divider } from '@astryxdesign/core/Divider';
import { Layout, LayoutContent, LayoutHeader } from '@astryxdesign/core/Layout';
import { HStack, VStack, StackItem } from '@astryxdesign/core/Stack';
import { Card } from '@astryxdesign/core/Card';
import { Button } from '@astryxdesign/core/Button';
import { Badge } from '@astryxdesign/core/Badge';
import { StatusDot } from '@astryxdesign/core/StatusDot';
import { Text, Heading } from '@astryxdesign/core/Text';
import { Drawer } from '@astryxdesign/core/Drawer';
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog';
import { Kbd } from '@astryxdesign/core/Kbd';
import { Switch } from '@astryxdesign/core/Switch';
import { CommandPalette } from '@astryxdesign/core/CommandPalette';
import {
  SparklesIcon,
  MagnifyingGlassIcon,
  CpuChipIcon,
  ClipboardDocumentListIcon,
  ShieldCheckIcon,
  ShareIcon,
  Cog6ToothIcon,
  Squares2X2Icon,
  ShieldExclamationIcon,
  SpeakerWaveIcon,
  SpeakerXMarkIcon,
  BoltIcon,
  ChatBubbleLeftRightIcon,
} from '@heroicons/react/24/outline';

import { Orb, OrbQualityLevel, STATE_CSS_HEX } from '../Orb';
import { ChatBox, ChatDensity, ChatMessage } from '../ChatBox';
import { uiSoundFX, isUiSoundEnabled, setUiSoundEnabled } from '../../utils/uiSoundFX';
import { ActiveModelIndicator } from '../CyberHUD/ActiveModelIndicator';
import { SystemSentinelStrip } from '../CyberHUD/SystemSentinelStrip';
import { FloatingDock } from './FloatingDock';
import { HomeWidgetBoard } from './HomeWidgetBoard';
import { LiveCaptionsStrip } from './LiveCaptionsStrip';
import { ActivityTimelineStrip } from './ActivityTimelineStrip';
import { HudGridBackground } from '../uiverse/HudGridBackground';
import { OrbState } from '../../types/protocol';
import { DeveloperWorkspaceState } from '../../types/workspace';

interface PaletteCommand {
  id: string;
  label: string;
  description: string;
  group: 'Quick Actions' | 'Chat' | 'Memory' | 'Settings' | 'System';
  shortcut?: string;
  run: () => void;
}

export interface PhenomStudioShellProps {
  orbState: OrbState;
  amplitude: number;
  orbQuality: OrbQualityLevel;
  isConnected: boolean;
  isMuted: boolean;
  currentMode: string;
  activePanel: string | null;
  onSelectPanel: (panel: string | null) => void;
  onTriggerKillswitch: () => void;
  onResume: () => void;
  onToggleMute: () => void;
  onCycleMode: () => void;
  onSendMessage: (text: string) => void;
  onCancelMessage: () => void;
  onClearHistory: () => void;
  onTriggerVoice: () => void;
  streamingText: string;
  isStreaming: boolean;
  messages: ChatMessage[];
  modelExternalEvent: { type: string; payload?: any } | null;
  sendWsMessage: (msg: any) => void;
  workspaceState: DeveloperWorkspaceState | null;
  onToggleVoiceStudio: () => void;
  onToggleGoalDAG: () => void;
  audioFxMuted: boolean;
  onToggleAudioFx: () => void;
  renderPanelContent: (panel: string) => React.ReactNode;
}

// Empirically measured at 1600x900: left status cluster (100.26px) + right toolbar cluster (657.83px) + 16px gap = 774.09px.
// Adding ~26px safety buffer yields 800px, plus 24px hysteresis to prevent flicker near the boundary.
export const HEADER_COMPACT_THRESHOLD_PX = 800;
const HEADER_COMPACT_HYSTERESIS_PX = 24;

export const PhenomStudioShell: React.FC<PhenomStudioShellProps> = ({
  orbState,
  amplitude,
  orbQuality,
  isConnected,
  isMuted,
  currentMode,
  activePanel,
  onSelectPanel,
  onTriggerKillswitch,
  onResume,
  onToggleMute,
  onCycleMode,
  onSendMessage,
  onCancelMessage,
  onClearHistory,
  onTriggerVoice,
  streamingText,
  isStreaming,
  messages,
  modelExternalEvent,
  sendWsMessage,
  workspaceState,
  onToggleVoiceStudio,
  onToggleGoalDAG,
  audioFxMuted,
  onToggleAudioFx,
  renderPanelContent,
}) => {
  const [splitTelemetry, setSplitTelemetry] = useState<boolean>(false);
  const [showWidgetBoard, setShowWidgetBoard] = useState<boolean>(false);
  const [isPaletteOpen, setIsPaletteOpen] = useState<boolean>(false);
  const [chatDensity, setChatDensity] = useState<ChatDensity>('balanced');
  const [orbPinnedOpen, setOrbPinnedOpen] = useState<boolean>(false);
  const [isShortcutsOpen, setIsShortcutsOpen] = useState<boolean>(false);
  const [reducedMotion, setReducedMotion] = useState<boolean>(false);
  const [highContrastFocus, setHighContrastFocus] = useState<boolean>(false);
  const [uiSoundEnabled, setUiSoundState] = useState<boolean>(() => isUiSoundEnabled());
  const headerRowRef = useRef<HTMLDivElement>(null);
  const [isCompactHeader, setIsCompactHeader] = useState<boolean>(false);
  const [isHeaderOverflowOpen, setIsHeaderOverflowOpen] = useState<boolean>(false);

  useEffect(() => {
    const el = headerRowRef.current;
    if (!el) return;

    const dynamicThreshold =
      HEADER_COMPACT_THRESHOLD_PX +
      (workspaceState?.name ? 110 : 0) +
      (messages.length > 0 && !splitTelemetry ? 100 : 0);

    const evaluateWidth = (width: number) => {
      if (width <= 0) return;
      setIsCompactHeader((prev) => {
        if (!prev && width < dynamicThreshold) return true;
        if (prev && width >= dynamicThreshold + HEADER_COMPACT_HYSTERESIS_PX) return false;
        return prev;
      });
    };

    evaluateWidth(el.getBoundingClientRect().width);
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width ?? el.getBoundingClientRect().width;
      evaluateWidth(width);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [workspaceState?.name, messages.length, splitTelemetry]);

  const cycleDensity = () => {
    setChatDensity((prev) =>
      prev === 'compact' ? 'balanced' : prev === 'balanced' ? 'spacious' : 'compact'
    );
  };

  useEffect(() => {
    document.documentElement.toggleAttribute('data-reduced-motion', reducedMotion);
    document.documentElement.toggleAttribute('data-high-contrast-focus', highContrastFocus);
  }, [reducedMotion, highContrastFocus]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setIsPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const isHalted = orbState === 'halted';
  const isApprovalsOpen = activePanel === 'approvals';
  const isDofBlurred = !isApprovalsOpen && (Boolean(activePanel) || isPaletteOpen || isShortcutsOpen);
  const ambientColor = STATE_CSS_HEX[orbState] || '#0052FF';
  const [showSynapseArc, setShowSynapseArc] = useState(false);

  useEffect(() => {
    if (activePanel && activePanel !== 'approvals') {
      uiSoundFX.playPanelOpen();
      setShowSynapseArc(true);
      const timer = window.setTimeout(() => setShowSynapseArc(false), 700);
      return () => window.clearTimeout(timer);
    }
    setShowSynapseArc(false);
  }, [activePanel]);

  const commands: PaletteCommand[] = useMemo(
    () => [
      {
        id: 'toggle-telemetry',
        label: splitTelemetry ? 'Switch to Centered Studio' : 'Open Split Telemetry Cockpit',
        description: 'Toggle side-by-side 3D Orb & system telemetry',
        group: 'Quick Actions',
        run: () => setSplitTelemetry((prev) => !prev),
      },
      {
        id: 'cycle-mode',
        label: `Cycle Operating Mode (Current: ${currentMode.toUpperCase()})`,
        description: 'Switch between Work, Study, Coding, Focus, and Security modes',
        group: 'Quick Actions',
        run: onCycleMode,
      },
      {
        id: 'toggle-mute',
        label: isMuted ? 'Unmute Microphone' : 'Mute Microphone',
        description: 'Toggle local voice input',
        group: 'Quick Actions',
        shortcut: 'Alt+Space',
        run: onToggleMute,
      },
      {
        id: 'new-chat',
        label: 'Clear / Start New Chat Thread',
        description: 'Clear active chat view and return to zero-state studio',
        group: 'Chat',
        run: onClearHistory,
      },
      {
        id: 'open-history',
        label: 'Search Chat History',
        description: 'Browse prior conversation turns',
        group: 'Chat',
        run: () => onSelectPanel('history'),
      },
      {
        id: 'open-memory',
        label: 'Search Memory & Knowledge Matrix',
        description: 'Inspect learned facts, preferences, and associative graph',
        group: 'Memory',
        run: () => onSelectPanel('knowledge_matrix'),
      },
      {
        id: 'open-rules',
        label: 'View Learned Rules',
        description: 'Inspect user-taught behavioral rules',
        group: 'Memory',
        run: () => onSelectPanel('rules'),
      },
      {
        id: 'open-settings',
        label: 'Open Settings & AI Models',
        description: 'Configure local Ollama models, Nemotron cloud tier, and routing policy',
        group: 'Settings',
        run: () => onSelectPanel('settings'),
      },
      {
        id: 'open-shortcuts',
        label: 'Keyboard Shortcuts & Accessibility',
        description: 'View hotkey cheatsheet, reduced motion, and high-contrast focus toggles',
        group: 'Settings',
        shortcut: 'Ctrl+K',
        run: () => setIsShortcutsOpen(true),
      },
      {
        id: 'cycle-density',
        label: `Cycle Chat Density (Current: ${chatDensity})`,
        description: 'Switch between compact, balanced, and spacious transcript density',
        group: 'Settings',
        run: cycleDensity,
      },
      {
        id: 'open-approvals',
        label: 'Open Approvals Center',
        description: 'Review pending Tier 1/2 safety confirmations',
        group: 'System',
        run: () => onSelectPanel('approvals'),
      },
      {
        id: 'open-action-log',
        label: 'Open Security Action Log',
        description: 'Inspect routed model calls, safety tiers, and tool executions',
        group: 'System',
        run: () => onSelectPanel('action_log'),
      },
      {
        id: 'open-dashboard',
        label: 'Open System Dashboard',
        description: 'View hardware telemetry, memory, and diagnostics overview',
        group: 'System',
        run: () => onSelectPanel('dashboard'),
      },
      {
        id: 'open-swarm',
        label: 'Open Swarm Visualizer',
        description: 'Inspect active multi-agent swarm nodes and telemetry',
        group: 'System',
        run: () => onSelectPanel('swarm'),
      },
      {
        id: 'guardian-toggle',
        label: isHalted ? 'Resume Guardian Engine' : 'Trigger Guardian Kill Switch',
        description: isHalted ? 'Clear halt state and resume execution' : 'Immediately halt all tools and streams',
        group: 'System',
        shortcut: 'Ctrl+Alt+Pause',
        run: isHalted ? onResume : onTriggerKillswitch,
      },
    ],
    [splitTelemetry, currentMode, isMuted, chatDensity, isHalted, onCycleMode, onToggleMute, onClearHistory, onSelectPanel, onResume, onTriggerKillswitch]
  );

  const searchSource = useMemo(
    () => ({
      bootstrap: async () => commands,
      search: async (query: string) => {
        const q = query.trim().toLowerCase();
        if (!q) return commands;
        return commands.filter(
          (c) =>
            c.label.toLowerCase().includes(q) ||
            c.description.toLowerCase().includes(q) ||
            c.group.toLowerCase().includes(q)
        );
      },
    }),
    [commands]
  );

  const drawerTitleMap: Record<string, string> = {
    settings: 'Settings & AI Router',
    action_log: 'Security Action Log',
    approvals: 'Approvals Queue',
    swarm: 'Swarm Visualizer',
    dashboard: 'System Dashboard',
    history: 'Conversation History',
    rules: 'Learned Rules',
    live_view: 'Live Browser & Automation View',
    knowledge_matrix: 'Associative Knowledge Matrix',
  };

  return (
    <AppShell
      contentPadding={0}
      sideNav={
        <SideNav
          collapsible
          resizable={{ defaultWidth: 256, minWidth: 200, maxWidth: 340 }}
          header={
            <SideNavHeading
              heading="Phenom AI"
              icon={<NavIcon icon={<Icon icon={SparklesIcon} size="sm" />} />}
              headingHref="#"
            />
          }
          footer={
            <SideNavSection title="Safety & Controls" isHeaderHidden>
              <SideNavItem
                label={`Mode: ${currentMode.toUpperCase()}`}
                icon={BoltIcon}
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  onCycleMode();
                }}
              />
              <SideNavItem
                label={isMuted ? 'Unmute Voice' : 'Mute Voice'}
                icon={isMuted ? SpeakerXMarkIcon : SpeakerWaveIcon}
                href="#"
                onClick={(e) => {
                  e.preventDefault();
                  onToggleMute();
                }}
              />
              <SideNavItem
                label={isHalted ? 'Resume Engine' : 'Guardian Halt'}
                icon={ShieldExclamationIcon}
                href="#"
                endContent={
                  <StatusDot
                    variant={isHalted ? 'error' : isConnected ? 'success' : 'warning'}
                    label={isHalted ? 'Halted' : isConnected ? 'Online' : 'Connecting'}
                  />
                }
                onClick={(e) => {
                  e.preventDefault();
                  if (isHalted) onResume();
                  else onTriggerKillswitch();
                }}
              />
            </SideNavSection>
          }
        >
          <SideNavSection title="Talk">
            <SideNavItem
              label="Sovereign Studio"
              icon={ChatBubbleLeftRightIcon}
              href="#"
              isSelected={!splitTelemetry && activePanel === null}
              onClick={(e) => {
                e.preventDefault();
                setSplitTelemetry(false);
                onSelectPanel(null);
              }}
            />
            <SideNavItem
              label="Command Palette"
              icon={MagnifyingGlassIcon}
              href="#"
              endContent={<Badge label="Ctrl+K" variant="neutral" />}
              onClick={(e) => {
                e.preventDefault();
                setIsPaletteOpen(true);
              }}
            />
          </SideNavSection>

          <Divider />

          <SideNavSection title="Monitor">
            <SideNavItem
              label="Dashboard"
              icon={Squares2X2Icon}
              href="#"
              isSelected={activePanel === 'dashboard'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'dashboard' ? null : 'dashboard');
              }}
            />
            <SideNavItem
              label="Split Telemetry"
              icon={CpuChipIcon}
              href="#"
              isSelected={splitTelemetry}
              onClick={(e) => {
                e.preventDefault();
                setSplitTelemetry((prev) => !prev);
              }}
            />
            <SideNavItem
              label="Swarm Visualizer"
              icon={ShareIcon}
              href="#"
              isSelected={activePanel === 'swarm'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'swarm' ? null : 'swarm');
              }}
            />
          </SideNavSection>

          <Divider />

          <SideNavSection title="Safety">
            <SideNavItem
              label="Approvals"
              icon={ShieldCheckIcon}
              href="#"
              isSelected={activePanel === 'approvals'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'approvals' ? null : 'approvals');
              }}
            />
            <SideNavItem
              label="Action Log"
              icon={ClipboardDocumentListIcon}
              href="#"
              isSelected={activePanel === 'action_log'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'action_log' ? null : 'action_log');
              }}
            />
            <SideNavItem
              label="Learned Rules"
              icon={BoltIcon}
              href="#"
              isSelected={activePanel === 'rules'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'rules' ? null : 'rules');
              }}
            />
          </SideNavSection>

          <Divider />

          <SideNavSection title="Memory & Automation">
            <SideNavItem
              label="Memory Viewer"
              icon={SparklesIcon}
              href="#"
              isSelected={activePanel === 'knowledge_matrix'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'knowledge_matrix' ? null : 'knowledge_matrix');
              }}
            />
            <SideNavItem
              label="Settings"
              icon={Cog6ToothIcon}
              href="#"
              isSelected={activePanel === 'settings'}
              onClick={(e) => {
                e.preventDefault();
                onSelectPanel(activePanel === 'settings' ? null : 'settings');
              }}
            />
            <SideNavItem
              label="Shortcuts & A11y"
              icon={BoltIcon}
              href="#"
              isSelected={isShortcutsOpen}
              onClick={(e) => {
                e.preventDefault();
                setIsShortcutsOpen(true);
              }}
            />
          </SideNavSection>
        </SideNav>
      }
    >
      <Layout
        height="fill"
        header={
          <LayoutHeader
            padding={4}
            style={
              isApprovalsOpen
                ? undefined
                : {
                    background: `radial-gradient(ellipse 65% 110% at 50% 100%, ${ambientColor}14 0%, transparent 72%)`,
                  }
            }
          >
            <VStack gap={2}>
              <div ref={headerRowRef} style={{ width: '100%', minWidth: 0 }}>
                <HStack hAlign="between" vAlign="center" gap={2} wrap="wrap" style={{ width: '100%', minWidth: 0 }}>
                <HStack vAlign="center" gap={2} style={{ flexShrink: 0 }}>
                  <StatusDot
                    variant={isConnected ? 'success' : 'warning'}
                    label={isConnected ? 'ONLINE' : 'OFFLINE'}
                  />
                  <Text weight="semibold" size="sm">
                    {isConnected ? 'ONLINE' : 'OFFLINE'}
                  </Text>
                  <Badge label={currentMode.toUpperCase()} variant="cyan" />
                  {workspaceState?.name && (
                    <Badge label={workspaceState.branch ? `${workspaceState.name}:${workspaceState.branch}` : workspaceState.name} variant="neutral" />
                  )}
                </HStack>

                <HStack vAlign="center" gap={2} wrap="wrap" style={{ minWidth: 0, position: 'relative' }}>
                  <ActiveModelIndicator
                    externalEvent={modelExternalEvent}
                    sendMessage={sendWsMessage}
                  />
                  {messages.length > 0 && !splitTelemetry && (
                    <Button
                      label={orbPinnedOpen ? `Hide Orb (${orbState.toUpperCase()})` : `Orb: ${orbState.toUpperCase()}`}
                      variant="ghost"
                      size="sm"
                      onClick={() => setOrbPinnedOpen((prev) => !prev)}
                    />
                  )}
                  <Button label="Studio" variant="secondary" size="sm" onClick={onToggleVoiceStudio} />
                  <Button label="DAG" variant="secondary" size="sm" onClick={onToggleGoalDAG} />
                  <Button label="Settings" variant="ghost" size="sm" onClick={() => onSelectPanel(activePanel === 'settings' ? null : 'settings')} />

                  {!isCompactHeader ? (
                    <>
                      <Button
                        label={`Density: ${chatDensity}`}
                        variant="ghost"
                        size="sm"
                        onClick={cycleDensity}
                      />
                      <Button label={audioFxMuted ? 'FX Off' : 'FX On'} variant="secondary" size="sm" onClick={onToggleAudioFx} />
                      <Button label="Palette" variant="secondary" size="sm" onClick={() => setIsPaletteOpen(true)} />
                      <Button
                        label={splitTelemetry ? 'Hide Telemetry' : 'Telemetry'}
                        variant="secondary"
                        size="sm"
                        onClick={() => setSplitTelemetry((prev) => !prev)}
                      />
                      <Button
                        label={showWidgetBoard ? 'Hide Widgets' : 'Widgets'}
                        variant="ghost"
                        size="sm"
                        onClick={() => setShowWidgetBoard((prev) => !prev)}
                      />
                    </>
                  ) : (
                    <div style={{ position: 'relative' }}>
                      <Button
                        label="..."
                        aria-label="More header actions"
                        variant="secondary"
                        size="sm"
                        onClick={() => setIsHeaderOverflowOpen((prev) => !prev)}
                      />
                      {isHeaderOverflowOpen && (
                        <Card
                          padding={2}
                          style={{
                            position: 'absolute',
                            top: 'calc(100% + 6px)',
                            right: 0,
                            zIndex: 350,
                            minWidth: 180,
                          }}
                        >
                          <VStack gap={1}>
                            <Button
                              label={`Density: ${chatDensity}`}
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                cycleDensity();
                                setIsHeaderOverflowOpen(false);
                              }}
                            />
                            <Button
                              label={audioFxMuted ? 'FX Off' : 'FX On'}
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                onToggleAudioFx();
                                setIsHeaderOverflowOpen(false);
                              }}
                            />
                            <Button
                              label="Palette"
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setIsPaletteOpen(true);
                                setIsHeaderOverflowOpen(false);
                              }}
                            />
                            <Button
                              label={splitTelemetry ? 'Hide Telemetry' : 'Telemetry'}
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setSplitTelemetry((prev) => !prev);
                                setIsHeaderOverflowOpen(false);
                              }}
                            />
                            <Button
                              label={showWidgetBoard ? 'Hide Widgets' : 'Widgets'}
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setShowWidgetBoard((prev) => !prev);
                                setIsHeaderOverflowOpen(false);
                              }}
                            />
                          </VStack>
                        </Card>
                      )}
                    </div>
                  )}

                  <Button
                    label={isHalted ? 'Resume' : 'Halt'}
                    variant={isHalted ? 'primary' : 'destructive'}
                    size="sm"
                    style={{ flexShrink: 0 }}
                    onClick={isHalted ? onResume : onTriggerKillswitch}
                  />
                </HStack>
              </HStack>
              </div>
              <SystemSentinelStrip />
            </VStack>
          </LayoutHeader>
        }
        content={
          <LayoutContent padding={4} className={isDofBlurred ? 'phenom-dof-blur' : undefined}>
            <HStack gap={4} vAlign="stretch" style={{ height: '100%', minHeight: 0 }}>
              <StackItem style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', height: '100%' }}>
                <VStack gap={3} style={{ height: '100%', minHeight: 0, maxWidth: 900, width: '100%', marginInline: 'auto', paddingBottom: 62 }}>
                  {!splitTelemetry && (messages.length === 0 || orbPinnedOpen) && (
                    <Card variant="muted" padding={2} className="phenom-energy-border phenom-hud-frame">
                      <HudGridBackground>
                        <Orb
                          state={orbState}
                          isShrunk={messages.length > 0}
                          amplitude={amplitude}
                          qualityLevel={reducedMotion ? 'low' : orbQuality}
                          embedded
                        />
                      </HudGridBackground>
                    </Card>
                  )}

                  {showWidgetBoard && <HomeWidgetBoard />}

                  <LiveCaptionsStrip
                    captionText={streamingText || (messages.length > 0 ? messages[messages.length - 1].content : '')}
                    orbState={orbState}
                    amplitude={amplitude}
                  />

                  <ChatBox
                    orbState={orbState}
                    onSendMessage={onSendMessage}
                    onCancelMessage={onCancelMessage}
                    onClearHistory={onClearHistory}
                    onTriggerVoice={onTriggerVoice}
                    streamingText={streamingText}
                    isStreaming={isStreaming}
                    isShrunk={splitTelemetry || activePanel !== null}
                    messages={messages}
                    density={chatDensity}
                    embedded
                  />
                </VStack>
              </StackItem>

              {splitTelemetry && (
                <StackItem style={{ width: 340, flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <Card variant="muted" padding={3}>
                    <VStack gap={3}>
                      <Heading level={4}>Orb & Engine Telemetry</Heading>
                      <Orb
                        state={orbState}
                        isShrunk={false}
                        amplitude={amplitude}
                        qualityLevel={orbQuality}
                        embedded
                      />
                      <Divider />
                      <SystemSentinelStrip />
                      <Divider />
                      <ActivityTimelineStrip
                        workspaceState={workspaceState}
                        currentMode={currentMode}
                      />
                    </VStack>
                  </Card>
                </StackItem>
              )}
            </HStack>
          </LayoutContent>
        }
      />

      <CommandPalette<PaletteCommand>
        isOpen={isPaletteOpen}
        onOpenChange={setIsPaletteOpen}
        searchSource={searchSource}
        label="Phenom Command Palette"
        emptySearchText="No matches — try 'approve', 'mode', or 'memory'."
        onValueChange={(val) => {
          const match = commands.find((c) => c.id === val);
          if (match) {
            setIsPaletteOpen(false);
            match.run();
          }
        }}
        renderItem={(item) => (
          <HStack hAlign="between" vAlign="center" gap={2} style={{ width: '100%' }}>
            <VStack gap={0.5}>
              <Text weight="semibold" size="sm">
                {item.label}
              </Text>
              <Text size="sm" color="secondary">
                {item.description}
              </Text>
            </VStack>
            {item.shortcut && <Kbd keys={item.shortcut} />}
          </HStack>
        )}
      />

      {activePanel && (
        <Drawer
          isOpen={true}
          onOpenChange={(open) => {
            if (!open) onSelectPanel(null);
          }}
          label={drawerTitleMap[activePanel] ?? activePanel}
          side="end"
          width={560}
          padding={4}
        >
          <Suspense fallback={<Text size="sm" color="secondary">Loading panel...</Text>}>
            <div className={isApprovalsOpen ? undefined : 'phenom-panel-enter phenom-panel-materialize'} style={{ height: '100%' }}>
              {renderPanelContent(activePanel)}
            </div>
          </Suspense>
        </Drawer>
      )}

      {!isApprovalsOpen && !reducedMotion && (
        <div className="phenom-load-vignette" aria-hidden="true" />
      )}

      {showSynapseArc && !reducedMotion && (
        <svg
          aria-hidden="true"
          style={{
            position: 'fixed',
            inset: 0,
            width: '100%',
            height: '100%',
            pointerEvents: 'none',
            zIndex: 180,
          }}
        >
          <path
            d="M 240 200 Q 520 90 780 220"
            fill="none"
            stroke={ambientColor}
            strokeWidth="1.5"
            strokeOpacity="0.45"
            strokeDasharray="6 6"
          />
        </svg>
      )}

      <FloatingDock
        orbState={orbState}
        isMuted={isMuted}
        currentMode={currentMode}
        onToggleMic={onToggleMute}
        onCaptureScreenshot={() => onSendMessage('Capture a quick screenshot and describe what is on screen.')}
        onCycleMode={onCycleMode}
        onConfirmKillSwitch={onTriggerKillswitch}
        onOpenLauncher={() => setIsPaletteOpen(true)}
      />

      <Dialog
        isOpen={isShortcutsOpen}
        onOpenChange={setIsShortcutsOpen}
        width={480}
        padding={5}
      >
        <VStack gap={4}>
          <DialogHeader title="Keyboard Shortcuts & Accessibility" />
          <VStack gap={2}>
            <HStack hAlign="between" vAlign="center">
              <Text size="sm">Open Command Palette</Text>
              <Kbd keys="Ctrl+K" />
            </HStack>
            <HStack hAlign="between" vAlign="center">
              <Text size="sm">Spotlight Search</Text>
              <Kbd keys="Alt+Space" />
            </HStack>
            <HStack hAlign="between" vAlign="center">
              <Text size="sm">Close Active Drawer / Modal</Text>
              <Kbd keys="Esc" />
            </HStack>
            <HStack hAlign="between" vAlign="center">
              <Text size="sm">Send Chat Message</Text>
              <Kbd keys="Enter" />
            </HStack>
          </VStack>
          <Divider />
          <VStack gap={3}>
            <Switch
              label="Reduced Motion (Cap Orb LOD)"
              description="Lowers 3D particle density and disables unnecessary transitions"
              value={reducedMotion}
              onChange={setReducedMotion}
            />
            <Switch
              label="High-Contrast Focus Rings"
              description="Emphasizes keyboard focus outlines across all controls"
              value={highContrastFocus}
              onChange={setHighContrastFocus}
            />
            <Switch
              label="Subtle UI Sound Cues (Off by default)"
              description="Soft tone on panel open and Tier-2+ approvals; silent on routine clicks"
              value={uiSoundEnabled}
              onChange={(val) => {
                setUiSoundState(val);
                setUiSoundEnabled(val);
              }}
            />
          </VStack>
        </VStack>
      </Dialog>
    </AppShell>
  );
};
