import React, { Suspense, lazy, useState, useEffect, useRef } from 'react';

import { DeveloperWorkspaceState } from './types/workspace';

import { OrbQualityLevel } from './components/Orb';

import { sanitizeChatText } from './components/ChatBox';

const ConfirmationModal = lazy(() => import('./components/ConfirmationModal').then((m) => ({ default: m.ConfirmationModal })));

const HistoryPanel = lazy(() => import('./components/panels/HistoryPanel').then((m) => ({ default: m.HistoryPanel })));

const ActionLogPanel = lazy(() => import('./components/panels/ActionLogPanel').then((m) => ({ default: m.ActionLogPanel })));

const LearnedRulesPanel = lazy(() => import('./components/panels/LearnedRulesPanel').then((m) => ({ default: m.LearnedRulesPanel })));

const ApprovalsPanel = lazy(() => import('./components/panels/ApprovalsPanel').then((m) => ({ default: m.ApprovalsPanel })));

const SettingsPanel = lazy(() => import('./components/panels/SettingsPanel').then((m) => ({ default: m.SettingsPanel })));

const LiveViewPanel = lazy(() => import('./components/panels/LiveViewPanel').then((m) => ({ default: m.LiveViewPanel })));

const DashboardPanel = lazy(() => import('./components/panels/DashboardPanel').then((m) => ({ default: m.DashboardPanel })));
const SwarmVisualizerPanel = lazy(() => import('./components/panels/SwarmVisualizerPanel').then((m) => ({ default: m.SwarmVisualizerPanel })));
const KnowledgeMatrixPanel = lazy(() => import('./components/panels/KnowledgeMatrixPanel').then((m) => ({ default: m.KnowledgeMatrixPanel })));

const MiniOverlay = lazy(() => import('./components/MiniOverlay').then((m) => ({ default: m.MiniOverlay })));

const FirstRunWizard = lazy(() => import('./components/FirstRunWizard').then((m) => ({ default: m.FirstRunWizard })));

import { ScreenBorderOverlay, ScreenOverlayState, ClickTarget, TickerItem, HudAnnotationItem, AmbientAlertItem } from './components/ScreenBorderOverlay';
import type { GoalDAGData } from './components/CyberHUD/GoalDAGVisualizer3D';
const GoalDAGVisualizer3D = lazy(() => import('./components/CyberHUD/GoalDAGVisualizer3D').then((m) => ({ default: m.GoalDAGVisualizer3D })));
import { tacticalAudioFX } from './utils/tacticalAudioFX';
import { useSpotlightHotkey } from './hooks/useSpotlightHotkey';
import { useBiomeAndAudioFX } from './hooks/useBiomeAndAudioFX';

import { OrbState, ConfirmRequestPayload, LearnedRuleItem } from './types/protocol';
import { PhenomStudioShell } from './components/Redesign/PhenomStudioShell';
import { BootSequenceOverlay } from './components/Redesign/BootSequenceOverlay';
import { HoloLoader } from './components/Redesign/HoloPrimitives';
import { OrbWindow } from './components/OrbWindow';

const HumanTakeoverBanner = lazy(() => import('./components/CyberHUD/HumanTakeoverBanner').then((m) => ({ default: m.HumanTakeoverBanner })));
const MediaPlayerHUD = lazy(() => import('./components/CyberHUD/MediaPlayerHUD').then((m) => ({ default: m.MediaPlayerHUD })));
const WindowTilerHUD = lazy(() => import('./components/CyberHUD/WindowTilerHUD').then((m) => ({ default: m.WindowTilerHUD })));
const VoicePersonaHUD = lazy(() => import('./components/CyberHUD/VoicePersonaHUD').then((m) => ({ default: m.VoicePersonaHUD })));
const ContextStreamHUD = lazy(() => import('./components/CyberHUD/ContextStreamHUD').then((m) => ({ default: m.ContextStreamHUD })));
const TelegramCompanionHUD = lazy(() => import('./components/CyberHUD/TelegramCompanionHUD').then((m) => ({ default: m.TelegramCompanionHUD })));
const DocumentSynthesisHUD = lazy(() => import('./components/CyberHUD/DocumentSynthesisHUD').then((m) => ({ default: m.DocumentSynthesisHUD })));
const BrowserOperatorHUD = lazy(() => import('./components/CyberHUD/BrowserOperatorHUD').then((m) => ({ default: m.BrowserOperatorHUD })));
const ScreenVisionHUD = lazy(() => import('./components/CyberHUD/ScreenVisionHUD').then((m) => ({ default: m.ScreenVisionHUD })));
const ProactiveSchedulerHUD = lazy(() => import('./components/CyberHUD/ProactiveSchedulerHUD').then((m) => ({ default: m.ProactiveSchedulerHUD })));
const AssociativeMemoryHUD = lazy(() => import('./components/CyberHUD/AssociativeMemoryHUD').then((m) => ({ default: m.AssociativeMemoryHUD })));
const WorkspaceCodeHUD = lazy(() => import('./components/CyberHUD/WorkspaceCodeHUD').then((m) => ({ default: m.WorkspaceCodeHUD })));
const KnowledgeCanvasHUD = lazy(() => import('./components/CyberHUD/KnowledgeCanvasHUD').then((m) => ({ default: m.KnowledgeCanvasHUD })));
const MultimodalFusionHUD = lazy(() => import('./components/CyberHUD/MultimodalFusionHUD').then((m) => ({ default: m.MultimodalFusionHUD })));
const MacroWorkflowHUD = lazy(() => import('./components/CyberHUD/MacroWorkflowHUD').then((m) => ({ default: m.MacroWorkflowHUD })));
const ClipboardLoomHUD = lazy(() => import('./components/CyberHUD/ClipboardLoomHUD').then((m) => ({ default: m.ClipboardLoomHUD })));
const TelegramMeshHUD = lazy(() => import('./components/CyberHUD/TelegramMeshHUD').then((m) => ({ default: m.TelegramMeshHUD })));
const AdaptiveVoicePersonaHUD = lazy(() => import('./components/CyberHUD/AdaptiveVoicePersonaHUD').then((m) => ({ default: m.AdaptiveVoicePersonaHUD })));
const SwarmOrchestratorHUD = lazy(() => import('./components/CyberHUD/SwarmOrchestratorHUD').then((m) => ({ default: m.SwarmOrchestratorHUD })));
const TemporalReasoningHUD = lazy(() => import('./components/CyberHUD/TemporalReasoningHUD').then((m) => ({ default: m.TemporalReasoningHUD })));
const SpatialLayoutHUD = lazy(() => import('./components/CyberHUD/SpatialLayoutHUD').then((m) => ({ default: m.SpatialLayoutHUD })));
const AmbientIntelligenceHUD = lazy(() => import('./components/CyberHUD/AmbientIntelligenceHUD').then((m) => ({ default: m.AmbientIntelligenceHUD })));
const MetacognitiveReflectorHUD = lazy(() => import('./components/CyberHUD/MetacognitiveReflectorHUD').then((m) => ({ default: m.MetacognitiveReflectorHUD })));
const LoRAAdapterHubHUD = lazy(() => import('./components/CyberHUD/LoRAAdapterHubHUD').then((m) => ({ default: m.LoRAAdapterHubHUD })));
const VoiceCodeSynapseHUD = lazy(() => import('./components/CyberHUD/VoiceCodeSynapseHUD').then((m) => ({ default: m.VoiceCodeSynapseHUD })));
const PredictiveTaskHubHUD = lazy(() => import('./components/CyberHUD/PredictiveTaskHubHUD').then((m) => ({ default: m.PredictiveTaskHubHUD })));
const SelfHealingKernelHUD = lazy(() => import('./components/CyberHUD/SelfHealingKernelHUD').then((m) => ({ default: m.SelfHealingKernelHUD })));
const SandboxExecutionJailHUD = lazy(() => import('./components/CyberHUD/SandboxExecutionJailHUD').then((m) => ({ default: m.SandboxExecutionJailHUD })));
const SpatialVoiceSynapseHUD = lazy(() => import('./components/CyberHUD/SpatialVoiceSynapseHUD').then((m) => ({ default: m.SpatialVoiceSynapseHUD })));
const ResourceGovernorHUD = lazy(() => import('./components/CyberHUD/ResourceGovernorHUD').then((m) => ({ default: m.ResourceGovernorHUD })));
const ScreenGroundingHUD = lazy(() => import('./components/CyberHUD/ScreenGroundingHUD').then((m) => ({ default: m.ScreenGroundingHUD })));
const GuiActionPlayerHUD = lazy(() => import('./components/CyberHUD/GuiActionPlayerHUD').then((m) => ({ default: m.GuiActionPlayerHUD })));
const CrossAppWorkflowHUD = lazy(() => import('./components/CyberHUD/CrossAppWorkflowHUD').then((m) => ({ default: m.CrossAppWorkflowHUD })));
const DesktopWatchdogHUD = lazy(() => import('./components/CyberHUD/DesktopWatchdogHUD').then((m) => ({ default: m.DesktopWatchdogHUD })));
const MemoryConsolidationHUD = lazy(() => import('./components/CyberHUD/MemoryConsolidationHUD').then((m) => ({ default: m.MemoryConsolidationHUD })));
const EpistemicBeliefNetworkHUD = lazy(() => import('./components/CyberHUD/EpistemicBeliefNetworkHUD').then((m) => ({ default: m.EpistemicBeliefNetworkHUD })));
const WorldModelSimulatorHUD = lazy(() => import('./components/CyberHUD/WorldModelSimulatorHUD').then((m) => ({ default: m.WorldModelSimulatorHUD })));
const CognitiveLoadBalancerHUD = lazy(() => import('./components/CyberHUD/CognitiveLoadBalancerHUD').then((m) => ({ default: m.CognitiveLoadBalancerHUD })));
const AgentSwarmMeshHUD = lazy(() => import('./components/CyberHUD/AgentSwarmMeshHUD').then((m) => ({ default: m.AgentSwarmMeshHUD })));
const TaskAuctionProtocolHUD = lazy(() => import('./components/CyberHUD/TaskAuctionProtocolHUD').then((m) => ({ default: m.TaskAuctionProtocolHUD })));
const SwarmConsensusCRDTHUD = lazy(() => import('./components/CyberHUD/SwarmConsensusCRDTHUD').then((m) => ({ default: m.SwarmConsensusCRDTHUD })));
const SwarmWatchdogArbiterHUD = lazy(() => import('./components/CyberHUD/SwarmWatchdogArbiterHUD').then((m) => ({ default: m.SwarmWatchdogArbiterHUD })));
const GoalDecompositionTreeHUD = lazy(() => import('./components/CyberHUD/GoalDecompositionTreeHUD').then((m) => ({ default: m.GoalDecompositionTreeHUD })));
const AdaptiveBranchPlannerHUD = lazy(() => import('./components/CyberHUD/AdaptiveBranchPlannerHUD').then((m) => ({ default: m.AdaptiveBranchPlannerHUD })));
const SelfHealingOrchestratorHUD = lazy(() => import('./components/CyberHUD/SelfHealingOrchestratorHUD').then((m) => ({ default: m.SelfHealingOrchestratorHUD })));
const ExecutionStreamShieldHUD = lazy(() => import('./components/CyberHUD/ExecutionStreamShieldHUD').then((m) => ({ default: m.ExecutionStreamShieldHUD })));
const SafetyTierMatrixHUD = lazy(() => import('./components/CyberHUD/SafetyTierMatrixHUD').then((m) => ({ default: m.SafetyTierMatrixHUD })));
const VoiceConfirmationHUD = lazy(() => import('./components/CyberHUD/VoiceConfirmationHUD').then((m) => ({ default: m.VoiceConfirmationHUD })));
const SilentActivityMonitorHUD = lazy(() => import('./components/CyberHUD/SilentActivityMonitorHUD').then((m) => ({ default: m.SilentActivityMonitorHUD })));
const ScreenIntelligenceHUD = lazy(() => import('./components/CyberHUD/ScreenIntelligenceHUD').then((m) => ({ default: m.ScreenIntelligenceHUD })));
const MultiAgentSwarmHUD = lazy(() => import('./components/CyberHUD/MultiAgentSwarmHUD').then((m) => ({ default: m.MultiAgentSwarmHUD })));
const FullDuplexVoiceHUD = lazy(() => import('./components/CyberHUD/FullDuplexVoiceHUD').then((m) => ({ default: m.FullDuplexVoiceHUD })));
const AmbientCompanionHUD = lazy(() => import('./components/CyberHUD/AmbientCompanionHUD').then((m) => ({ default: m.AmbientCompanionHUD })));
const VisionActionGroundingHUD = lazy(() => import('./components/CyberHUD/VisionActionGroundingHUD').then((m) => ({ default: m.VisionActionGroundingHUD })));
const ExpressiveVoiceHUD = lazy(() => import('./components/CyberHUD/ExpressiveVoiceHUD').then((m) => ({ default: m.ExpressiveVoiceHUD })));
const TemporalKnowledgeGraphHUD = lazy(() => import('./components/CyberHUD/TemporalKnowledgeGraphHUD').then((m) => ({ default: m.TemporalKnowledgeGraphHUD })));
const WorkspaceSelfHealingHUD = lazy(() => import('./components/CyberHUD/WorkspaceSelfHealingHUD').then((m) => ({ default: m.WorkspaceSelfHealingHUD })));
const WorkflowOrchestratorHUD = lazy(() => import('./components/CyberHUD/WorkflowOrchestratorHUD').then((m) => ({ default: m.WorkflowOrchestratorHUD })));
const ToolFoundryHUD = lazy(() => import('./components/CyberHUD/ToolFoundryHUD').then((m) => ({ default: m.ToolFoundryHUD })));
const SensoryPresenceHUD = lazy(() => import('./components/CyberHUD/SensoryPresenceHUD').then((m) => ({ default: m.SensoryPresenceHUD })));
const VoiceStudioHUD = lazy(() => import('./components/CyberHUD/VoiceStudioHUD').then((m) => ({ default: m.VoiceStudioHUD })));
const SpatialWorkspaceHUD = lazy(() => import('./components/CyberHUD/SpatialWorkspaceHUD').then((m) => ({ default: m.SpatialWorkspaceHUD })));
import { ToastNotificationHUD, ToastMessage, ToastType } from './components/CyberHUD/ToastNotificationHUD';
const NotFoundFallback = lazy(() => import('./components/CyberHUD/NotFoundFallback').then((m) => ({ default: m.NotFoundFallback })));
const CyberCommandCenterHUD = lazy(() => import('./components/CyberHUD/CyberCommandCenterHUD').then((m) => ({ default: m.CyberCommandCenterHUD })));
const WorkflowBatchApprovalCard = lazy(() => import('./components/CyberHUD/WorkflowBatchApprovalCard').then((m) => ({ default: m.WorkflowBatchApprovalCard })));
const DataPipeDiffPreviewCard = lazy(() => import('./components/CyberHUD/DataPipeDiffPreviewCard').then((m) => ({ default: m.DataPipeDiffPreviewCard })));
const WorkflowHandoffCard = lazy(() => import('./components/CyberHUD/WorkflowHandoffCard').then((m) => ({ default: m.WorkflowHandoffCard })));
const ReflexRadarOverlay = lazy(() => import('./components/CyberHUD/ReflexRadarOverlay').then((m) => ({ default: m.ReflexRadarOverlay })));
const SpatialAudioHUD = lazy(() => import('./components/CyberHUD/SpatialAudioHUD').then((m) => ({ default: m.SpatialAudioHUD })));
const SwarmRefactorHUD = lazy(() => import('./components/CyberHUD/SwarmRefactorHUD').then((m) => ({ default: m.SwarmRefactorHUD })));
const SpotlightSearchModal = lazy(() => import('./components/CyberHUD/SpotlightSearchModal').then((m) => ({ default: m.SpotlightSearchModal })));
const BrowserRadarHUD = lazy(() => import('./components/CyberHUD/BrowserRadarHUD').then((m) => ({ default: m.BrowserRadarHUD })));
const DesktopVisionHUD = lazy(() => import('./components/CyberHUD/DesktopVisionHUD').then((m) => ({ default: m.DesktopVisionHUD })));
const ContextFusionHUD = lazy(() => import('./components/CyberHUD/ContextFusionHUD').then((m) => ({ default: m.ContextFusionHUD })));
const AudioEnvironmentHUD = lazy(() => import('./components/CyberHUD/AudioEnvironmentHUD').then((m) => ({ default: m.AudioEnvironmentHUD })));
const SystemSentinelHUD = lazy(() => import('./components/CyberHUD/SystemSentinelHUD').then((m) => ({ default: m.SystemSentinelHUD })));
const GoalModePanel = lazy(() => import('./components/GoalMode/GoalModePanel').then((m) => ({ default: m.GoalModePanel })));
import { ProactiveBanner, ProactiveSuggestionItem } from './components/Copilot/ProactiveBanner';

import { AutomationTakeoverPromptPayload } from './types/protocol';



export const App: React.FC = () => {
  // If loaded as floating Orb window (Task 6E.1)
  if (typeof window !== 'undefined' && window.location.hash === '#/orb') {
    return <OrbWindow />;
  }

  const [showFirstRun, setShowFirstRun] = useState<boolean>(() => {
    if (typeof window !== 'undefined') {
      if ((window as any).phenom?.isFirstRunDone?.()) return false;
      if (localStorage.getItem('phenom_first_run_done') === 'true') return false;
      return true; // Fixed: was unreachable (Task 6E.9)
    }
    return false;
  });

  const [orbState, setOrbState] = useState<OrbState>('idle');

  const [orbQuality, setOrbQuality] = useState<OrbQualityLevel>('high');

  const [isConnected, setIsConnected] = useState<boolean>(false);

  const [activePanel, setActivePanel] = useState<string | null>(null);

  const [streamingText, setStreamingText] = useState<string>('');

  const [isStreaming, setIsStreaming] = useState<boolean>(false);

  const [confirmRequest, setConfirmRequest] = useState<ConfirmRequestPayload | null>(null);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const lastToastAtRef = useRef<Record<string, number>>({});

  const addToast = (type: ToastType, title: string, message?: string, durationMs?: number) => {
    const key = `${type}|${title}|${message || ''}`;
    const now = Date.now();
    if (now - (lastToastAtRef.current[key] || 0) < 3000) {
      return;
    }
    lastToastAtRef.current[key] = now;
    const id = `toast_${now}_${Math.random().toString(36).substr(2, 5)}`;
    setToasts((prev) => {
      if (prev.some((t) => t.type === type && t.title === title && t.message === message)) {
        return prev;
      }
      return [...prev, { id, type, title, message, durationMs }];
    });
  };

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const [learnedRules, setLearnedRules] = useState<LearnedRuleItem[]>([]);

  const [historyMessages, setHistoryMessages] = useState<Array<{ id: string; role: string; content: string }>>([]);

  const [ambientAlerts, setAmbientAlerts] = useState<AmbientAlertItem[]>([]);
  const [workspaceState, setWorkspaceState] = useState<DeveloperWorkspaceState | null>(null);



  // Voice State (Phase 2)

  const [isMuted, setIsMuted] = useState<boolean>(false);

  const [amplitude, setAmplitude] = useState<number>(0);

  const [wakePhrase, setWakePhrase] = useState<string>('hey_jarvis');

  const [hotkeys, setHotkeys] = useState<Record<string, string>>({

    push_to_talk: 'alt+space',

    toggle_phenom: 'ctrl+alt+p',

    kill_switch: 'ctrl+alt+pause'

  });

  const [hotkeyError, setHotkeyError] = useState<string | null>(null);



  // Automation & Screen State (Phase 3)

  const [liveFrame, setLiveFrame] = useState<string | null>(null);

  const [takeoverPrompt, setTakeoverPrompt] = useState<string | null>(null);

  const [takeoverPayload, setTakeoverPayload] = useState<AutomationTakeoverPromptPayload | null>(null);

  const [screenOverlayState, setScreenOverlayState] = useState<ScreenOverlayState>({ state: 'idle' });

  const [clickTarget, setClickTarget] = useState<ClickTarget | null>(null);

  const [tickerItems, setTickerItems] = useState<TickerItem[]>([]);

  const [hudAnnotations, setHudAnnotations] = useState<HudAnnotationItem[]>([]);



  // Modes, Scheduler, & Watchlist State (Phase 5)

  const [currentMode, setCurrentMode] = useState<string>('work');

  const [scheduledJobs, setScheduledJobs] = useState<any[]>([]);

  const [watchlistItems, setWatchlistItems] = useState<any[]>([]);

  const [showMiniOverlay, setShowMiniOverlay] = useState<boolean>(false);
  const [showMediaPlayer, setShowMediaPlayer] = useState<boolean>(false);
  const [mediaExternalEvent, setMediaExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showWindowTiler, setShowWindowTiler] = useState<boolean>(false);
  const [windowTilerExternalEvent, setWindowTilerExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [modelExternalEvent, setModelExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showVoicePersona, setShowVoicePersona] = useState<boolean>(false);
  const [voicePersonaExternalEvent, setVoicePersonaExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showContextStream, setShowContextStream] = useState<boolean>(false);
  const [contextStreamExternalEvent, setContextStreamExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showTelegramCompanion, setShowTelegramCompanion] = useState<boolean>(false);
  const [telegramCompanionExternalEvent, setTelegramCompanionExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showDocumentSynthesis, setShowDocumentSynthesis] = useState<boolean>(false);
  const [documentSynthesisExternalEvent, setDocumentSynthesisExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showBrowserOperator, setShowBrowserOperator] = useState<boolean>(false);
  const [browserOperatorExternalEvent, setBrowserOperatorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showScreenVision, setShowScreenVision] = useState<boolean>(false);
  const [screenVisionExternalEvent, setScreenVisionExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showProactiveScheduler, setShowProactiveScheduler] = useState<boolean>(false);
  const [proactiveSchedulerExternalEvent, setProactiveSchedulerExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showAssociativeMemory, setShowAssociativeMemory] = useState<boolean>(false);
  const [showWorkspaceCode, setShowWorkspaceCode] = useState<boolean>(false);
  const [workspaceCodeExternalEvent, setWorkspaceCodeExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showKnowledgeCanvas, setShowKnowledgeCanvas] = useState<boolean>(false);
  const [knowledgeCanvasExternalEvent, setKnowledgeCanvasExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showMultimodalFusion, setShowMultimodalFusion] = useState<boolean>(false);
  const [multimodalFusionExternalEvent, setMultimodalFusionExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showMacroWorkflow, setShowMacroWorkflow] = useState<boolean>(false);
  const [showClipboardLoom, setShowClipboardLoom] = useState<boolean>(false);
  const [macroWorkflowExternalEvent, setMacroWorkflowExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showTelegramMesh, setShowTelegramMesh] = useState<boolean>(false);
  const [telegramMeshExternalEvent, setTelegramMeshExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showAdaptiveVoice, setShowAdaptiveVoice] = useState<boolean>(false);
  const [adaptiveVoiceExternalEvent, setAdaptiveVoiceExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSwarmOrchestrator, setShowSwarmOrchestrator] = useState<boolean>(false);
  const [swarmOrchestratorExternalEvent, setSwarmOrchestratorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showTemporalReasoning, setShowTemporalReasoning] = useState<boolean>(false);
  const [temporalReasoningExternalEvent, setTemporalReasoningExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSpatialLayout, setShowSpatialLayout] = useState<boolean>(false);
  const [spatialLayoutExternalEvent, setSpatialLayoutExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showAmbientIntelligence, setShowAmbientIntelligence] = useState<boolean>(false);
  const [ambientIntelligenceExternalEvent, setAmbientIntelligenceExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showMetacognitiveReflector, setShowMetacognitiveReflector] = useState<boolean>(false);
  const [metacognitiveReflectorExternalEvent, setMetacognitiveReflectorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showLoRAAdapterHub, setShowLoRAAdapterHub] = useState<boolean>(false);
  const [loraAdapterHubExternalEvent, setLoraAdapterHubExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showVoiceCodeSynapse, setShowVoiceCodeSynapse] = useState<boolean>(false);
  const [voiceCodeSynapseExternalEvent, setVoiceCodeSynapseExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showPredictiveTaskHub, setShowPredictiveTaskHub] = useState<boolean>(false);
  const [predictiveTaskHubExternalEvent, setPredictiveTaskHubExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSelfHealingKernel, setShowSelfHealingKernel] = useState<boolean>(false);
  const [selfHealingKernelExternalEvent, setSelfHealingKernelExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSandboxExecutionJail, setShowSandboxExecutionJail] = useState<boolean>(false);
  const [sandboxExecutionJailExternalEvent, setSandboxExecutionJailExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSpatialVoiceSynapse, setShowSpatialVoiceSynapse] = useState<boolean>(false);
  const [spatialVoiceSynapseExternalEvent, setSpatialVoiceSynapseExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showResourceGovernor, setShowResourceGovernor] = useState<boolean>(false);
  const [resourceGovernorExternalEvent, setResourceGovernorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showScreenGrounding, setShowScreenGrounding] = useState<boolean>(false);
  const [screenGroundingExternalEvent, setScreenGroundingExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showGuiActionPlayer, setShowGuiActionPlayer] = useState<boolean>(false);
  const [guiActionPlayerExternalEvent, setGuiActionPlayerExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showCrossAppWorkflow, setShowCrossAppWorkflow] = useState<boolean>(false);
  const [crossAppWorkflowExternalEvent, setCrossAppWorkflowExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showDesktopWatchdog, setShowDesktopWatchdog] = useState<boolean>(false);
  const [desktopWatchdogExternalEvent, setDesktopWatchdogExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showMemoryConsolidation, setShowMemoryConsolidation] = useState<boolean>(false);
  const [memoryConsolidationExternalEvent, setMemoryConsolidationExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showEpistemicBeliefNetwork, setShowEpistemicBeliefNetwork] = useState<boolean>(false);
  const [epistemicBeliefNetworkExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showWorldModelSimulator, setShowWorldModelSimulator] = useState<boolean>(false);
  const [worldModelSimulatorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showCognitiveLoadBalancer, setShowCognitiveLoadBalancer] = useState<boolean>(false);
  const [cognitiveLoadBalancerExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showWorkflowBatchApproval, setShowWorkflowBatchApproval] = useState<boolean>(false);
  const [workflowBatchApprovalExternalEvent, setWorkflowBatchApprovalExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showDiffPreview, setShowDiffPreview] = useState<boolean>(false);
  const [diffPreviewExternalEvent, setDiffPreviewExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showWorkflowHandoff, setShowWorkflowHandoff] = useState<boolean>(false);
  const [workflowHandoffExternalEvent, setWorkflowHandoffExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showReflexRadar, setShowReflexRadar] = useState<boolean>(false);
  const [reflexRadarExternalEvent, setReflexRadarExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSpatialAudioHUD, setShowSpatialAudioHUD] = useState<boolean>(false);
  const [spatialAudioExternalEvent, setSpatialAudioExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSwarmRefactorHUD, setShowSwarmRefactorHUD] = useState<boolean>(false);
  const [swarmRefactorExternalEvent, setSwarmRefactorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSpotlightSearch, setShowSpotlightSearch] = useState<boolean>(false);
  const [spotlightExternalEvent, setSpotlightExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showBrowserRadarHUD, setShowBrowserRadarHUD] = useState<boolean>(false);
  const [browserRadarExternalEvent, setBrowserRadarExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showDesktopVisionHUD, setShowDesktopVisionHUD] = useState<boolean>(false);
  const [desktopVisionExternalEvent, setDesktopVisionExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showContextFusionHUD, setShowContextFusionHUD] = useState<boolean>(false);
  const [contextFusionExternalEvent, setContextFusionExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showAudioEnvironmentHUD, setShowAudioEnvironmentHUD] = useState<boolean>(false);
  const [audioEnvironmentExternalEvent, setAudioEnvironmentExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSystemSentinelHUD, setShowSystemSentinelHUD] = useState<boolean>(false);
  const [systemSentinelExternalEvent, setSystemSentinelExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showGoalModePanel, setShowGoalModePanel] = useState<boolean>(false);
  const [goalModeExternalEvent, setGoalModeExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [copilotSuggestion, setCopilotSuggestion] = useState<ProactiveSuggestionItem | null>(null);
  const [showAgentSwarmMesh, setShowAgentSwarmMesh] = useState<boolean>(false);
  const [agentSwarmMeshExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showTaskAuctionProtocol, setShowTaskAuctionProtocol] = useState<boolean>(false);
  const [taskAuctionProtocolExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSwarmConsensusCRDT, setShowSwarmConsensusCRDT] = useState<boolean>(false);
  const [swarmConsensusCRDTExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSwarmWatchdogArbiter, setShowSwarmWatchdogArbiter] = useState<boolean>(false);
  const [swarmWatchdogArbiterExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showGoalDecompositionTree, setShowGoalDecompositionTree] = useState<boolean>(false);
  const [goalDecompositionTreeExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showAdaptiveBranchPlanner, setShowAdaptiveBranchPlanner] = useState<boolean>(false);
  const [adaptiveBranchPlannerExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSelfHealingOrchestrator, setShowSelfHealingOrchestrator] = useState<boolean>(false);
  const [selfHealingOrchestratorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showExecutionStreamShield, setShowExecutionStreamShield] = useState<boolean>(false);
  const [executionStreamShieldExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSafetyTierMatrix, setShowSafetyTierMatrix] = useState<boolean>(false);
  const [safetyTierMatrixExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showVoiceConfirmation, setShowVoiceConfirmation] = useState<boolean>(false);
  const [voiceConfirmationExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSilentActivityMonitor, setShowSilentActivityMonitor] = useState<boolean>(false);
  const [silentActivityMonitorExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showScreenIntelligence, setShowScreenIntelligence] = useState<boolean>(false);
  const [showMultiAgentSwarm, setShowMultiAgentSwarm] = useState<boolean>(false);
  const [showFullDuplexVoice, setShowFullDuplexVoice] = useState<boolean>(false);
  const [showAmbientCompanion, setShowAmbientCompanion] = useState<boolean>(false);
  const [showVisionActionGrounding, setShowVisionActionGrounding] = useState<boolean>(false);
  const [showExpressiveVoice, setShowExpressiveVoice] = useState<boolean>(false);
  const [showTemporalKnowledgeGraph, setShowTemporalKnowledgeGraph] = useState<boolean>(false);
  const [showWorkspaceSelfHealing, setShowWorkspaceSelfHealing] = useState<boolean>(false);
  const [showWorkflowOrchestrator, setShowWorkflowOrchestrator] = useState<boolean>(false);
  const [showToolFoundry, setShowToolFoundry] = useState<boolean>(false);
  const [showSensoryPresence, setShowSensoryPresence] = useState<boolean>(false);
  const [showVoiceStudio, setShowVoiceStudio] = useState<boolean>(false);
  const [showGoalDAG, setShowGoalDAG] = useState<boolean>(false);
  const [activeGoalDAG, setActiveGoalDAG] = useState<GoalDAGData | null>(null);
  const { audioFxMuted, toggleAudioFx } = useBiomeAndAudioFX();
  const [voiceStudioExternalEvent, setVoiceStudioExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showSpatialWorkspace, setShowSpatialWorkspace] = useState<boolean>(false);
  const [spatialWorkspaceExternalEvent, setSpatialWorkspaceExternalEvent] = useState<{ type: string; payload?: any } | null>(null);
  const [showCyberCommandCenter, setShowCyberCommandCenter] = useState<boolean>(false);
  const [associativeMemoryExternalEvent, setAssociativeMemoryExternalEvent] = useState<{ type: string; payload?: any } | null>(null);



  const wsRef = useRef<WebSocket | null>(null);



  // Initialize WebSocket connection

  useEffect(() => {

    let reconnectTimeout: any;
    let hasOpened = false;



    const connect = async () => {

      let urlToken = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('token') : null;
      let token = window.phenom?.getSessionToken() || urlToken || (typeof window !== 'undefined' ? localStorage.getItem('phenom_session_token') : null);

      if (!token && typeof window !== 'undefined') {
        try {
          const devRes = await fetch('/api/dev-token');
          if (devRes.ok) {
            const devData = await devRes.json();
            if (typeof devData.token === 'string') {
              token = devData.token;
              localStorage.setItem('phenom_session_token', devData.token);
            }
          }
        } catch {
          // Dev token endpoint unavailable
        }
      }

      const protocols = token ? [`phenom.${token}`] : [];

      const ws = new WebSocket('ws://127.0.0.1:8000/ws', protocols);

      wsRef.current = ws;



      ws.onopen = () => {
        hasOpened = true;
        setIsConnected(true);
        addToast('success', 'Neural Link Established', 'Connected to Phenom sovereign local backend.');

      };



      ws.onmessage = (event) => {

        try {

          const msg = JSON.parse(event.data);

          const mtype = msg.type;

          const payload = msg.payload || {};



          if (mtype === 'state.change') {

            setOrbState(payload.state);

          } else if (mtype === 'orb.quality_level') {

            setOrbQuality(payload.quality || 'high');

          } else if (mtype === 'chat.token') {

            setIsStreaming(true);

            setStreamingText((prev) => prev + payload.token);

          } else if (mtype === 'chat.done') {
            setIsStreaming(false);
            setStreamingText('');
            if (payload.full_text) {
              const cleanFull = sanitizeChatText(payload.full_text);
              if (cleanFull) {
                setHistoryMessages((prev) => [
                  ...prev,
                  { id: `hist-${Date.now()}`, role: 'assistant', content: cleanFull }
                ]);
              }
            }

          } else if (mtype === 'chat.cancelled') {

            setIsStreaming(false);

          } else if (mtype === 'confirm.request') {

            setConfirmRequest(payload);

          } else if (mtype === 'rules.updated') {

            setLearnedRules(payload.rules || []);

          } else if (mtype === 'voice.amplitude') {

            setAmplitude(payload.amplitude ?? 0);

          } else if (mtype === 'voice.status') {

            setIsMuted(payload.muted ?? false);

          } else if (mtype === 'hotkeys.result') {

            if (payload.success) {

              setHotkeys(payload.hotkeys || {});

              setHotkeyError(null);

            } else {

              setHotkeyError(payload.error || 'Failed to update hotkey.');

            }

          } else if (mtype === 'browser.frame') {

            setLiveFrame(payload.image_data);

          } else if (mtype === 'screen.overlay_state') {

            setScreenOverlayState(payload);

            if (payload.state === 'success' || payload.state === 'error') {

              setTimeout(() => {

                setScreenOverlayState({ state: 'idle' });

                setTickerItems([]);

              }, 2500);

            }

          } else if (mtype === 'screen.click_highlight') {

            setClickTarget({ x: payload.x, y: payload.y, durationMs: payload.duration_ms || 300 });

            setTimeout(() => setClickTarget(null), payload.duration_ms || 300);

          } else if (mtype === 'vision.annotations') {

            const annos = payload.annotations || [];

            setHudAnnotations(annos);

            const duration = payload.duration_ms || 3000;

            setTimeout(() => {

              setHudAnnotations([]);

            }, duration);

          } else if (mtype === 'vision.clear_annotations') {

            setHudAnnotations([]);

          } else if (mtype === 'screen.action_ticker') {

            setTickerItems((prev) => [...prev.slice(-5), payload]);

          } else if (mtype === 'automation.takeover_prompt') {

            setTakeoverPayload(payload as AutomationTakeoverPromptPayload);

            setTakeoverPrompt(payload.reason || 'User interaction detected during automation.');

            setActivePanel('live_view'); // Automatically surface the Live View with prompt

          } else if (mtype === 'ambient.alert') {
            const alertItem = payload as AmbientAlertItem;
            setAmbientAlerts((prev) => [...prev.slice(-3), alertItem]);
            const autoDismiss = (alertItem.auto_dismiss_seconds || 6) * 1000;
            setTimeout(() => {
              setAmbientAlerts((prev) => prev.filter((a) => a.id !== alertItem.id));
            }, autoDismiss);
          } else if (mtype.startsWith('media.') || mtype.startsWith('MEDIA_')) {
            setMediaExternalEvent({ type: mtype, payload });
            setShowMediaPlayer(true);
          } else if (mtype.startsWith('WINDOW_') || mtype.startsWith('MACRO_')) {
            setWindowTilerExternalEvent({ type: mtype, payload });
            setShowWindowTiler(true);
          } else if (mtype === 'MODEL_ROUTED' || mtype === 'MODEL_ROUTING_OVERRIDE_CHANGED') {
            setModelExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('VOICE_PERSONA_')) {
            setVoicePersonaExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('CONTEXT_')) {
            setContextStreamExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('TELEGRAM_')) {
            setTelegramCompanionExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('DOCUMENT_') || mtype === 'document_generated' || mtype === 'documents_list_update') {
            setDocumentSynthesisExternalEvent({ type: mtype, payload });
            setShowDocumentSynthesis(true);
          } else if (mtype.startsWith('browser.') || mtype.startsWith('BROWSER_')) {
            setBrowserOperatorExternalEvent({ type: mtype, payload });
            setShowBrowserOperator(true);
          } else if (mtype.startsWith('memory.')) {
            setAssociativeMemoryExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('code.')) {
            setWorkspaceCodeExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('obsidian.')) {
            setKnowledgeCanvasExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('fusion.')) {
            setMultimodalFusionExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('workflow.') || mtype.startsWith('macro.')) {
            setMacroWorkflowExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('clipboard.')) {
            if (mtype === 'clipboard.open_loom' || mtype === 'clipboard.item_captured') {
              setShowClipboardLoom(true);
            }
          } else if (mtype.startsWith('voice.')) {
            setVoiceStudioExternalEvent({ type: mtype, payload });
            if (mtype === 'voice.open_studio') {
              setShowVoiceStudio(true);
            }
          } else if (mtype === 'holo_workspace.node_event') {
            setActiveGoalDAG(msg as GoalDAGData);
            setShowGoalDAG(true);
            tacticalAudioFX.playNodeChirp();
          } else if (mtype === 'holo_workspace.theme_biome') {
            const bid = (msg as any)?.biome_id || 'sovereign_default';
            document.documentElement.setAttribute('data-biome', bid);
            if ((msg as any)?.suppress_audio_fx) tacticalAudioFX.setMuted(true);
          } else if (mtype.startsWith('spatial_workspace.')) {
            setSpatialWorkspaceExternalEvent({ type: mtype, payload });
            if (mtype === 'spatial_workspace.open' || mtype === 'spatial_workspace.delta') {
              setShowSpatialWorkspace(true);
            }
          } else if (mtype.startsWith('telegram.mesh') || mtype.startsWith('mesh.')) {
            setTelegramMeshExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('voice.adaptive') || mtype.startsWith('persona.')) {
            setAdaptiveVoiceExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('swarm.dag') || mtype.startsWith('dag.')) {
            setSwarmOrchestratorExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('reasoning.') || mtype.startsWith('temporal.')) {
            setTemporalReasoningExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('spatial.layout') || mtype.startsWith('layout.')) {
            setSpatialLayoutExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('ambient.feed') || mtype.startsWith('ambient.intel')) {
            setAmbientIntelligenceExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('metacognition.') || mtype.startsWith('reflection.')) {
            setMetacognitiveReflectorExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('evolution.') || mtype.startsWith('adapter.')) {
            setLoraAdapterHubExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('synapse.') || mtype.startsWith('code.voice')) {
            setVoiceCodeSynapseExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('predictive.') || mtype.startsWith('anticipation.') || mtype.startsWith('pipelining.')) {
            setPredictiveTaskHubExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('healing.') || mtype.startsWith('diagnostic.') || mtype.startsWith('patch.')) {
            setSelfHealingKernelExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('sandbox.') || mtype.startsWith('jail.') || mtype.startsWith('security.')) {
            setSandboxExecutionJailExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('spatial.voice') || mtype.startsWith('deictic.') || mtype.startsWith('cursor.')) {
            setSpatialVoiceSynapseExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('governor.') || mtype.startsWith('resource.')) {
            setResourceGovernorExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('grounding.') || mtype.startsWith('visual.')) {
            setScreenGroundingExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('actor.') || mtype.startsWith('gui.action')) {
            setGuiActionPlayerExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('WORKFLOW_DIFF_') || mtype.startsWith('workflow_diff.')) {
            setDiffPreviewExternalEvent({ type: mtype, payload });
            setShowDiffPreview(true);
          } else if (mtype.startsWith('WORKFLOW_HANDOFF_') || mtype === 'WORKFLOW_HANDOFF_BRIEFING') {
            setWorkflowHandoffExternalEvent({ type: mtype, payload });
            setShowWorkflowHandoff(true);
          } else if (mtype.startsWith('REFLEX_') || mtype.startsWith('reflex.')) {
            setReflexRadarExternalEvent({ type: mtype, payload });
            setShowReflexRadar(true);
          } else if (mtype.startsWith('SPATIAL_AUDIO_') || mtype === 'SPATIAL_AUDIO_TELEMETRY' || mtype.startsWith('audio.')) {
            setSpatialAudioExternalEvent({ type: mtype, payload });
            setShowSpatialAudioHUD(true);
          } else if (mtype === 'SWARM_REFACTOR_TELEMETRY' || mtype.startsWith('swarm_refactor.')) {
            setSwarmRefactorExternalEvent({ type: mtype, payload });
            setShowSwarmRefactorHUD(true);
          } else if (mtype === 'DESKTOP_SEARCH_TELEMETRY' || mtype.startsWith('spotlight.') || mtype.startsWith('desktop_search.')) {
            setSpotlightExternalEvent({ type: mtype, payload });
            setShowSpotlightSearch(true);
          } else if (mtype === 'BROWSER_RADAR_TELEMETRY' || mtype.startsWith('browser_radar.') || mtype.startsWith('browser_copilot.')) {
            setBrowserRadarExternalEvent({ type: mtype, payload });
            setShowBrowserRadarHUD(true);
          } else if (mtype === 'DESKTOP_VISION_TELEMETRY' || mtype.startsWith('desktop_vision.') || mtype.startsWith('vision_uia.')) {
            setDesktopVisionExternalEvent({ type: mtype, payload });
            setShowDesktopVisionHUD(true);
          } else if (mtype === 'CONTEXT_FUSION_TELEMETRY' || mtype.startsWith('context_interop.') || mtype.startsWith('context_fusion.')) {
            setContextFusionExternalEvent({ type: mtype, payload });
            setShowContextFusionHUD(true);
          } else if (mtype === 'AUDIO_ENVIRONMENT_TELEMETRY' || mtype.startsWith('acoustic.') || mtype.startsWith('audio_environment.')) {
            setAudioEnvironmentExternalEvent({ type: mtype, payload });
            setShowAudioEnvironmentHUD(true);
          } else if (mtype === 'SYSTEM_SENTINEL_TELEMETRY' || mtype.startsWith('sentinel.') || mtype.startsWith('hardware.')) {
            setSystemSentinelExternalEvent({ type: mtype, payload });
            setShowSystemSentinelHUD(true);
          } else if (mtype.startsWith('goal.') || mtype === 'GOAL_STREAM') {
            setGoalModeExternalEvent({ type: mtype, payload });
            setShowGoalModePanel(true);
          } else if (mtype === 'copilot.suggestion') {
            setCopilotSuggestion(payload as ProactiveSuggestionItem);
          } else if (mtype === 'copilot.accepted') {
            setCopilotSuggestion(null);
            setShowGoalModePanel(true);
          } else if (mtype === 'copilot.dismissed') {
            setCopilotSuggestion(null);
          } else if (mtype.startsWith('WORKFLOW_') || mtype.startsWith('workflow_dag.')) {
            setWorkflowBatchApprovalExternalEvent({ type: mtype, payload });
            setShowWorkflowBatchApproval(true);
          } else if (mtype.startsWith('workflow.') || mtype.startsWith('crossapp.') || mtype.startsWith('window.')) {
            setCrossAppWorkflowExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('watchdog.') || mtype.startsWith('incident.') || mtype.startsWith('alert.')) {
            setDesktopWatchdogExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('consolidation.') || mtype.startsWith('memory.graph')) {
            setMemoryConsolidationExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('scheduler.') || mtype.startsWith('proactive.')) {
            setProactiveSchedulerExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('screen.') || mtype.startsWith('gui.') || mtype.startsWith('SCREEN_VISION_')) {
            setScreenVisionExternalEvent({ type: mtype, payload });
          } else if (mtype.startsWith('orb.') || mtype.startsWith('wake.') || mtype.startsWith('whisper.')) {
            if (payload?.state) setOrbState(payload.state);
          } else if (mtype === 'mode.changed') {
            setCurrentMode(payload.mode || 'work');
            setModelExternalEvent({ type: mtype, payload });
          } else if (mtype === 'scheduler.list_result') {

            setScheduledJobs(payload.jobs || []);

          } else if (mtype === 'scheduler.reminder') {

            setHistoryMessages((prev) => [

              ...prev,

              { id: `rem-${Date.now()}`, role: 'assistant', content: `⏰ **Scheduled Reminder:** ${payload.title}` }

            ]);

          } else if (mtype === 'watchlist.list_result') {

            setWatchlistItems(payload.items || []);

          } else if (mtype === 'PROACTIVE_CARD' || mtype === 'proactive.card') {
            const card = payload.card || msg.card || payload;
            if (card?.title) {
              setAmbientAlerts((prev) => [
                ...prev,
                {
                  id: card.id || `card-${Date.now()}`,
                  title: card.title,
                  message: card.description || '',
                  category: 'system',
                  urgency: 'low',
                  timestamp: new Date().toLocaleTimeString()
                }
              ]);
            }
          } else if (mtype === 'DEV_WORKSPACE_UPDATE' || mtype === 'dev.workspace_update') {
            const wsState = payload as DeveloperWorkspaceState;
            setWorkspaceState(wsState);
          } else if (mtype === 'PROACTIVE_ORB_PULSE' || mtype === 'proactive.orb_pulse') {
            setOrbState((prev) => (prev === 'idle' ? 'listening' : prev));
            setTimeout(() => {
              setOrbState((prev) => (prev === 'listening' ? 'idle' : prev));
            }, 3000);

          }

        } catch (e) {

          console.error('Error handling WebSocket message:', e);

        }

      };



      ws.onclose = (event) => {
        setIsConnected(false);
        if (hasOpened) {
          addToast('error', 'Neural Link Severed', 'Attempting automatic reconnection to local backend...');
        }
        if (event.code === 4401 && !token) {
          console.warn('[Phenom] Connection rejected: No session token available.');
          return;
        }
        reconnectTimeout = setTimeout(connect, 2000);
      };



      ws.onerror = () => {

        ws.close();

      };

    };



    connect();



    return () => {

      clearTimeout(reconnectTimeout);

      wsRef.current?.close();

    };

  }, []);



  const handleSendMessage = (text: string) => {

    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      setHistoryMessages((prev) => [
        ...prev,
        { id: `hist-${Date.now()}`, role: 'user', content: text },
        {
          id: `hist-reply-${Date.now()}`,
          role: 'assistant',
          content: `⚠️ **Phenom Backend Offline**\n\nThe UI is currently not connected to the local backend WebSocket (\`ws://127.0.0.1:8000/ws\`).\n\nPlease ensure the Phenom backend is running (\`npm run dev:backend\` or \`python -m uvicorn services.backend.main:app\`). Once connected, the status badge will indicate **ONLINE** and real-time execution will resume.`
        }
      ]);
      return;
    }

    setStreamingText('');

    setIsStreaming(true);

    setHistoryMessages((prev) => [

      ...prev,

      { id: `hist-${Date.now()}`, role: 'user', content: text }

    ]);

    wsRef.current.send(

      JSON.stringify({

        id: `send-${Date.now()}`,

        type: 'chat.send',

        ts: new Date().toISOString(),

        payload: { prompt: text }

      })

    );

  };



  const handleCancelMessage = () => {

    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

    wsRef.current.send(

      JSON.stringify({

        id: `cancel-${Date.now()}`,

        type: 'chat.cancel',

        ts: new Date().toISOString(),

        payload: {}

      })

    );

  };



  const handleConfirmResponse = (decision: 'approved' | 'denied', rememberChoice: boolean) => {

    if (!wsRef.current || !confirmRequest) return;

    wsRef.current.send(

      JSON.stringify({

        id: `conf-reply-${Date.now()}`,

        type: 'confirm.reply',

        ts: new Date().toISOString(),

        payload: {

          request_id: confirmRequest.request_id,

          decision,

          remember_choice: rememberChoice,

          folder_path: confirmRequest.folder_path

        }

      })

    );

    setConfirmRequest(null);

  };



  const handleTriggerKillswitch = () => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `ks-${Date.now()}`,

        type: 'killswitch.trigger',

        ts: new Date().toISOString(),

        payload: {}

      })

    );

  };



  const handleResume = () => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `resume-${Date.now()}`,

        type: 'killswitch.resume',

        ts: new Date().toISOString(),

        payload: {}

      })

    );

  };



  const handleDeleteRule = (id: string) => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `rule-del-${Date.now()}`,

        type: 'rules.delete',

        ts: new Date().toISOString(),

        payload: { rule_id: id }

      })

    );

  };



  const handleEditRule = (id: string, text: string) => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `rule-edit-${Date.now()}`,

        type: 'rules.edit',

        ts: new Date().toISOString(),

        payload: { rule_id: id, rule_text: text }

      })

    );

  };



  // Voice Handlers

  const handleToggleMute = () => {

    if (!wsRef.current) return;

    const newMute = !isMuted;

    setIsMuted(newMute);

    wsRef.current.send(

      JSON.stringify({

        id: `mute-${Date.now()}`,

        type: 'voice.mute',

        ts: new Date().toISOString(),

        payload: { muted: newMute }

      })

    );

  };



  const handleTriggerVoice = () => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `voice-trig-${Date.now()}`,

        type: 'voice.trigger',

        ts: new Date().toISOString(),

        payload: {}

      })

    );

  };



  const handleUpdateHotkey = (action: string, keyCombo: string) => {

    if (!wsRef.current) return;

    setHotkeyError(null);

    wsRef.current.send(

      JSON.stringify({

        id: `hotkey-${Date.now()}`,

        type: 'hotkeys.update',

        ts: new Date().toISOString(),

        payload: { action, key_combo: keyCombo }

      })

    );

  };



  const handleSetWakePhrase = (phrase: string) => {

    setWakePhrase(phrase);

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `wake-${Date.now()}`,

        type: 'settings.update',

        ts: new Date().toISOString(),

        payload: { settings: { wake_phrase: phrase } }

      })

    );

  };



  // Automation Handlers (Phase 3)

  const handleTakeoverDecision = (decision: 'continue' | 'stop', sessionId?: string | null) => {

    if (!wsRef.current) return;

    setTakeoverPrompt(null);
    setTakeoverPayload(null);

    wsRef.current.send(

      JSON.stringify({

        id: `takeover-reply-${Date.now()}`,

        type: 'automation.takeover_reply',

        ts: new Date().toISOString(),

        payload: { decision, session_id: sessionId }

      })

    );

  };



  // Modes & Scheduler Handlers (Phase 5)

  const handleCycleMode = () => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `mode-cycle-${Date.now()}`,

        type: 'mode.cycle',

        ts: new Date().toISOString(),

        payload: {}

      })

    );

  };



  const handleSendWs = (msg: any) => {

    if (!wsRef.current) return;

    wsRef.current.send(

      JSON.stringify({

        id: `ws-${Date.now()}`,

        ts: new Date().toISOString(),

        ...msg

      })

    );

  };



  useSpotlightHotkey(
    () => setShowSpotlightSearch((prev) => !prev),
    handleTriggerVoice
  );






  const renderPanelContent = (panel: string) => {
    switch (panel) {
      case 'dashboard':
        return (
          <DashboardPanel
            onClose={() => setActivePanel(null)}
            onSendWs={handleSendWs}
            scheduledJobs={scheduledJobs}
            watchlistItems={watchlistItems}
          />
        );
      case 'history':
        return <HistoryPanel onClose={() => setActivePanel(null)} messages={historyMessages} />;
      case 'action_log':
        return <ActionLogPanel onClose={() => setActivePanel(null)} />;
      case 'rules':
        return (
          <LearnedRulesPanel
            onClose={() => setActivePanel(null)}
            rules={learnedRules}
            onDeleteRule={handleDeleteRule}
            onEditRule={handleEditRule}
          />
        );
      case 'approvals':
        return <ApprovalsPanel onClose={() => setActivePanel(null)} />;
      case 'settings':
        return (
          <SettingsPanel
            onClose={() => setActivePanel(null)}
            hotkeys={hotkeys}
            onUpdateHotkey={handleUpdateHotkey}
            hotkeyError={hotkeyError}
            wakePhrase={wakePhrase}
            onSetWakePhrase={handleSetWakePhrase}
            isMuted={isMuted}
            onToggleMute={handleToggleMute}
          />
        );
      case 'live_view':
        return (
          <LiveViewPanel
            onClose={() => setActivePanel(null)}
            liveFrame={liveFrame}
            takeoverPrompt={takeoverPrompt}
            onTakeoverDecision={handleTakeoverDecision}
          />
        );
      case 'swarm':
        return (
          <SwarmVisualizerPanel
            onClose={() => setActivePanel(null)}
            onHalt={handleTriggerKillswitch}
          />
        );
      case 'knowledge_matrix':
        return (
          <KnowledgeMatrixPanel
            onClose={() => setActivePanel(null)}
            onEmergencyHalt={handleTriggerKillswitch}
          />
        );
      default:
        return <NotFoundFallback invalidPath={panel} onReturnHome={() => setActivePanel(null)} />;
    }
  };

  return (

    <div style={{ position: 'relative', width: '100vw', height: '100vh', overflow: 'hidden', background: 'var(--color-background-body)' }}>

      <PhenomStudioShell
        orbState={orbState}
        amplitude={amplitude}
        orbQuality={orbQuality}
        isConnected={isConnected}
        isMuted={isMuted}
        currentMode={currentMode}
        activePanel={activePanel}
        onSelectPanel={setActivePanel}
        onTriggerKillswitch={handleTriggerKillswitch}
        onResume={handleResume}
        onToggleMute={handleToggleMute}
        onCycleMode={handleCycleMode}
        onSendMessage={handleSendMessage}
        onCancelMessage={handleCancelMessage}
        onClearHistory={() => setHistoryMessages([])}
        onTriggerVoice={handleTriggerVoice}
        streamingText={streamingText}
        isStreaming={isStreaming}
        messages={historyMessages}
        modelExternalEvent={modelExternalEvent}
        sendWsMessage={(msg) => {
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify(msg));
          }
        }}
        workspaceState={workspaceState}
        onToggleVoiceStudio={() => setShowVoiceStudio((prev) => !prev)}
        onToggleGoalDAG={() => setShowGoalDAG((prev) => !prev)}
        audioFxMuted={audioFxMuted}
        onToggleAudioFx={toggleAudioFx}
        renderPanelContent={renderPanelContent}
      />

      <BootSequenceOverlay />
      <Suspense fallback={<div style={{ position: 'fixed', top: 16, right: 16, zIndex: 450 }}><HoloLoader /></div>}>

      {/* First Run Setup Wizard (Phase 7) */}

      {showFirstRun && (

        <FirstRunWizard onComplete={() => setShowFirstRun(false)} />

      )}



      {/* Confirmation Modal */}

      <ConfirmationModal

        request={confirmRequest}

        onRespond={handleConfirmResponse}

      />



      {/* Embedded Cyber HUD Media Player (MED-01) */}
      {showMediaPlayer && (
        <div style={{ position: 'absolute', bottom: 90, right: 24, zIndex: 120 }}>
          <MediaPlayerHUD
            externalEvent={mediaExternalEvent}
            onClose={() => setShowMediaPlayer(false)}
          />
        </div>
      )}

      {/* Smart Window Tiler & Desktop Macro Dashboard (WIN-01, MAC-01) */}
      {showWindowTiler && (
        <div style={{ position: 'absolute', bottom: 90, left: 24, zIndex: 120 }}>
          <WindowTilerHUD
            externalEvent={windowTilerExternalEvent}
            onClose={() => setShowWindowTiler(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Obsidian Cross-Vault Graph & Dev Canvas (KNG-02, UI-02) */}
      {showKnowledgeCanvas && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <KnowledgeCanvasHUD
            externalEvent={knowledgeCanvasExternalEvent}
            onClose={() => setShowKnowledgeCanvas(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Multimodal Context Fusion & Visual-Semantic Grounding HUD (FUS-01, SAF-01) */}
      {showMultimodalFusion && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <MultimodalFusionHUD
            externalEvent={multimodalFusionExternalEvent}
            onClose={() => setShowMultimodalFusion(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Autonomous Desktop Macro Synthesis & Self-Healing Workflow HUD (MAC-02, AUT-02) */}
      {showMacroWorkflow && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <MacroWorkflowHUD
            externalEvent={macroWorkflowExternalEvent}
            onClose={() => setShowMacroWorkflow(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Sovereign Semantic Clipboard Loom HUD (CLIP-05) */}
      {showClipboardLoom && (
        <ClipboardLoomHUD
          isOpen={showClipboardLoom}
          onClose={() => setShowClipboardLoom(false)}
        />
      )}

      {/* Advanced Bi-Directional Telegram Mobile Command Mesh HUD (TEL-04, REM-02) */}
      {showTelegramMesh && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <TelegramMeshHUD
            externalEvent={telegramMeshExternalEvent}
            onClose={() => setShowTelegramMesh(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Adaptive Low-Latency Neural Voice & Proactive Persona Engine HUD (VOX-05, PER-02) */}
      {showAdaptiveVoice && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <AdaptiveVoicePersonaHUD
            externalEvent={adaptiveVoiceExternalEvent}
            onClose={() => setShowAdaptiveVoice(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Dynamic DAG Swarm Task Orchestrator HUD (SWM-01, AUT-03) */}
      {showSwarmOrchestrator && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '960px', height: '640px', zIndex: 128 }}>
          <SwarmOrchestratorHUD
            externalEvent={swarmOrchestratorExternalEvent}
            onClose={() => setShowSwarmOrchestrator(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Temporal Intent Memory & Counterfactual Reasoning HUD (MEM-03, RSN-01) */}
      {showTemporalReasoning && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <TemporalReasoningHUD
            externalEvent={temporalReasoningExternalEvent}
            onClose={() => setShowTemporalReasoning(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Multi-Display Spatial Holographic Canvas HUD (DSP-01, WIN-03) */}
      {showSpatialLayout && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '940px', height: '620px', zIndex: 128 }}>
          <SpatialLayoutHUD
            externalEvent={spatialLayoutExternalEvent}
            onClose={() => setShowSpatialLayout(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Proactive Ambient Intelligence & Contextual Notification Hub (AMB-02, NOT-02) */}
      {showAmbientIntelligence && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <AmbientIntelligenceHUD
            externalEvent={ambientIntelligenceExternalEvent}
            onClose={() => setShowAmbientIntelligence(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Metacognitive Self-Reflection & Execution Calibration HUD (META-01, COG-01) */}
      {showMetacognitiveReflector && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <MetacognitiveReflectorHUD
            externalEvent={metacognitiveReflectorExternalEvent}
            onClose={() => setShowMetacognitiveReflector(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Autonomous Local Fine-Tuning & Adaptive LoRA Adapter Hub HUD (ADA-01, MOD-02) */}
      {showLoRAAdapterHub && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <LoRAAdapterHubHUD
            externalEvent={loraAdapterHubExternalEvent}
            onClose={() => setShowLoRAAdapterHub(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Spatial Cursor-Voice Intent Synapse HUD (VOX-07, GES-01) */}
      {showSpatialVoiceSynapse && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '840px', height: '620px', zIndex: 132 }}>
          <SpatialVoiceSynapseHUD
            externalEvent={spatialVoiceSynapseExternalEvent}
            onClose={() => setShowSpatialVoiceSynapse(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Predictive Resource Governor HUD (GOV-03, RES-02) */}
      {showResourceGovernor && (
        <ResourceGovernorHUD
          externalEvent={resourceGovernorExternalEvent}
          onClose={() => setShowResourceGovernor(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* GUI Semantic Grounding HUD (ACT-01, VIS-04) */}
      {showScreenGrounding && (
        <ScreenGroundingHUD
          externalEvent={screenGroundingExternalEvent}
          onClose={() => setShowScreenGrounding(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Declarative GUI Action Player HUD (ACT-02, EXEC-03) */}
      {showGuiActionPlayer && (
        <GuiActionPlayerHUD
          externalEvent={guiActionPlayerExternalEvent}
          onClose={() => setShowGuiActionPlayer(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Cross-App Workflow Orchestrator HUD (AUT-05, WIN-02) */}
      {showCrossAppWorkflow && (
        <CrossAppWorkflowHUD
          externalEvent={crossAppWorkflowExternalEvent}
          onClose={() => setShowCrossAppWorkflow(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Desktop Watchdog & Task Interceptor HUD (DOG-01, INT-03) */}
      {showDesktopWatchdog && (
        <DesktopWatchdogHUD
          externalEvent={desktopWatchdogExternalEvent}
          onClose={() => setShowDesktopWatchdog(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Episodic Memory Consolidation HUD (MEM-06, ABS-01) */}
      {showMemoryConsolidation && (
        <MemoryConsolidationHUD
          externalEvent={memoryConsolidationExternalEvent}
          onClose={() => setShowMemoryConsolidation(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Epistemic Belief Network HUD (EPI-01, RES-03) */}
      {showEpistemicBeliefNetwork && (
        <EpistemicBeliefNetworkHUD
          externalEvent={epistemicBeliefNetworkExternalEvent}
          onClose={() => setShowEpistemicBeliefNetwork(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Contextual World-Model Simulator HUD (SIM-01, EVA-02) */}
      {showWorldModelSimulator && (
        <WorldModelSimulatorHUD
          externalEvent={worldModelSimulatorExternalEvent}
          onClose={() => setShowWorldModelSimulator(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Cognitive Load Balancer & Attentional Pacing HUD (COG-03, PAC-01) */}
      {showCognitiveLoadBalancer && (
        <CognitiveLoadBalancerHUD
          externalEvent={cognitiveLoadBalancerExternalEvent}
          onClose={() => setShowCognitiveLoadBalancer(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Agent Swarm Mesh & Specialist Registry HUD (MSH-01, AGT-04) */}
      {showAgentSwarmMesh && (
        <AgentSwarmMeshHUD
          externalEvent={agentSwarmMeshExternalEvent}
          onClose={() => setShowAgentSwarmMesh(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Task Auction & Capability Bidding HUD (AUC-01, BID-02) */}
      {showTaskAuctionProtocol && (
        <TaskAuctionProtocolHUD
          externalEvent={taskAuctionProtocolExternalEvent}
          onClose={() => setShowTaskAuctionProtocol(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Swarm State Consensus & CRDT HUD (CRDT-01, CON-04) */}
      {showSwarmConsensusCRDT && (
        <SwarmConsensusCRDTHUD
          externalEvent={swarmConsensusCRDTExternalEvent}
          onClose={() => setShowSwarmConsensusCRDT(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Byzantine Worker Watchdog & Failover Arbiter HUD (BYZ-01, ARB-02) */}
      {showSwarmWatchdogArbiter && (
        <SwarmWatchdogArbiterHUD
          externalEvent={swarmWatchdogArbiterExternalEvent}
          onClose={() => setShowSwarmWatchdogArbiter(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Goal Decomposition Tree HUD (GOAL-01, TREE-02) */}
      {showGoalDecompositionTree && (
        <GoalDecompositionTreeHUD
          externalEvent={goalDecompositionTreeExternalEvent}
          onClose={() => setShowGoalDecompositionTree(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Adaptive Branch Planner HUD (SPEC-01, PRUN-03) */}
      {showAdaptiveBranchPlanner && (
        <AdaptiveBranchPlannerHUD
          externalEvent={adaptiveBranchPlannerExternalEvent}
          onClose={() => setShowAdaptiveBranchPlanner(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Self-Healing Dynamic Workflow Orchestrator HUD (HEAL-01, ORCH-04) */}
      {showSelfHealingOrchestrator && (
        <SelfHealingOrchestratorHUD
          externalEvent={selfHealingOrchestratorExternalEvent}
          onClose={() => setShowSelfHealingOrchestrator(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Execution Stream Shield & Adaptive Persona HUD (STREAM-01, PERSONA-02) */}
      {showExecutionStreamShield && (
        <ExecutionStreamShieldHUD
          externalEvent={executionStreamShieldExternalEvent}
          onClose={() => setShowExecutionStreamShield(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Safety Tier Matrix & Pragmatic Auto-Execution HUD (TIER-01, AUTO-02) */}
      {showSafetyTierMatrix && (
        <SafetyTierMatrixHUD
          externalEvent={safetyTierMatrixExternalEvent}
          onClose={() => setShowSafetyTierMatrix(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Conversational Voice Confirmation HUD (VOICE-01, CONFIRM-03) */}
      {showVoiceConfirmation && (
        <VoiceConfirmationHUD
          externalEvent={voiceConfirmationExternalEvent}
          onClose={() => setShowVoiceConfirmation(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Silent Activity Monitor & Background Telemetry HUD (HUD-01, MON-04) */}
      {showSilentActivityMonitor && (
        <SilentActivityMonitorHUD
          externalEvent={silentActivityMonitorExternalEvent}
          onClose={() => setShowSilentActivityMonitor(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Real-Time Screen Intelligence & Visual Task Tracker HUD (VIS-01, OCR-02) */}
      {showScreenIntelligence && (
        <ScreenIntelligenceHUD
          onClose={() => setShowScreenIntelligence(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Autonomous Multi-Agent Local Swarm Engine HUD (SWARM-01, AGENT-02) */}
      {showMultiAgentSwarm && (
        <MultiAgentSwarmHUD
          onClose={() => setShowMultiAgentSwarm(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Full-Duplex Conversational Voice & Acoustic Barge-In HUD (VOICE-01, BARGE-02) */}
      {showFullDuplexVoice && (
        <FullDuplexVoiceHUD
          onClose={() => setShowFullDuplexVoice(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Ambient Context Watchdog & Telegram Super-Companion v2 HUD (AMB-01, TEL-02) */}
      {showAmbientCompanion && (
        <AmbientCompanionHUD
          onClose={() => setShowAmbientCompanion(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Vision-Action GUI Grounding & OS-World Windows 11 Automation HUD (ACT-01, GUI-02) */}
      {showVisionActionGrounding && (
        <VisionActionGroundingHUD
          onClose={() => setShowVisionActionGrounding(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Local Expressive Neural Voice Synthesis HUD (VOX-01, EXPR-02) */}
      {showExpressiveVoice && (
        <ExpressiveVoiceHUD
          onClose={() => setShowExpressiveVoice(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Associative Temporal Knowledge Graph HUD (MEM-01, EPISODE-02) */}
      {showTemporalKnowledgeGraph && (
        <TemporalKnowledgeGraphHUD
          onClose={() => setShowTemporalKnowledgeGraph(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Proactive Workspace Self-Healing Daemon HUD (HEAL-01, PATCH-02) */}
      {showWorkspaceSelfHealing && (
        <WorkspaceSelfHealingHUD
          onClose={() => setShowWorkspaceSelfHealing(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Cross-Application Workflow Orchestrator HUD (FLOW-01, CHAIN-02) */}
      {showWorkflowOrchestrator && (
        <WorkflowOrchestratorHUD
          onClose={() => setShowWorkflowOrchestrator(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Dynamic Tool Foundry HUD (TOOL-01, SAND-02) */}
      {showToolFoundry && (
        <ToolFoundryHUD
          onClose={() => setShowToolFoundry(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* CyberHUD Sensory Presence Dashboard (SENSE-01, GEST-02, PROX-01, UI-05.42) */}
      {showSensoryPresence && (
        <SensoryPresenceHUD
          onClose={() => setShowSensoryPresence(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* CyberHUD Voice Acting & Studio Control Room (UI-05.43, CLONE-01, PROSOD-02, MORPH-03) */}
      {showVoiceStudio && (
        <VoiceStudioHUD
          externalEvent={voiceStudioExternalEvent}
          onClose={() => setShowVoiceStudio(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* CyberHUD Spatial Screen Workspace & Visual Document Annotation Sentinel (SPATIAL-05) */}
      {showSpatialWorkspace && (
        <SpatialWorkspaceHUD
          externalEvent={spatialWorkspaceExternalEvent}
          onClose={() => setShowSpatialWorkspace(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Phase 66-02: Interactive Visual Goal DAG (Tree + 3D Force) */}
      {showGoalDAG && (
        <GoalDAGVisualizer3D
          dag={activeGoalDAG}
          isHalted={orbState === 'halted'}
          onClose={() => setShowGoalDAG(false)}
        />
      )}

      {/* Cyber Command Center HUD (Red-Team DAG, Live Packet Interceptor, ESP8266 UART, RTX CUDA Hashcat) */}
      {showCyberCommandCenter && (
        <div style={{ position: 'fixed', top: '50%', left: '50%', transform: 'translate(-50%, -50%)', zIndex: 9999 }}>
          <CyberCommandCenterHUD
            onClose={() => setShowCyberCommandCenter(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Autonomous Workflow DAG Planner & Upfront Batch Approvals (Phase 50-01) */}
      {showWorkflowBatchApproval && (
        <div style={{ position: 'fixed', bottom: 90, right: 24, width: '560px', maxHeight: '80vh', overflowY: 'auto', zIndex: 140 }}>
          <WorkflowBatchApprovalCard
            externalEvent={workflowBatchApprovalExternalEvent}
            onClose={() => setShowWorkflowBatchApproval(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Strict Enclave Sandbox & Taint-Tracked Data Pipes Diff Preview (Phase 50-04) */}
      {showDiffPreview && (
        <div style={{ position: 'fixed', bottom: 90, right: 24, width: '600px', maxHeight: '85vh', overflowY: 'auto', zIndex: 141 }}>
          <DataPipeDiffPreviewCard
            externalEvent={diffPreviewExternalEvent}
            onClose={() => setShowDiffPreview(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Observable Motion Choreography & Dual Handoff Briefing (Phase 50-05) */}
      {showWorkflowHandoff && (
        <div style={{ position: 'fixed', bottom: 90, right: 24, width: '520px', zIndex: 142 }}>
          <WorkflowHandoffCard
            externalEvent={workflowHandoffExternalEvent}
            onClose={() => setShowWorkflowHandoff(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Neural Perception & Active Desktop Reflex Radar (Phase 51-05) */}
      {showReflexRadar && (
        <ReflexRadarOverlay
          externalEvent={reflexRadarExternalEvent}
          onClose={() => setShowReflexRadar(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* Sovereign Embedded Local Speech & Spatial Audio Soundstage HUD (Phase 52-05) */}
      {showSpatialAudioHUD && (
        <SpatialAudioHUD
          externalEvent={spatialAudioExternalEvent}
          onClose={() => setShowSpatialAudioHUD(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* CyberHUD Swarm Mesh Canvas & Refactor HUD (Phase 53-05) */}
      {showSwarmRefactorHUD && (
        <SwarmRefactorHUD
          externalEvent={swarmRefactorExternalEvent}
          onClose={() => setShowSwarmRefactorHUD(false)}
          sendMessage={(msg) => {
            if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
              wsRef.current.send(JSON.stringify(msg));
            }
          }}
        />
      )}

      {/* CyberHUD Spotlight Deep Search Modal (Phase 54-05) */}
      <SpotlightSearchModal
        isOpen={showSpotlightSearch}
        onClose={() => setShowSpotlightSearch(false)}
        externalEvent={spotlightExternalEvent}
        sendMessage={(msg) => {
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify(msg));
          }
        }}
      />

      {/* CyberHUD Browser Radar Card (Phase 55-05) */}
      {showBrowserRadarHUD && (
        <div style={{ position: 'fixed', bottom: 24, right: 24, zIndex: 125 }}>
          <BrowserRadarHUD
            externalEvent={browserRadarExternalEvent}
            onClose={() => setShowBrowserRadarHUD(false)}
            onLaunchHeadful={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'launch_browser_session', args: { mode: 'HEADFUL' } }));
              }
            }}
            onExtractVault={(sessionId) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'extract_page_content_markdown', args: { session_id: sessionId } }));
              }
            }}
            onEmergencyStop={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'guardian_killswitch', reason: 'browser_radar_emergency_stop' }));
              }
            }}
          />
        </div>
      )}

      {/* CyberHUD Desktop Vision & UIA Shield (Phase 56-05) */}
      {showDesktopVisionHUD && (
        <div style={{ position: 'fixed', bottom: 24, left: 24, zIndex: 125 }}>
          <DesktopVisionHUD
            externalEvent={desktopVisionExternalEvent}
            onClose={() => setShowDesktopVisionHUD(false)}
            onPerceiveScreen={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'capture_desktop_perception', args: {} }));
              }
            }}
            onInspectActiveWindow={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'get_active_desktop_window', args: {} }));
              }
            }}
            onToggleWorkflowRecording={(isRec) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                const action = isRec ? 'start_desktop_workflow_recording' : 'stop_desktop_workflow_recording_and_distill';
                wsRef.current.send(JSON.stringify({ type: action, args: {} }));
              }
            }}
            onEmergencyStop={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'guardian_killswitch', reason: 'desktop_vision_emergency_stop' }));
              }
            }}
          />
        </div>
      )}

      {/* CyberHUD Context Fusion & Clipboard Pipeline (Phase 57-05) */}
      {showContextFusionHUD && (
        <div style={{ position: 'fixed', bottom: 24, right: 24, zIndex: 125 }}>
          <ContextFusionHUD
            externalEvent={contextFusionExternalEvent}
            onClose={() => setShowContextFusionHUD(false)}
            onHarvestContext={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'capture_active_context_fusion', args: {} }));
              }
            }}
            onTransformFormat={(format) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'convert_clipboard_format', args: { target_format: format } }));
              }
            }}
            onPipeToActiveApp={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'pipe_data_to_application', args: {} }));
              }
            }}
            onEmergencyStop={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'guardian_killswitch', reason: 'context_fusion_emergency_stop' }));
              }
            }}
          />
        </div>
      )}

      {/* CyberHUD Audio Environment & Acoustic Sentinel (Phase 58-05) */}
      {showAudioEnvironmentHUD && (
        <div style={{ position: 'fixed', top: 90, left: 24, zIndex: 125 }}>
          <AudioEnvironmentHUD
            externalEvent={audioEnvironmentExternalEvent}
            onClose={() => setShowAudioEnvironmentHUD(false)}
            onToggleDucking={(shouldDuck) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                const action = shouldDuck ? 'duck_audio' : 'unduck_audio';
                wsRef.current.send(JSON.stringify({ type: action, args: {} }));
              }
            }}
            onScanEnvironment={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'classify_acoustic_environment', args: {} }));
              }
            }}
            onEmergencyStop={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'guardian_killswitch', reason: 'audio_environment_emergency_stop' }));
              }
            }}
          />
        </div>
      )}

      {/* CyberHUD Sovereign System Sentinel Canvas (Phase 59-05) */}
      {showSystemSentinelHUD && (
        <div style={{ position: 'fixed', top: 90, right: 24, zIndex: 125 }}>
          <SystemSentinelHUD
            externalEvent={systemSentinelExternalEvent}
            onClose={() => setShowSystemSentinelHUD(false)}
            onOptimizeMemory={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({
                  type: 'EXECUTE_TOOL',
                  tool: 'optimize_system_memory',
                  arguments: { reason: 'User requested working set optimization' }
                }));
              }
            }}
            onTerminateProcess={(pid, name) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({
                  type: 'EXECUTE_TOOL',
                  tool: 'terminate_desktop_process',
                  arguments: { pid, process_name: name, force_kill: false }
                }));
              }
            }}
            onEmergencyStop={() => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({ type: 'guardian_killswitch', reason: 'sentinel_hud_emergency_stop' }));
              }
            }}
          />
        </div>
      )}

      {/* ReAct Goal Mode Terminal Panel (Phase 60-03) */}
      {showGoalModePanel && (
        <div style={{ position: 'fixed', top: 90, left: 24, zIndex: 135 }}>
          <GoalModePanel
            externalEvent={goalModeExternalEvent}
            onClose={() => setShowGoalModePanel(false)}
            onCancelGoal={(gId) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify({
                  type: 'goal.cancel',
                  payload: { goal_id: gId }
                }));
              }
            }}
          />
        </div>
      )}

      {/* Proactive Copilot Suggestion Banner (Phase 61-03) */}
      <ProactiveBanner
        suggestion={copilotSuggestion}
        onAccept={(sug) => {
          setCopilotSuggestion(null);
          setShowGoalModePanel(true);
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify({
              type: 'copilot.accept',
              payload: { suggestion_id: sug.suggestion_id, suggestion: sug }
            }));
          }
        }}
        onDismiss={(sugId) => {
          setCopilotSuggestion(null);
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify({
              type: 'copilot.dismiss',
              payload: { suggestion_id: sugId }
            }));
          }
        }}
        onMute={() => {
          setCopilotSuggestion(null);
          if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            wsRef.current.send(JSON.stringify({
              type: 'copilot.mute',
              payload: { duration_sec: 3600 }
            }));
          }
        }}
      />

      {/* Dynamic Micro-Sandbox & AST Jail HUD (SEC-04, ENV-02) */}
      {showSandboxExecutionJail && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '840px', height: '620px', zIndex: 131 }}>
          <SandboxExecutionJailHUD
            externalEvent={sandboxExecutionJailExternalEvent}
            onClose={() => setShowSandboxExecutionJail(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Autonomous Self-Healing Kernel HUD (HEAL-01, SYM-02) */}
      {showSelfHealingKernel && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '840px', height: '620px', zIndex: 130 }}>
          <SelfHealingKernelHUD
            externalEvent={selfHealingKernelExternalEvent}
            onClose={() => setShowSelfHealingKernel(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Predictive Task Anticipation & Ambient Pipelining HUD (PRED-01, AUT-04) */}
      {showPredictiveTaskHub && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '800px', height: '620px', zIndex: 129 }}>
          <PredictiveTaskHubHUD
            externalEvent={predictiveTaskHubExternalEvent}
            onClose={() => setShowPredictiveTaskHub(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Cross-Modal Conversational Workspace Synapse HUD (SYN-01, VOX-06) */}
      {showVoiceCodeSynapse && (
        <div style={{ position: 'absolute', top: 80, left: '50%', transform: 'translateX(-50%)', width: '920px', height: '620px', zIndex: 128 }}>
          <VoiceCodeSynapseHUD
            externalEvent={voiceCodeSynapseExternalEvent}
            onClose={() => setShowVoiceCodeSynapse(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}




      {/* Voice Persona & Dynamic Prosody HUD (VOX-03) */}
      {showVoicePersona && (
        <div style={{ position: 'absolute', bottom: 90, right: showMediaPlayer ? 380 : 24, zIndex: 120 }}>
          <VoicePersonaHUD
            externalEvent={voicePersonaExternalEvent}
            onClose={() => setShowVoicePersona(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Multi-App Context Fusion HUD (CTX-01) */}
      {showContextStream && (
        <div style={{ position: 'absolute', bottom: 90, left: showWindowTiler ? 380 : 24, zIndex: 120 }}>
          <ContextStreamHUD
            externalEvent={contextStreamExternalEvent}
            onClose={() => setShowContextStream(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Telegram Mobile Super-Companion HUD (TEL-02) */}
      {showTelegramCompanion && (
        <div style={{ position: 'absolute', bottom: 90, right: 340, zIndex: 125 }}>
          <TelegramCompanionHUD
            externalEvent={telegramCompanionExternalEvent}
            onClose={() => setShowTelegramCompanion(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Autonomous Document Synthesis HUD (DOC-01, KNG-01) */}
      {showDocumentSynthesis && (
        <div style={{ position: 'absolute', top: 80, right: 24, zIndex: 125 }}>
          <DocumentSynthesisHUD
            externalEvent={documentSynthesisExternalEvent}
            onClose={() => setShowDocumentSynthesis(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* AST Code Intelligence & Symbol HUD (DEV-01) */}
      {showWorkspaceCode && (
        <div style={{ position: 'absolute', top: 90, left: 340, zIndex: 126 }}>
          <WorkspaceCodeHUD
            externalEvent={workspaceCodeExternalEvent}
            onClose={() => setShowWorkspaceCode(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Deep Associative Long-Term Memory HUD (MEM-02, VEC-01) */}
      {showAssociativeMemory && (
        <div style={{ position: 'absolute', top: 90, right: 340, zIndex: 125 }}>
          <AssociativeMemoryHUD
            externalEvent={associativeMemoryExternalEvent}
            onClose={() => setShowAssociativeMemory(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Autonomous Proactive Scheduler HUD (SCH-02, AUT-01) */}
      {showProactiveScheduler && (
        <div style={{ position: 'absolute', bottom: 90, left: 340, zIndex: 125 }}>
          <ProactiveSchedulerHUD
            externalEvent={proactiveSchedulerExternalEvent}
            onClose={() => setShowProactiveScheduler(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Multimodal Screen Vision Viewport HUD (VIS-01, GUI-01) */}
      {showScreenVision && (
        <div style={{ position: 'absolute', top: 90, left: 24, zIndex: 125 }}>
          <ScreenVisionHUD
            externalEvent={screenVisionExternalEvent}
            onClose={() => setShowScreenVision(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Sovereign Autonomous Browser Operator HUD (WEB-02, RES-01) */}
      {showBrowserOperator && (
        <div style={{ position: 'absolute', top: 80, left: 24, zIndex: 125 }}>
          <BrowserOperatorHUD
            externalEvent={browserOperatorExternalEvent}
            onClose={() => setShowBrowserOperator(false)}
            sendMessage={(msg) => {
              if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                wsRef.current.send(JSON.stringify(msg));
              }
            }}
          />
        </div>
      )}

      {/* Canonical 3D Particle Orb lives inside PhenomStudioShell via Orb.tsx */}

      {/* Mini Overlay Widget (Phase 5) */}

      {showMiniOverlay && (

        <MiniOverlay

          orbState={orbState}

          currentMode={currentMode}

          nextScheduledItem={scheduledJobs.length > 0 ? scheduledJobs[0] : null}

          currentTaskName={isStreaming ? 'Replying' : orbState === 'thinking' ? 'Reasoning' : undefined}

          onCycleMode={handleCycleMode}

          onTriggerKillswitch={handleTriggerKillswitch}

          onResume={handleResume}

          onClose={() => setShowMiniOverlay(false)}

        />

      )}



      {/* Legacy Slide-In Side Panel Drawer replaced by Astryx Drawer in PhenomStudioShell */}



      {/* Screen Control Safety Overlay with Neon Amber/Emerald/Ruby Border & Action Ticker */}

      <ScreenBorderOverlay

        overlayState={screenOverlayState}

        clickTarget={clickTarget}

        tickerItems={tickerItems}

        annotations={hudAnnotations}

        ambientAlerts={ambientAlerts}

        onDismissAlert={(id) => setAmbientAlerts((prev) => prev.filter((a) => a.id !== id))}

        onResumeAutomation={() => handleTakeoverDecision('continue')}

        onStopAutomation={() => handleTakeoverDecision('stop')}

      />



      {/* Cyber HUD Floating Human Takeover Alert Banner */}
      {takeoverPayload && (
        <div style={{ position: 'fixed', top: 56, left: '50%', transform: 'translateX(-50%)', zIndex: 10000, width: '92%', maxWidth: 640 }}>
          <HumanTakeoverBanner
            prompt={takeoverPayload}
            onDecision={handleTakeoverDecision}
            onDismiss={() => setTakeoverPayload(null)}
          />
        </div>
      )}

      {/* Real-Time Toast Notification System */}
      <ToastNotificationHUD toasts={toasts} onDismiss={dismissToast} />

      </Suspense>

    </div>

  );

};



export default App;

