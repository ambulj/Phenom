import React from 'react';
import { Button, Badge } from '@fluentui/react-components';
import {
  DismissCircleFilled,
  PlayFilled,
  HistoryRegular,
  DocumentBulletListRegular,
  ShieldCheckmarkRegular,
  LightbulbRegular,
  SettingsRegular,
  MicRegular,
  MicOffRegular,
  EyeRegular,
  ClockRegular,
  BriefcaseRegular,
  HatGraduationRegular,
  WeatherMoonRegular,
  WindowAppsRegular,
  SearchRegular,
  CodeRegular,
  BranchForkRegular,
  BotRegular,
  BrainCircuitRegular,
  NavigationRegular,
  DismissRegular,
  CallRegular,
  MailRegular,
  Speaker2Regular
} from '@fluentui/react-icons';
import { OrbState } from '../types/protocol';
import { DeveloperWorkspaceState } from '../types/workspace';
import { WorkspaceStatusPill } from './CyberHUD/WorkspaceStatusPill';

interface HeaderBarProps {
  orbState: OrbState;
  activePanel: string | null;
  onSelectPanel: (panel: string | null) => void;
  onTriggerKillswitch: () => void;
  onResume: () => void;
  isConnected: boolean;
  isMuted?: boolean;
  onToggleMute?: () => void;
  currentMode?: string;
  onCycleMode?: () => void;
  showMiniOverlay?: boolean;
  onToggleMiniOverlay?: () => void;
  showVoiceStudio?: boolean;
  onToggleVoiceStudio?: () => void;
  showGoalDAG?: boolean;
  onToggleGoalDAG?: () => void;
  audioFxMuted?: boolean;
  onToggleAudioFx?: () => void;
  onOpenPalette?: () => void;
  onToggleConsole?: () => void;
  workspaceState?: DeveloperWorkspaceState | null;
}

export const HeaderBar: React.FC<HeaderBarProps> = ({
  orbState,
  activePanel,
  onSelectPanel,
  onTriggerKillswitch,
  onResume,
  isConnected,
  isMuted = false,
  onToggleMute,
  currentMode = 'work',
  onCycleMode,
  showMiniOverlay = false,
  onToggleMiniOverlay,
  showVoiceStudio = false,
  onToggleVoiceStudio,
  showGoalDAG = false,
  onToggleGoalDAG,
  audioFxMuted = false,
  onToggleAudioFx,
  onOpenPalette,
  onToggleConsole,
  workspaceState
}) => {
  const isHalted = orbState === 'halted';
  const [isMobileMenuOpen, setIsMobileMenuOpen] = React.useState(false);
  const [windowWidth, setWindowWidth] = React.useState(
    typeof window !== 'undefined' ? window.innerWidth : 1200
  );

  React.useEffect(() => {
    const handleResize = () => setWindowWidth(window.innerWidth);
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const isMobile = windowWidth < 1024;

  const handleLogoClick = () => {
    onSelectPanel(null);
    setIsMobileMenuOpen(false);
  };

  const getModeColor = (): "brand" | "danger" | "important" | "informative" | "severe" | "subtle" | "success" | "warning" => {
    switch (currentMode.toLowerCase()) {
      case 'work':
        return 'informative';
      case 'study':
        return 'important';
      case 'chill':
        return 'warning';
      default:
        return 'brand';
    }
  };

  const getModeIcon = () => {
    switch (currentMode.toLowerCase()) {
      case 'work':
        return <BriefcaseRegular />;
      case 'study':
        return <HatGraduationRegular />;
      case 'chill':
        return <WeatherMoonRegular />;
      default:
        return <BriefcaseRegular />;
    }
  };

  return (
    <>
      <header
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '10px 20px',
          borderBottom: '1px solid rgba(0, 82, 255, 0.22)',
          background: 'rgba(13, 17, 26, 0.82)',
          backdropFilter: 'blur(16px)',
          zIndex: 30,
          position: 'relative',
          maxWidth: '100vw',
          overflowX: 'hidden'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          {/* Clickable Logo */}
          <div
            role="button"
            tabIndex={0}
            onClick={handleLogoClick}
            onKeyDown={(e) => {
              if (e.key === 'Enter') handleLogoClick();
            }}
            style={{
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '2px 6px',
              borderRadius: 6,
              transition: 'background 0.2s ease, transform 0.15s ease',
              userSelect: 'none'
            }}
            title="Click to return to Command Center"
          >
            <h1
              style={{
                fontSize: 19,
                fontWeight: 800,
                letterSpacing: '1.2px',
                background: 'linear-gradient(135deg, #0052FF 0%, #337AFF 50%, #CCFF00 100%)',
                WebkitBackgroundClip: 'text',
                WebkitTextFillColor: 'transparent',
                margin: 0
              }}
            >
              ⚡ PHENOM
            </h1>
          </div>

          <Badge
            appearance="tint"
            size="small"
            style={{
              background: isConnected ? 'rgba(204, 255, 0, 0.15)' : 'rgba(239, 68, 68, 0.15)',
              color: isConnected ? '#CCFF00' : '#ef4444',
              border: isConnected ? '1px solid rgba(204, 255, 0, 0.45)' : '1px solid rgba(239, 68, 68, 0.45)',
              fontWeight: 700,
              letterSpacing: '0.5px'
            }}
          >
            {isConnected ? 'ONLINE' : 'OFFLINE'}
          </Badge>

          {!isMobile && (
            <span
              style={{
                fontSize: 11,
                color: '#80b8ff',
                background: 'rgba(0, 82, 255, 0.08)',
                padding: '3px 8px',
                borderRadius: 6,
                border: '1px solid rgba(0, 82, 255, 0.3)',
                fontFamily: 'monospace'
              }}
              title="Local Llama 3 8B model pinned in NVIDIA GPU VRAM"
            >
              CUDA • 8B VRAM
            </span>
          )}

          {!isMobile && <WorkspaceStatusPill workspace={workspaceState || null} />}

          {isHalted && (
            <Badge appearance="filled" color="danger" size="medium">
              GUARDIAN HALTED
            </Badge>
          )}

          {!isMuted && orbState === 'listening' && (
            <Badge
              appearance="filled"
              size="small"
              style={{
                backgroundColor: '#0052FF',
                color: '#ffffff',
                boxShadow: '0 0 10px rgba(0, 82, 255, 0.6)'
              }}
            >
              LISTENING
            </Badge>
          )}

          {/* Mode Switcher Button */}
          <Badge
            appearance="filled"
            color={getModeColor()}
            icon={getModeIcon()}
            size="medium"
            style={{ cursor: 'pointer', textTransform: 'uppercase', fontWeight: 600, fontSize: 11 }}
            onClick={onCycleMode}
            title="Click to switch assistant mode (Work / Study / Chill)"
          >
            {currentMode} MODE
          </Badge>
        </div>

        {/* Desktop Navigation */}
        {!isMobile ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <Button
              appearance={activePanel === 'dashboard' ? 'primary' : 'subtle'}
              icon={<ClockRegular />}
              onClick={() => onSelectPanel(activePanel === 'dashboard' ? null : 'dashboard')}
              title="Open Dashboard & Scheduler"
            >
              Dashboard
            </Button>
            <Button
              appearance={activePanel === 'history' ? 'primary' : 'subtle'}
              icon={<HistoryRegular />}
              onClick={() => onSelectPanel(activePanel === 'history' ? null : 'history')}
            >
              History
            </Button>
            <Button
              appearance={activePanel === 'action_log' ? 'primary' : 'subtle'}
              icon={<ShieldCheckmarkRegular />}
              onClick={() => onSelectPanel(activePanel === 'action_log' ? null : 'action_log')}
            >
              Action Log
            </Button>
            <Button
              appearance={activePanel === 'rules' ? 'primary' : 'subtle'}
              icon={<LightbulbRegular />}
              onClick={() => onSelectPanel(activePanel === 'rules' ? null : 'rules')}
            >
              Learned Rules
            </Button>
            <Button
              appearance={activePanel === 'approvals' ? 'primary' : 'subtle'}
              icon={<DocumentBulletListRegular />}
              onClick={() => onSelectPanel(activePanel === 'approvals' ? null : 'approvals')}
            >
              Approvals
            </Button>
            <Button
              appearance={activePanel === 'settings' ? 'primary' : 'subtle'}
              icon={<SettingsRegular />}
              onClick={() => onSelectPanel(activePanel === 'settings' ? null : 'settings')}
            >
              Settings
            </Button>
            <Button
              appearance={activePanel === 'live_view' ? 'primary' : 'subtle'}
              icon={<EyeRegular />}
              onClick={() => onSelectPanel(activePanel === 'live_view' ? null : 'live_view')}
            >
              Live View
            </Button>
            <Button
              appearance={activePanel === 'swarm' ? 'primary' : 'subtle'}
              icon={<BotRegular />}
              onClick={() => onSelectPanel(activePanel === 'swarm' ? null : 'swarm')}
              title="Open Multi-Agent Swarm Visualizer"
            >
              Swarm
            </Button>
            <Button
              appearance={activePanel === 'knowledge_matrix' ? 'primary' : 'subtle'}
              icon={<BrainCircuitRegular />}
              onClick={() => onSelectPanel(activePanel === 'knowledge_matrix' ? null : 'knowledge_matrix')}
              title="Open Bi-Temporal Knowledge Matrix"
            >
              Matrix
            </Button>
            <Button
              appearance={showMiniOverlay ? 'primary' : 'subtle'}
              icon={<WindowAppsRegular />}
              onClick={onToggleMiniOverlay}
              title="Toggle Mini Overlay widget"
            >
              Overlay
            </Button>
            {onToggleVoiceStudio && (
              <Button
                appearance={showVoiceStudio ? 'primary' : 'subtle'}
                icon={<Speaker2Regular />}
                onClick={onToggleVoiceStudio}
                title="Open Sovereign VoiceStudio (F5-TTS, CosyVoice, Cloner)"
                style={{ color: showVoiceStudio ? '#ffffff' : '#38bdf8' }}
              >
                Studio
              </Button>
            )}
            {onToggleGoalDAG && (
              <Button
                appearance={showGoalDAG ? 'primary' : 'subtle'}
                icon={<BranchForkRegular />}
                onClick={onToggleGoalDAG}
                title="Open Visual Goal DAG (Phase 66-02)"
                style={{ color: showGoalDAG ? '#ffffff' : '#38bdf8' }}
              >
                DAG
              </Button>
            )}
            {onToggleAudioFx && (
              <Button
                appearance="subtle"
                onClick={onToggleAudioFx}
                title="Toggle Procedural Web Audio FX (Phase 66-04)"
                style={{ color: audioFxMuted ? '#64748b' : '#22d3ee', fontSize: 11 }}
              >
                {audioFxMuted ? 'FX Off' : 'FX On'}
              </Button>
            )}
            {onOpenPalette && (
              <Button
                appearance="subtle"
                icon={<SearchRegular />}
                onClick={onOpenPalette}
                style={{ color: '#66a3ff' }}
                title="Command Palette (Alt+Space)"
              >
                Palette
              </Button>
            )}
            {onToggleConsole && (
              <Button
                appearance="subtle"
                icon={<CodeRegular />}
                onClick={onToggleConsole}
                style={{ color: '#ccff00' }}
                title="Streaming Terminal Console (Ctrl+`)"
              >
                Console
              </Button>
            )}
            <Button
              appearance="subtle"
              icon={isMuted ? <MicOffRegular /> : <MicRegular />}
              onClick={onToggleMute}
              style={{ color: isMuted ? '#ef4444' : '#ccff00', fontWeight: 600 }}
              title={isMuted ? 'Unmute microphone' : 'Mute microphone'}
            >
              {isMuted ? 'Muted' : 'Mic Active'}
            </Button>
          </div>
        ) : (
          /* Mobile Hamburger Button */
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Button
              appearance={isMobileMenuOpen ? 'primary' : 'subtle'}
              icon={isMobileMenuOpen ? <DismissRegular /> : <NavigationRegular />}
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              aria-label="Toggle Mobile Navigation Menu"
              style={{ minHeight: 38 }}
            >
              Menu
            </Button>
          </div>
        )}

        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {isHalted ? (
            <Button
              appearance="primary"
              style={{ backgroundColor: '#ccff00', color: '#080B10', fontWeight: 700 }}
              icon={<PlayFilled />}
              onClick={onResume}
            >
              Resume
            </Button>
          ) : (
            <Button
              appearance="primary"
              style={{ backgroundColor: '#ef4444', color: '#fff', fontWeight: 700 }}
              icon={<DismissCircleFilled />}
              onClick={onTriggerKillswitch}
            >
              KILL
            </Button>
          )}
        </div>
      </header>

      {/* Mobile Drawer Overlay */}
      {isMobile && isMobileMenuOpen && (
        <div
          style={{
            position: 'absolute',
            top: 55,
            left: 0,
            right: 0,
            background: 'rgba(8, 11, 16, 0.96)',
            backdropFilter: 'blur(20px)',
            borderBottom: '1px solid rgba(0, 82, 255, 0.35)',
            boxShadow: '0 12px 32px rgba(0, 0, 0, 0.8)',
            zIndex: 40,
            padding: '16px 20px',
            display: 'flex',
            flexDirection: 'column',
            gap: 10,
            maxHeight: 'calc(100vh - 60px)',
            overflowY: 'auto'
          }}
        >
          <div style={{ fontSize: 11, fontWeight: 700, color: '#38bdf8', letterSpacing: '1px', textTransform: 'uppercase' }}>
            Navigation Panels
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <Button
              appearance={activePanel === 'dashboard' ? 'primary' : 'subtle'}
              icon={<ClockRegular />}
              onClick={() => { onSelectPanel('dashboard'); setIsMobileMenuOpen(false); }}
            >
              Dashboard
            </Button>
            <Button
              appearance={activePanel === 'history' ? 'primary' : 'subtle'}
              icon={<HistoryRegular />}
              onClick={() => { onSelectPanel('history'); setIsMobileMenuOpen(false); }}
            >
              History
            </Button>
            <Button
              appearance={activePanel === 'action_log' ? 'primary' : 'subtle'}
              icon={<ShieldCheckmarkRegular />}
              onClick={() => { onSelectPanel('action_log'); setIsMobileMenuOpen(false); }}
            >
              Action Log
            </Button>
            <Button
              appearance={activePanel === 'rules' ? 'primary' : 'subtle'}
              icon={<LightbulbRegular />}
              onClick={() => { onSelectPanel('rules'); setIsMobileMenuOpen(false); }}
            >
              Learned Rules
            </Button>
            <Button
              appearance={activePanel === 'approvals' ? 'primary' : 'subtle'}
              icon={<DocumentBulletListRegular />}
              onClick={() => { onSelectPanel('approvals'); setIsMobileMenuOpen(false); }}
            >
              Approvals
            </Button>
            <Button
              appearance={activePanel === 'settings' ? 'primary' : 'subtle'}
              icon={<SettingsRegular />}
              onClick={() => { onSelectPanel('settings'); setIsMobileMenuOpen(false); }}
            >
              Settings
            </Button>
            <Button
              appearance={activePanel === 'live_view' ? 'primary' : 'subtle'}
              icon={<EyeRegular />}
              onClick={() => { onSelectPanel('live_view'); setIsMobileMenuOpen(false); }}
            >
              Live View
            </Button>
            <Button
              appearance={activePanel === 'swarm' ? 'primary' : 'subtle'}
              icon={<BotRegular />}
              onClick={() => { onSelectPanel('swarm'); setIsMobileMenuOpen(false); }}
            >
              Swarm
            </Button>
            <Button
              appearance={activePanel === 'knowledge_matrix' ? 'primary' : 'subtle'}
              icon={<BrainCircuitRegular />}
              onClick={() => { onSelectPanel('knowledge_matrix'); setIsMobileMenuOpen(false); }}
            >
              Matrix
            </Button>
            <Button
              appearance={showMiniOverlay ? 'primary' : 'subtle'}
              icon={<WindowAppsRegular />}
              onClick={() => { onToggleMiniOverlay?.(); setIsMobileMenuOpen(false); }}
            >
              Overlay
            </Button>
            {onToggleVoiceStudio && (
              <Button
                appearance={showVoiceStudio ? 'primary' : 'subtle'}
                icon={<Speaker2Regular />}
                onClick={() => { onToggleVoiceStudio(); setIsMobileMenuOpen(false); }}
                style={{ color: showVoiceStudio ? '#ffffff' : '#38bdf8' }}
              >
                Studio
              </Button>
            )}
            {onToggleGoalDAG && (
              <Button
                appearance={showGoalDAG ? 'primary' : 'subtle'}
                icon={<BranchForkRegular />}
                onClick={onToggleGoalDAG}
                title="Open Visual Goal DAG (Phase 66-02)"
                style={{ color: showGoalDAG ? '#ffffff' : '#38bdf8' }}
              >
                DAG
              </Button>
            )}
            {onToggleAudioFx && (
              <Button
                appearance="subtle"
                onClick={onToggleAudioFx}
                title="Toggle Procedural Web Audio FX (Phase 66-04)"
                style={{ color: audioFxMuted ? '#64748b' : '#22d3ee', fontSize: 11 }}
              >
                {audioFxMuted ? 'FX Off' : 'FX On'}
              </Button>
            )}
            {onOpenPalette && (
              <Button
                appearance="subtle"
                icon={<SearchRegular />}
                onClick={() => { onOpenPalette(); setIsMobileMenuOpen(false); }}
                style={{ color: '#66a3ff' }}
              >
                Palette
              </Button>
            )}
            {onToggleConsole && (
              <Button
                appearance="subtle"
                icon={<CodeRegular />}
                onClick={() => { onToggleConsole(); setIsMobileMenuOpen(false); }}
                style={{ color: '#ccff00' }}
              >
                Console
              </Button>
            )}
          </div>

          {/* Quick Microphone State */}
          <div style={{ borderTop: '1px solid rgba(255, 255, 255, 0.08)', paddingTop: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: 12, color: '#94a3b8' }}>Voice Microphone:</span>
            <Button
              appearance="subtle"
              icon={isMuted ? <MicOffRegular /> : <MicRegular />}
              onClick={onToggleMute}
              style={{ color: isMuted ? '#ef4444' : '#ccff00', fontWeight: 600 }}
            >
              {isMuted ? 'Unmute Mic' : 'Mute Mic'}
            </Button>
          </div>

          {/* Clickable Phone and Email Contact Links */}
          <div style={{ borderTop: '1px solid rgba(255, 255, 255, 0.08)', paddingTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>
            <a
              href="tel:+18005550199"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                color: '#38bdf8',
                textDecoration: 'none',
                fontSize: 12,
                padding: '6px 8px',
                borderRadius: 4,
                background: 'rgba(56, 189, 248, 0.08)'
              }}
              title="Click to dial emergency assistance hotline"
            >
              <CallRegular style={{ fontSize: 16 }} />
              <span>Emergency Line: +1 (800) 555-0199</span>
            </a>
            <a
              href="mailto:assistant@phenom.local"
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                color: '#a78bfa',
                textDecoration: 'none',
                fontSize: 12,
                padding: '6px 8px',
                borderRadius: 4,
                background: 'rgba(167, 139, 250, 0.08)'
              }}
              title="Click to compose email to Phenom support"
            >
              <MailRegular style={{ fontSize: 16 }} />
              <span>Support: assistant@phenom.local</span>
            </a>
          </div>

          {/* Footer Copyright */}
          <div style={{ fontSize: 11, color: '#64748b', textAlign: 'center', marginTop: 6 }}>
            © 2026 Phenom AI • Sovereign Desktop Assistant • v46.0.0
          </div>
        </div>
      )}
    </>
  );
};
