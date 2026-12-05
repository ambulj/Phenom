# Phenom — Complete System, UI, Features & Backend Inventory

> Comprehensive, repository-verified map of Phenom's frontend UI, backend services, FastAPI routers, AI model routing, safety controls, and registered tool modules.

---

## 1. Stack Overview

| Layer | Technology / Choice |
| --- | --- |
| **Desktop Shell** | Electron `45.5.0` + React `19.3.1` + Vite `6.0.1` + TypeScript `5.6.3` |
| **Design System** | Astryx (`@astryxdesign/core` `^0.7.17`) with `phenom-obsidian` theme (dark-only, `#0b1120` neutral, `#00e5ff` cyan accent) + `@heroicons/react` + legacy `@fluentui/react-components` |
| **3D Orb** | Three.js (`three@^0.187.0`) adaptive-LOD particle cloud (`Orb.tsx`) |
| **Backend** | Python `3.11` FastAPI + Uvicorn (`127.0.0.1:8000`) + WebSocket `/ws` |
| **Local Inference** | Ollama (`127.0.0.1:11434`): `phenom-jarvis:latest`, `qwen2.5-coder:14b`, `llama3:8b-instruct-q8_0`, `llama3:8b`, `qwen2.5:7b`, `hf.co/tinyopsec/Qwen3.5-4B-Uncensored-Aggressive-GGUF:Q4_K_M` |
| **Cloud Inference** | NVIDIA `build.nvidia.com` (`nvidia/nemotron-3.5-bolt-e4b`, `nvidia/nemotron-4-340b-instruct`, `meta/llama-3.1-70b-instruct`, `meta/llama-3.3-70b-instruct`) |
| **Memory & Vault** | Encrypted SQLite (`services/backend/memory/db.py`), Vector RAG (`vector_store.py`), Obsidian `vault/` |
| **Browser & Automation** | Playwright, Windows UIA (`uia_driver.py`), Desktop Macros, OCR/Vision |
| **Remote** | Telegram Bot (`services/backend/remote/telegram_bot.py`) with PIN lock/unlock & Guardian E-Stop |

---

## 2. Frontend UI (`apps/desktop/src/`)

### 2.1 Theme, Entry & Shell
- **Entry & Theme**:
  - `apps/desktop/src/main.tsx` — Imports `@astryxdesign/core/reset.css`, `@astryxdesign/core/astryx.css`, wraps `<App />` in `<Theme theme={themes[defaultThemeSlug]} mode={themeModes[defaultThemeSlug] ?? 'dark'}>` + `<FluentProvider theme={phenomCyberTheme}>`.
  - `apps/desktop/src/astryx-themes.ts` & `apps/desktop/src/themes/phenom-obsidian/` — Generated Astryx `phenom-obsidian` theme (`dark-only`, `spacing: tight`, `corners: square`, `#00e5ff` accent).
  - `apps/desktop/src/theme.ts` & `apps/desktop/src/theme.css` — Biome CSS variables (`sovereign_default`, `code_cyan`, `gaming_stealth`, `writing_slate`, `halted_crimson`), centered `dialog[open]`, `[data-high-contrast-focus]`, and `[data-reduced-motion]`.
- **Main Application Shell**:
  - `apps/desktop/src/App.tsx` — WebSocket client (`/ws` with session token auth), state orchestration, hotkeys, and modal/HUD mounts.
  - `apps/desktop/src/components/Redesign/PhenomStudioShell.tsx` — Astryx `AppShell` + collapsible/resizable `SideNav`, `LayoutHeader` (`ONLINE`/`OFFLINE` `StatusDot`, mode badge, `ActiveModelIndicator`, `Orb: ...` auto-collapse toggle, `Density: ...` toggle, `Studio`, `DAG`, `FX On/Off`, `Palette`, `Settings`, `Telemetry`, `Halt`/`Resume`, and `<SystemSentinelStrip />`), toggleable **Split Telemetry Cockpit**, Astryx `CommandPalette` (`Ctrl+K` / `Cmd+K`), slide-over Astryx `Drawer`s, and **Keyboard Shortcuts & Accessibility** `Dialog` (`Kbd` keycaps + `Reduced Motion` & `High-Contrast Focus Rings` `Switch`es).
  - `apps/desktop/src/pages/PhenomShell.tsx`, `apps/desktop/src/pages/PhenomChatPage.tsx` — Astryx scaffolded reference templates (`shell-side-nav`, `ai-chat`).

### 2.2 Chat, Orb & Core Modals
- `apps/desktop/src/components/ChatBox.tsx` — Native Astryx `@astryxdesign/core/Chat` (`ChatLayout`, `ChatMessageList`, `ChatMessage`, `ChatMessageBubble`, `Markdown`, `ChatComposer`), zero-state quick-start suggestion chips, `Copy` (with Astryx `useToast`), `Retry`, `Edit`, `Speak`, `Pin`, `Attach file`, `Voice push-to-talk`, `Send message` / `Stop generation`, and scroll-to-bottom button.
- `apps/desktop/src/components/Orb.tsx` — Three.js particle cloud (`15000` / `7500` LOD, embedded `180px` Balanced Studio stage with Smart Auto-Collapse once chat starts).
- `apps/desktop/src/components/OrbWindow.tsx` — Floating mini orb window support.
- `apps/desktop/src/components/ConfirmationModal.tsx` — Astryx `Dialog`, `DialogHeader`, `Card`, `Badge`, `CodeBlock` (raw args), `Switch` (remember per folder), and `Approve`/`Deny` Tier 1–3 safety gate.
- `apps/desktop/src/components/FirstRunWizard.tsx` — 5-step Astryx `Dialog` + `ProgressBar` setup wizard (FastAPI/Ollama checks, NVIDIA/Telegram/Gmail/Calendar credentials, indexed folders, hotkeys).
- `apps/desktop/src/components/MissionPlanModal.tsx`, `MiniOverlay.tsx`, `ScreenBorderOverlay.tsx`, `MarkdownRenderer.tsx`, `HeaderBar.tsx`.

### 2.3 Slide-Over Drawer Panels (`apps/desktop/src/components/panels/`)
All rendered inside `PhenomStudioShell`'s Astryx `<Drawer>`:
- `ActionLogPanel.tsx` — Astryx `Card`/`Badge`/`Button` log viewer with `All Tiers`, `Tier 0`, `Tier 1`, `Tier 2+` filters (`/api/logs`).
- `ApprovalsPanel.tsx` — Folder-scoped remembered approvals viewer (`/api/approvals`).
- `DashboardPanel.tsx` — Astryx `Grid` (`2x2` Hardware & Runtime Telemetry) + collapsible Scheduled Jobs & Watchlist cards.
- `SwarmVisualizerPanel.tsx` — Multi-agent swarm status (`Architect`, `Coder`, `Security Auditor`, `Web Scout`), VRAM `ProgressBar`, Quorum/Signer `Badge`s, Pause/Resume/Halt controls.
- `SettingsPanel.tsx` — 7-tab preferences drawer (`Telegram & Remote`, `AI Models & Router`, `Voice & Persona`, `Guardian & Safety`, `Workspace & Vault`, `Gaming & Performance`, `Diagnostics & Data`) + `DiagnosticsActionsBar.tsx`.
- `HistoryPanel.tsx`, `LearnedRulesPanel.tsx`, `LiveViewPanel.tsx`, `KnowledgeMatrixPanel.tsx`.

### 2.4 CyberHUD, Copilot & GoalMode Components
- **Core HUDs (`apps/desktop/src/components/CyberHUD/`)**:
  - `ActiveModelIndicator.tsx` — Model Routing Pill (`Auto Task-Aware Routing`, `Qwen 2.5 Coder 14B`, `Llama 3 8B Reasoner`, `Qwen 3.5 4B Fast Chat`, plus `KALI / SECURITY (4B Uncensored)` indicator).
  - `SystemSentinelStrip.tsx` — Live CPU/RAM/VRAM/Ollama/Telegram telemetry strip (`/api/system/sentinel-strip`).
  - `SpotlightSearchModal.tsx` — `Alt+Space` Spotlight search & command launcher (`/api/spotlight/search`, `/api/spotlight/execute`).
  - `GoalDAGVisualizer3D.tsx`, `GoalDAGVisualizer.tsx`, `HumanTakeoverBanner.tsx`, `MediaPlayerHUD.tsx`, `WindowTilerHUD.tsx`, `WorkspaceStatusPill.tsx`, `NotFoundFallback.tsx`.
  - Specialized subsystem HUDs (`VoiceStudioHUD.tsx`, `VoicePersonaHUD.tsx`, `FullDuplexVoiceHUD.tsx`, `BrowserRadarHUD.tsx`, `DesktopVisionHUD.tsx`, `ContextFusionHUD.tsx`, `AudioEnvironmentHUD.tsx`, `SystemSentinelHUD.tsx`, `SwarmOrchestratorHUD.tsx`, `SwarmConsensusCRDTHUD.tsx`, `SwarmWatchdogArbiterHUD.tsx`, `TaskAuctionProtocolHUD.tsx`, `AgentSwarmMeshHUD.tsx`, `MacroWorkflowHUD.tsx`, `ClipboardLoomHUD.tsx`, `TelegramMeshHUD.tsx`, `SpatialWorkspaceHUD.tsx`, `VolumetricWorkspaceHUD.tsx`, `NeuroEvolutionDashboard.tsx`, `SafetyTierMatrixHUD.tsx`, `SandboxExecutionJailHUD.tsx`, etc.).
- **Copilot & Goal Mode**: `Copilot/ProactiveBanner.tsx`, `GoalMode/GoalModePanel.tsx`, `GoalMode/GoalHistory.tsx`.
- **Hooks & Utils**: `hooks/useBiomeAndAudioFX.ts`, `hooks/useSpotlightHotkey.ts`, `utils/api.ts`, `utils/tacticalAudioFX.ts`.

---

## 3. Backend Architecture (`services/backend/`)

### 3.1 Entrypoint & Modular FastAPI Routers
- `services/backend/main.py` — FastAPI app, CORS/Origin & Bearer session token auth (`verify_session_token`), WebSocket `/ws` dispatcher (handling `chat.send`, `chat.cancel`, `tool_call` / `set_model_routing_override`, `confirm.reply`, `killswitch.trigger`, `killswitch.resume`, `voice.*`, `hotkeys.update`, `settings.update`, `mode.set`, `mode.cycle`, `scheduler.*`, `watchlist.*`, `spatial_workspace.*`), plus core settings, Telegram, Vault, Workspace, Gaming, Meeting, Safe Mode, Spotlight, Credentials, and Mission endpoints.
- `services/backend/routers/core_ops_router.py` — `/api/logs`, `/api/goals`, `/api/goals/{goal_id}/steps`, `/api/copilot/active`, `/api/copilot/accept`, `/api/macros`, `/api/macros/{name}`, `/api/macros/play`.
- `services/backend/routers/system_router.py` — `/api/ui/biome`, `/api/ui/widgets`, `/api/system/sentinel-strip`, `/api/runtime/profile`, `/api/system/onboarding-readiness`, `/api/system/diagnostics/export`, `/api/system/hardware-benchmark`, `/api/system/security-health`.
- `services/backend/routers/integrations_router.py` — `/api/integrations/preview-card` (Gmail draft / Calendar create Rule 9 previews with Rule 8 HTTP 403 / ValueError HTTP 400 handling), `/api/integrations/vault/sync` (atomic `.bak` Obsidian vault sync with path-traversal protection).
- `services/backend/routers/voice_vision_router.py` — `/api/voice/wake-word/calibrate`, `/api/vision/screen-qa`, `/api/ergonomics/status`, `/api/ergonomics/retention/purge`.
- `services/backend/routers/workflows_router.py` — `/api/workflows/dream-consolidate`, `/api/workflows/repo-poll`, `/api/productivity/generate-doc`, `/api/productivity/workspace-profile`, `/api/productivity/region-ocr`.

### 3.2 AI Routing, Orchestration & Stream Shield
- `services/backend/router/router.py` (`ModelRouter`) — Enforces `privacy_label` (`private` stays local unconditionally), `routing_preference` (`hybrid_auto` | `local_only` | `cloud_preferred` read from `encrypted_db`), `cloud_model`, gaming-mode VRAM protection, and 3,000-word cloud escalation gating.
- `services/backend/router/dynamic_model_router.py` (`DynamicModelRouter`) — Real-time `<0.1ms` intent classifier (`code` → `qwen2.5-coder:14b`, `reasoning` → `llama3:8b-instruct-q8_0`, `chat` → `Qwen3.5-4B`, `security` → specialist uncensored 4B) with `manual_override` lock and WebSocket `MODEL_ROUTED` / `MODEL_ROUTING_OVERRIDE_CHANGED` broadcasts.
- `services/backend/router/privacy.py` — Classifies prompts & context files as `private` vs `shareable`.
- `services/backend/orchestrator/engine.py` (`Orchestrator`) — End-to-end chat loop: direct intent fast-path, context fusion, RAG vector search, Ollama tool calling (`think: False` for `Qwen3.5`/`tinyopsec`, `prompt_needs_tools` casual-chat gate, no-tools retry on leaked JSON), Cloud Nemotron streaming, untrusted-history tagging, and rule learning.
- `services/backend/conversation/stream_sanitizer.py` (`StreamSanitizer`) — Strips tool headers, fenced/raw tool JSON, `{"type":"function",...}` / `{"name":...,"parameters|arguments":{...}}` leaks, lone brace artifacts, and enforces Guardian halt + Rule 8 anti-checkout barrier.

### 3.3 Safety & Governance Layer
- `services/backend/safety/` — `engine.py` (Tier 0–3 execution gate), `guardian.py` (global kill switch `<25ms` SLA), `approvals.py` (folder-scoped approvals), `action_log.py` (immutable audit log), `registry.py` (central tool registry).
- **Permanent Rules Enforced**:
  - Models never invoke tools directly — all calls pass through `safety_engine.execute_tool(...)` with Pydantic schema validation.
  - Rule 7: Recycle bin only (no permanent delete).
  - Rule 8: Payment & checkout impossible by construction (`Rule8ViolationError`).
  - Rule 9: Email drafts only (never send); Calendar create-only.

### 3.4 Domain Subsystems (`services/backend/`)
- **Voice & Acoustics**: `voice/` (Whisper STT, VAD, wake-word, neural/Madhur TTS, barge-in, speaker verification, VoiceStudio), `acoustic/` (scene classifier, audio ducker, teleconference detector), `voice_action/` (voice action kernel).
- **Vision & Spatial**: `vision/` (screen capture, Moondream/Nemotron VLM clients, OCR, GUI action grounder, privacy masker), `spatial/` & `volumetric/` (spatial workspace WS router & canvas manager).
- **Automation & Browser**: `automation/` (goal planner, UIA engine, macro synthesizer/playback, headless worker, human takeover, gaming/meeting modes, swarm manager), `browser/` (Playwright session manager, anti-checkout barrier, DOM extractor, YouTube summarizer, vault distiller), `actions/` & `actor/`.
- **Coding & Self-Healing**: `coding/` (AST parser/validator, diff engine, patch drafter, restricted sandbox, worktree manager, typosquat guard), `healing/`, `sandbox/`.
- **Memory & Knowledge**: `memory/` (`db.py` encrypted SQLite, `vector_store.py`, `vault.py`), `consolidation/`, `cognitive_twin/`, `epistemic/`, `obsidian/`, `rag/`, `search/`.
- **Multi-Agent & Swarm**: `swarm/`, `swarm_compute/`, `orchestration/`, `planning/`, `missions/`, `goals/`, `workflows/`.
- **Remote & Integrations**: `remote/` & `telegram/` (Telegram bot, credentials), `integrations/` (hardened Gmail/Calendar previews, Obsidian vault sync), `triage/` (morning briefing, Gmail/Calendar triage), `productivity/`, `proactive/`, `watchdog/`, `ui/` (`biome_engine.py`, `cyber_widgets.py`).

### 3.5 Tool Modules (`services/backend/tools/`)
Registered in `ToolRegistry` across `170+` tool modules including:
- **Core**: `file_tools.py`, `app_tools.py`, `utility_tools.py`, `memory_tools.py`, `diagnostic_tools.py`, `doctor.py`, `git_tools.py`, `coding_tools.py`, `document_tools.py`
- **Desktop & Browser**: `desktop_macro_tools.py`, `desktop_action_tools.py`, `desktop_screen_tools.py`, `windows_uia_tools.py`, `window_tiler.py`, `browser_operator_tools.py`, `browser_session_tools.py`, `browser_extraction_tools.py`, `browser_safety_barrier_tools.py`
- **Voice & Vision**: `voice_tools.py`, `adaptive_voice_tools.py`, `full_duplex_voice_tools.py`, `streaming_whisper_tools.py`, `wake_word_and_orb_tools.py`, `screen_vision_tools.py`, `offline_vision_tools.py`, `gaze_tracking_tools.py`
- **Memory & Obsidian**: `obsidian_tools.py`, `obsidian_graph_tools.py`, `graph_rag_tools.py`, `hybrid_rag_tools.py`, `temporal_knowledge_graph_tools.py`, `associative_memory_tools.py`
- **Swarm & Planning**: `swarm_tools.py`, `swarm_orchestrator_tools.py`, `swarm_consensus_tools.py`, `goal_planning_tools.py`, `mission_tools.py`, `workflow_tools.py`, `tactical_dag_tools.py`
- **Safety, Cyber & Remote**: `kali_tools.py`, `kali_security_tools.py`, `sandbox_jail_tools.py`, `safety_matrix_tools.py`, `telegram_tools.py`, `integration_tools.py`, `triage_tools.py`, `scheduler_tools.py`, `persona_stream_tools.py`

---

## 4. Verification & CI/CD

- **Frontend Build**: `npm run build --prefix apps/desktop` (`tsc && vite build`, `5482` modules transformed).
- **Backend Type Check**: `mypy` across routers, safety, conversation, and tools.
- **Automated Test Suites (`services/backend/tests/`)**:
  - `test_ui_e2e_playwright.py` & `test_phase69_04_security_and_a11y.py` & `test_phase70_04_live_desktop_e2e.py` (Playwright UI E2E, keyboard a11y, zero unnamed buttons, Settings diagnostics).
  - `test_hardcore_1000_live_battery.py` (1,050+ live Rule 8, auth `401`, traversal, XSS/SQLi fuzz, automation, biome/telemetry, and Guardian SLA checks).
  - `test_chat_leak_and_model_override.py`, `test_stream_sanitizer_persona.py`, `test_router.py`, `test_dynamic_model_router.py`, `test_ws_auth.py`, `test_spatial_workspace_safety.py`.
- **CI/CD Workflows**: `.github/workflows/ci.yml` (Ruff + TypeScript checks) and `.github/workflows/release.yml` (Windows NSIS `.exe` draft releases on `v*` tags).
