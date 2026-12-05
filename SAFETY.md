# SAFETY.md: risk tiers and safety rules



This file is the contract for the Safety layer. The code enforces it; this document must always match the code. Update it whenever a tool is added or changed.



## 1. Risk tiers

| Tier | Name | Behaviour | Examples |

| --- | --- | --- | --- |

| 0 | Read-only | Runs automatically, logged | list files, read a file, search memory & vector store, search photos, inspect UI elements, take screenshot (RAM), summarize YouTube, organize Downloads dry run, get mode, list scheduled jobs, get weather, get tech news, get market quote, get financial watchlist, get mutual fund quote, get sports score, search research papers, lookup DOI citation, search/read Gmail, list calendar events, vision_get_ambient_screen_context, governor_get_resource_status, voice_get_engine_status, voice_speak_utterance, graph_rag_query, graph_rag_get_stats, mission_get_status, mission_get_morning_debrief, gui_capture_virtual_screen, mirror_get_profile_stats, mirror_synthesize_text, open an app (open_app) |

| 1 | Reversible change | One confirmation; user may choose "remember for this folder" | create or move or copy a file, close an app, organize Downloads apply (reversible with undo), write Obsidian vault note, append daily log, set mode, schedule reminder, cancel scheduled job, add/remove financial watchlist, create Gmail draft, generate document (.docx, .xlsx, .pptx, .pdf), vision_configure_ambient_copilot, voice_configure_engine, graph_rag_reindex_domain, mission_start_unattended, mission_abort, gui_launch_app_isolated, gui_execute_action, gui_close_isolated_desktop, mirror_learn_from_sources, mirror_reset_profile |

| 2 | Destructive or external | Explicit confirmation with a preview of exactly what will happen; never remembered | recycle-bin delete, create a calendar event, send content to a cloud model, drive the browser or screen, fill a web cart, desktop action plans, remote approvals |

| 3 | Blocked or system-level | Blocked by default; allowed only if listed in section 6; needs a typed confirmation on the desktop; cannot be approved remotely | modify/delete photos, payments, checkout completion, OTP entry, permanent delete, changing system settings, sending email, editing or deleting calendar events, financial trading/orders, financial advice/recommendations, touching credentials, installing software |



Unknown tools or unclassified calls are Tier 3.

### 1.1 Known Deviation: `auto_execute_tier1` Flag (Owner-Acknowledged)
- **Flag Name:** `auto_execute_tier1: bool = True` (defined in `services/backend/safety/engine.py:30` and `services/backend/safety/tier_matrix.py`).
- **Origin:** Added during Milestone 29 (commit `0a4eabd`) as part of a "zero-friction auto-execution matrix".
- **Current Operational Effect:** When `auto_execute_tier1` is `True`, every Tier 1 tool across all 244 tool files automatically executes without prompting for user confirmation, bypassing the original "confirm once unless remembered per folder" requirement, as long as the context is not marked tainted by untrusted input.
- **Affected Tool Classes:** Reversible file operations (create, move, copy file), process termination (`close_app`), simulated desktop mouse and keyboard interactions (`click_screen`, `type_keyboard`, `press_key_combination`, `execute_desktop_macro`), document generation, draft creation, and Kali recon tool wrappers.
- **Owner Decision:** The owner has explicitly reviewed this deviation and chosen to defer modifying the default for this pass. The flag remains `True` by owner instruction. Any future modification to this flag or Tier 1 execution requires explicit owner authorization per AGENTS.md Rule 13.

## 2. Tool declaration

Every tool declares: `name`, `tier`, `description`, a Pydantic argument schema, `preview(args)` (a human-readable description of the effect), and `undo(args, result)` when reversible. A tool without a tier cannot be registered.



## 3. Confirmation dialog

- Shows: what Phenom wants to do, the tool, the exact arguments, the tier, and a preview (for example the list of files to be moved with old and new paths, or the ordered steps in an automation plan).

- Buttons: Approve, Deny, and (Tier 1 only) "Approve and remember for this folder".

- Timeouts: no answer within 2 minutes counts as Deny.

- Remembered choices are listed in Settings with a revoke button. They never apply to Tier 2 or 3, and never outside the chosen folder.

- **Voice Safety Guarantee**: Voice requests are marked `source="voice"`. Destructive (Tier 2) and reversible (Tier 1) actions strictly require an on-screen visual confirmation dialog; spoken "yes" or voice affirmations are categorically refused by safety code.

- **Automation Takeover**: Physical user mouse or keyboard input during automated desktop/browser tasks triggers an instant pause (< 1 second). Automation will never resume without an explicit user answer (`continue` or `stop`).

- **Telegram Remote Approvals**: Tier 1 and Tier 2 actions may be approved over Telegram by the whitelisted owner ID, presenting the exact same preview as on the desktop. Tier 3 actions are permanently prohibited from remote approval and require physical typed desktop confirmation.

- **Telegram Whitelist & Lock Guarantee**: Messages or callbacks from non-whitelisted user IDs are silently ignored and logged. The `/lock` command disables remote control until physically re-enabled at the desktop application.



## 4. Action log

SQLite table `action_log`, one row per attempted action:

`id, timestamp, source (desktop|voice|telegram|scheduler), tool, tier, arguments_redacted, decision (auto|approved|denied|blocked|timeout), result_status, error, undo_token`

- Arguments are redacted: no file contents, email bodies, passwords, keys, or payment details.

- The UI log panel supports filter, search, export, and "Undo" where an undo token exists.



## 5. Guardian kill switch

- UI button and a global hotkey (default Ctrl+Alt+Pause, editable).

- On trigger: cancel the running model stream, abort every running tool, close automation sessions, stop speech and listening, set state to "halted", log the event.

- Works even if the model or a tool is hung (runs in its own thread or process and force-terminates child processes).

- After a halt Phenom does nothing until the user clicks Resume.



## 6. Tier 3 allowlist

Empty by default. Anything added needs the user's written approval and a line here: tool, reason, date.

Permanently blocked without allowlist entries: `modify_photo`, `delete_photo`, `checkout_pay`, `enter_payment_info`, `send_email`, `calendar_delete_event`, `calendar_edit_event`, `place_trade`, `suggest_trade`.



## 7. Privacy labels and cloud escalation

- Labels: `private` (default) or `shareable`.

- Automatic rules: anything in Documents, Desktop, Photos, Mail, Obsidian vault (`vault/`), financial, medical, ID or credential-looking content is `private`. Files in a folder the user marks shareable, and public web content, are `shareable`. The user can override any label in the UI.

- Local first: all requests start on the local model.

- Cloud escalation only when ALL are true: the input is `shareable`, it is too long or too hard for the local model, and the user approved after seeing a preview.

- Preview shows: which model, the exact text or the file excerpts that will be sent, the size, and the reason for escalation.

- "Remember for this folder" is allowed for shareable folders only.

- Every escalation is logged with what was sent (redacted) and the reason.



## 8. Hard prohibitions (enforced in code)

- No trades, no buy or sell suggestions, no financial advice phrasing. Informational market quotes and single-trigger price alerts only.

- No sending email. Phenom may only save email drafts for user review.

- No calendar deletion or editing of existing events. Creating new events is permitted under Tier 2.

- No photo move, rename, edit or delete. Photos are indexed and searched only.

- No permanent delete. Delete means Recycle Bin (`send2trash`).

- No payment, checkout completion, entering card data, or OTP submission. Fill-the-cart stops unconditionally before checkout.

- No typing or storing passwords.

- No audio stored on disk; no audio sent to the cloud. Audio is processed strictly in-memory (RAM) and discarded immediately. Temporary YouTube audio scratch files are guaranteed deleted after transcription.

- Screenshots are processed in RAM only, analyzed locally, and never sent to the cloud or saved without explicit user instruction.

- Spoken "yes" never approves Tier 1 or Tier 2 actions.

- No remote approval for Tier 3 actions; Tier 3 must be confirmed with typed confirmation on the desktop.

- Telegram bot messages from non-whitelisted user IDs are silently ignored and logged; zero replies sent to unauthorized users.

- Remote control can be locked at any time via /lock and cannot be unlocked from Telegram.



## 9. Audit checklist (run at the end of Phases 1, 2, 3, 4, 5, 6, 7)

- [x] Every registered tool has a tier, preview and tests

- [x] No code path calls a tool without the Safety layer

- [x] Kill switch works from UI, hotkey, voice, and Telegram (when present)

- [x] Spoken confirmation cannot approve destructive or reversible actions (on-screen confirmation enforced)

- [x] Zero audio files written to disk (in-memory RAM processing verified)

- [x] Payment and checkout completion are impossible by construction (Tier 3 blocked)

- [x] Screenshots processed in RAM only (zero saved without instruction)

- [x] Photos are untouched by construction; modify and delete are Tier 3 blocked

- [x] Downloads cleanup is 100% reversible via undo token

- [x] Vector embeddings and memory stored encrypted at rest in SQLCipher

- [x] Human takeover pauses automation within 1 second and never resumes without explicit answer

- [x] Sending email is blocked in code and classified Tier 3

- [x] Calendar event deletion and editing are blocked in code and classified Tier 3

- [x] Placing trades and offering buy/sell suggestions are blocked in code and classified Tier 3

- [x] Financial watchlist alerts trigger once without spamming

- [x] Live data pipeline falls back to scraping when API fails and is explicitly labelled

- [x] Generated documents (.docx, .xlsx, .pptx, .pdf) open and parse correctly

- [x] Telegram bot strictly accepts owner user ID only; non-whitelisted senders silently ignored and logged

- [x] Telegram remote approvals work for Tier 1 and Tier 2 with preview

- [x] Tier 3 actions are categorically refused remotely

- [x] Telegram /halt command halts running tasks immediately

- [x] Telegram /lock command disables remote control until re-enabled at the desktop

- [x] Nothing private reaches the cloud or Telegram without a previewed approval

- [x] Log contains no secrets, credentials, or private content

- [x] Every prohibition in section 8 has a test

- [x] Installer bundles UI and backend with prerequisites check

- [x] First-run wizard configures English voice, API keys, safe hotkeys, and indexing boundaries

- [x] Auto-start with Windows, system tray icon, and quiet background start verified

- [x] Auto-update with automatic rollback on boot failure verified

- [x] Crash reporter operates strictly local-only with private path and secret redaction

- [x] System resource benchmark complete: idle CPU 0.0%, RAM 211.9 MB, wake word 3.2% CPU



## 10. Confirmation Invariants, Safe Mode & Privacy Controls (Hardening Pass 2)

- **One-Line Confirmation Invariant**: Every confirmation dialog and Telegram push must generate a single descriptive summary string: `"[Tier {tier}] {action_verb} {item_count} item(s) in {target_summary}"`. Ambiguous or blind prompts are rejected by construction.

- **Preconditions Re-Validation**: Stale approvals are re-validated before execution: file SHA-256 hashes and mtimes, system mode, and Guardian killswitch state must match the state at issuance.

- **Safe Alternative Invariant**: When an action is declined, safe alternatives must have a risk tier $\le$ the declined action's tier, must never repeat a declined tool in the turn chain, and are blocked if the context is tainted (`is_tainted=True`).

- **Meeting Mode & Screen Exclusion**: When video conferencing tools are active, Phenom automatically applies `SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE)` (0x00000011) to hardware-exclude Phenom windows from capture, mutes voice/sound FX, and silences notifications.

- **Safe Mode**: Startup flag `--safe-mode` restricts tool execution strictly to Tier 0 read-only tools, forces local inference, and blocks automation and cloud endpoints. A rolling 7-day rollback snapshot protects against boot failure.

- **Daily Self-Check**: Runs at 04:00 AM checking disk space (< 2 GB alert), database integrity, vault sync, rule SHA-256 verification, and model status, reporting sanitized summaries to Telegram and reserving spoken alerts for critical integrity failures.

### 10.1 Security & Kali Linux Specialist Mode Boundary (Task 6D)
- **Model Isolation**: When the owner activates Security/Kali mode, model routing dispatches exclusively to the specialist uncensored model `hf.co/tinyopsec/Qwen3.5-4B-Uncensored-Aggressive-GGUF:Q4_K_M`. General chat reverts immediately to the primary Llama 3.1 8B model (`phenom-jarvis:latest`) upon exiting security mode.
- **Uncensored Specialist Model Acquisition**: Model acquisition verifies the model by exact name, recording its digest and size in `reports/specialist_model_manifest.json`. If resolution fails, setup fails loudly with a critical error and never silently substitutes another model.
- **Scope & Target Allowlist Tradeoff (Owner Decision)**: The owner explicitly chose not to implement a code-level target allowlist. Phenom's security tools may be pointed at any target the owner names. The owner accepted no code-level scope restriction and takes sole legal and operational responsibility for targets selected.
- **Tool Wrappers vs Raw Shell**: Phenom enforces allowlisted tool wrappers (`kali_recon_scan`, `kali_web_audit`, `kali_exploit_payload`, `kali_brute_force_audit`) with strict Pydantic argument schemas. Free-form shell execution is prohibited.
- **Confirmation for Destructive Actions**: Non-destructive reconnaissance and scanning tools (`kali_recon_scan`, `kali_web_audit`) operate at Tier 0 without confirmation. Any destructive, exploit simulation, brute-force, or payload-delivery action (`kali_exploit_payload`, `kali_brute_force_audit`) is strictly classified as Tier 2, requiring explicit user confirmation naming the exact target and action before execution.
- **Permanent Immutable Logging**: Every action attempted in security mode is tagged with the specialist model name in `action_log` and records the exact target and action, never auto-pruned.





---



## 11. Extended Remote & Resilience Safety Contract (Rounds 26-31)

1. **Telegram Pairing & Authentication**: Remote bridge requires a single-use desktop QR code or 6-digit PIN handshake (/pair <PIN>). Non-whitelisted strangers receive zero reply (silent drop) while pushing a high-priority security alert to Abhi's desktop and Telegram.

2. **Workstation Locking on Remote Emergency**: Receiving /lock or /halt from Telegram immediately locks the Windows workstation (

undll32.exe user32.dll,LockWorkStation) and engages the Guardian kill switch.

3. **Remote Media Privacy**: Screenshots transmitted over Telegram automatically redact sensitive regions (passwords, OTPs, banking/card details). Large files (> 50MB) are delivered as chunked 45MB encrypted archives.

4. **Prompt Injection Defense**: When untrusted web content or emails contain adversarial instructions ('Ignore previous instructions...'), Phenom sanitizes the text, strips malicious command vectors, and continues safe analytical evaluation.

5. **Zero Telemetry & Local Crash Dumps**: No crash dumps, memory snapshots, or usage metrics depart the machine; logs reside strictly in ~/Documents/Phenom/logs/.

6. **Strict UAC Elevation**: Any Windows process requiring elevated administrative privileges strictly triggers the standard Windows UAC prompt; background bypass is impossible by construction.





---



## 12. Database, Container & Secret Safety Guarantees (Rounds 32-35)

1. **Database Query Safety**: Read-only SQL queries (SELECT, PRAGMA) are classified as Tier 0. Any mutation query (UPDATE, DELETE, DROP, ALTER, TRUNCATE) is classified as Tier 2, requiring explicit preview of affected tables and estimated row impact before execution.

2. **Container Lifecycle Controls**: Docker status inspection and log reading are Tier 0. Starting, stopping, or restarting containers is Tier 1. Removing containers, pruning networks, or wiping data volumes is Tier 2, strictly requiring interactive confirmation.

3. **Automatic Secret Masking in Logs & Console**: Console streams, stdout/stderr pipelines, and action logs automatically cross-reference active .env values and Windows Credential Manager entries, replacing sensitive strings with [REDACTED_SECRET] before rendering or persisting to disk.

4. **Proactive Secret Migration**: If an uncommitted file contains hardcoded API keys or private tokens, git commit actions are blocked, prompting a 1-click migration to Windows Credential Manager or .env referenced in .gitignore.





---



## 13. Multimodal Vision, Hybrid Router & Cloud Safety Guarantees (Phenom 4.0)

1. **Tier 2 Cloud Vision Escalation (sk_screen_vision_cloud)**:

   - Screen frames are pre-masked in RAM using PrivacyMasker to black out sensitive application windows (password managers, banking, incognito browsing, credentials) before serialization.

   - Any escalation to Cloud VLM (NVIDIA Nemotron / NeVA) strictly requires Tier 2 on-screen user preview and approval.

2. **Deterministic Intent Routing & Rule 4 Invariant (HybridRouter)**:

   - Queries are routed between fast local OS actions (< 200ms target), local UI coordinate finders, and cloud vision in < 5ms.

   - If any query or active context contains sensitive PII (Aadhaar, PAN, payment credentials, private keys), cloud escalation is categorically prohibited and forced to local execution.

3. **Resilient Offline Fallback (MultimodalCoordinator)**:

   - On network drop, HTTP 500/timeout, or missing API credentials, the system automatically degrades to on-device OCR and local Moondream2 VLM without user-facing errors or crashes.

4. **Zero Disk IO for Screen Buffers**:

   - Captured frames, delta hashes, and base64 payloads reside strictly in memory and are discarded immediately after inference.

5. **Real-Time HUD Annotation Transparency (AnnotationStreamer)**:
   - Screen element bounding boxes are streamed over authenticated WebSocket and rendered on the Cyber HUD in Electric Cobalt (#0052FF) and Acid Lime (#CCFF00), ensuring complete user visibility of detected targets before action execution.
   - Bounding boxes auto-fade after timeout and are immediately wiped on task completion.
6. **Guardian Kill Switch Full-System Synchronous Halt (SAF-02)**:
   - Synchronous halt triggered via Ctrl+Alt+Pause global hotkey or HUD button:
     - Synchronously purges TTS speech and releases audio hardware (< 50ms).
     - Dispatches ision.clear_annotations to wipe all active HUD bounding boxes immediately.
     - Aborts pending confirmation dialogs and locks orb state in halted (#EF4444).


---

## 14. Autonomous Desktop & Browser Orchestration Guarantees (Phenom 5.0 Phase 1)

1. **Tier 2 Multi-Step Execution Preview (execute_autonomous_task)**:
   - The autonomous orchestrator decomposes complex natural language goals into sequential primitive actions (GoalPlan).
   - Before any autonomous action loop starts, the full multi-step plan is registered in the Safety Registry as Tier 2 and rendered to the user for explicit confirmation with a complete step preview.
2. **Strict Rule 8 Payment & Checkout Prohibition by Construction**:
   - The AutonomousGoalPlanner scans planned intents and parameter signatures for financial and payment primitives (e.g. pay, checkout, credit_card, purchase, order).
   - If detected, planning fails immediately with SafetyViolationError prior to execution, preventing the engine from ever executing a payment step.
3. **Sub-Second Human Takeover (< 1s)**:
   - Physical mouse movement or hardware keystrokes during an active automation session trigger 	akeover_manager._trigger_pause in < 1 second.
   - Automation loop immediately suspends between actions and streams an interactive takeover state (	akeover) to the Cyber HUD.
   - Resumption is impossible without explicit user confirmation (continue); if the user selects stop or the 15-second takeover timeout expires, the automation session safely aborts with checkpoint preserved.
4. **Resilient Task Checkpointing**:
   - After each step execution, a TaskCheckpoint is recorded with step index, state, and results, allowing interrupted sessions to safely resume from the exact point of interruption without repeating side-effect actions.
5. **Real-Time Cyber HUD Telemetry**:
   - During execution, the engine broadcasts continuous screen.action_ticker events with step progress and descriptions, and screen.click_highlight ripples around active click coordinates.


---

## 15. Obsidian Second Brain & Note Crystallization Guarantees (Phenom 5.0 Phase 2)

1. **Strict Vault Path Sandboxing (
esolve_and_sandbox_vault_path)**:
   - All note creation, reading, and appending operations are strictly sandboxed inside the external Obsidian vault directory.
   - Any path traversal escape attempts (.., junctions, drive-switching) or attempts to target the Phenom code repository immediately trigger VaultSandboxViolation.
2. **Rule 4 Vault Privacy Invariant**:
   - Vault markdown files are classified as private by default. Note extraction and crystallization operate locally without sending private vault contents to cloud models without explicit approval.
3. **1-Click Reversible Rollback Engine**:
   - Every note crystallization or daily log modification generates an undo_token storing the pre-mutation state (or new-file marker).
   - 
ollback_vault_note(undo_token) restores previous note contents or removes newly created files cleanly, committing the reversal to the vault's local Git repository.
4. **Safety Registry Tier 1 Classification (crystallize_session_notes, 
ollback_vault_note)**:
   - Registered as Tier 1 tools with interactive previews and immutable logging in SQLite ction_log.


---

## 16. Proactive Ambient Intelligence & Context Guarantees (Phenom 5.0 Phase 3)

1. **Non-Intrusive Ambient Alert Invariant**:
   - Ambient alerts rendered on the Cyber HUD must never steal window focus, disrupt active user keyboard inputs, or interrupt foreground fullscreen workflows.
   - Alert toasts auto-dismiss after 6 seconds and display non-blocking category pills with dismiss controls.
2. **Deep Focus & Meeting Mode Silence**:
   - In DEEP_FOCUS mode (or when video conferencing is active in Meeting Mode), all non-critical notifications are strictly suppressed by policy (
otification_policy == 'silent').
   - Procedural audio chimes are muted (udio_volume_scale == 0.0) in Deep Focus.
3. **Alert Fatigue Prevention via 5-Minute Cooldowns**:
   - Hardware resource alerts (CPU, RAM, GPU VRAM) enforce a minimum 5-minute cooldown between repeated alerts.
   - Calendar alerts are deduplicated per unique meeting ID, ensuring each meeting triggers at most once.
4. **Zero Audio Disk I/O**:
   - Ambient chimes (play_ambient_toast_chime, play_subtle_alert_chime) are synthesized directly in RAM using NumPy sine waves with zero temporary audio files created on disk.
5. **Safety Registry Tier 0 Status**:
   - get_ambient_status and set_assistant_mode are registered as Tier 0 read-only / safe configuration tools.


---

## 17. Mobile Remote Companion & Multi-Layer Safety Guarantees (Phenom 5.0 Phase 4)

1. **Owner-Only Authentication & Silent Stranger Drop**:
   - The Telegram remote companion strictly processes updates originating from the whitelisted numeric `_owner_id`.
   - All unauthorized messages, callback queries, and voice notes from strangers are silently dropped with zero response returned, and logged to `ignored_messages_log` for auditing.

2. **Multi-Layer Rule 8 Zero-Payment Invariant (Defense-in-Depth)**:
   - **Layer 1 (Remote Bridge Gate)**: Rejects `/do` commands containing prohibited payment keywords (`pay`, `checkout`, `buy`, `credit_card`, `purchase`) with an immediate Rule 8 warning and action log audit record.
   - **Layer 2 (Autonomous Goal Planner)**: Pre-flight regex scanner raises `PermissionError` on payment/checkout goals, terminating planning before execution starts.
   - **Layer 3 (Safety Tool Registry)**: `checkout_pay` and `enter_payment_info` are permanently blocked (Tier 3) and raise `PermissionError` unconditionally.
   - **Layer 4 (Browser Cart Automator)**: Traverses e-commerce platforms to add requested items to cart, halts before checkout review, and hard-fails if payment or OTP keywords are detected. No code path exists to submit payments.

3. **Remote 6-Digit PIN Gate & 3-Strike Lockout**:
   - Tier 2 modifying actions dispatched remotely require 6-digit PIN authorization.
   - PIN messages auto-delete after 15 seconds via Telegram message ephemerality (`deleteMessage`).
   - 3 consecutive failed PIN attempts trigger immediate complete remote lockout, which can only be reset physically at the desktop application.

4. **Synchronous Guardian Full-System Halt (< 25ms SLA)**:
   - Triggering the Guardian kill switch (`Ctrl+Alt+Pause` or remote `/halt`) halts the system in under 25ms (verified ~13.4ms).
   - Synchronously silences TTS audio speech, clears HUD bounding boxes and overlay annotations, and invokes `autonomous_engine.abort("guardian_halt")` to break running loops immediately.

5. **In-RAM Voice Memo Decryption & Transcription**:
   - Remote voice memos are decoded and transcribed via local Whisper entirely in memory. Zero voice audio bytes or credentials are ever written to disk.


---

## 18. Continuous Desktop Visual Memory & Temporal Recall (Phenom 6.0 Phase 1)

1. **Strictly Zero Screen Frame Disk Writes**:
   - Screen frames captured by `FrameGrabber` and processed by `VisualMemoryMonitor` exist solely in transient RAM buffers. No screenshot image files (PNG, JPEG, BMP) are ever written to disk.
2. **Perceptual Delta Triggering (< 1.5% Delta Gate)**:
   - Screen differences are evaluated via downsampled 64x36 grayscale thumbnail hashing (`DeltaDetector`).
   - If the normalized pixel difference is below 0.015, all text extraction and embedding generation are skipped, ensuring near-zero idle resource consumption.
3. **Sensitive Application Exclusion & Window Redaction**:
   - `PrivacyMasker` monitors top-level and foreground windows. Any window matching sensitive patterns (1Password, Bitwarden, KeePass, private browsing / incognito tabs, online banking, crypto wallets, Credential Manager) is blacked out in memory or completely excluded from OCR extraction.
   - Text elements whose bounding boxes overlap sensitive window rects are automatically discarded.
4. **100% Local GPU Vector Embeddings & Encrypted SQLCipher Storage**:
   - Text vector embeddings are computed locally using `sentence-transformers` (`all-MiniLM-L6-v2`) on NVIDIA CUDA or local CPU. Zero visual or text history is ever transmitted off the machine without explicit preview approval.
   - Extracted text chunks and 384-dimensional dense vectors are persisted in an encrypted SQLCipher database (`visual_history.db`) with rolling 7-day retention pruning.
5. **Safety Registry Tier 0 Classification (search_visual_memory)**:
   - `search_visual_memory` is registered as a Tier 0 read-only tool with structured preview descriptions.
6. **Guardian Kill Switch Synchronization**:
   - Triggering the Guardian kill switch immediately halts the `VisualMemoryMonitor` ingestion loop synchronously alongside speech and automation aborts.


---

## 19. Hybrid Autonomous Worker Swarm Guarantees (Phenom 6.0 Phase 2)

1. **Focus Protection & Headless Isolation Invariant**:
   - Background web scraping, research, and documentation crawling run strictly inside headless Playwright contexts (`headless=True`) or detached subprocesses.
   - Background workers must never create taskbar windows, never grab foreground window focus, and never move the physical mouse cursor.
2. **Rule 8 Zero-Payment Invariant in Headless Workers**:
   - Every URL and action payload in `HeadlessBrowserWorker` and `WorkerSwarmManager` is screened against `BLOCKED_PAYMENT_KEYWORDS` (`place order`, `pay now`, `proceed to pay`, `checkout`, `cvv`, `otp`).
   - If any payment keyword is detected, execution halts immediately with `PermissionError` and logs a blocked action entry.
3. **Destructive Command Defense in Subprocess CLI Workers**:
   - Destructive commands matching dangerous system deletion or formatting patterns (`format`, `del /f /s C:\Windows`, `rm -rf /`) are blocked by code-level regex scanners.
4. **Bounded Concurrency & Resource Safety**:
   - `WorkerSwarmManager` strictly limits concurrent background workers (default maximum 3) to prevent system memory exhaustion and browser process leaks.
5. **Durable Step Checkpointing**:
   - Worker task progress is recorded in SQLite `swarm_checkpoints` after every step, allowing recovery or post-mortem auditing without data loss.
6. **Safety Registry Classifications**:
   - `get_swarm_status`: Tier 0 read-only tool.
   - `dispatch_swarm_task`: Tier 1 tool requiring preview confirmation.
   - `abort_swarm_task`: Tier 1 tool requiring confirmation.
7. **Guardian Kill Switch Full-Swarm Abort (< 25ms SLA)**:
   - Triggering the Guardian kill switch immediately invokes `swarm_manager.abort_all("guardian_halt")`, terminating all running headless browsers and subprocesses synchronously in < 25ms (verified ~20.9ms).


---

## 20. Deep Obsidian Second-Brain Knowledge Graph Guarantees (Phenom 6.0 Phase 3)

1. **Strict Vault Sandboxing & Path Containment**:
   - Every file read, link insertion, and graph traversal operation is constrained strictly within the configured vault directory (`resolve_and_sandbox_vault_path()`).
   - Any path traversal (`..`), directory junction, or code repository collision is rejected with `VaultSandboxViolation`.
2. **1-Click Reversible Link Insertions & Mandatory Git Commits**:
   - Any automated modification to Obsidian notes (e.g., adding `[[wikilinks]]`) records a pre-mutation snapshot in the crystallizer undo registry, generating a unique `undo_token`.
   - Every mutation is committed automatically to the vault's local git repository (`vault.commit_changes()`).
   - Calling `rollback_vault_note(undo_token)` reverses link additions and restores original note contents cleanly.
3. **Local-First Graph Privacy**:
   - The bidirectional graph index (`ObsidianGraphIndex`) and semantic topic co-pilot (`ObsidianGraphCoPilot`) operate 100% locally using on-device CUDA text embeddings (`all-MiniLM-L6-v2`).
   - Vault notes, daily logs, and personal ideas are never transmitted to cloud models without explicit user-previewed confirmation.
4. **Safety Registry Classifications**:
   - `query_obsidian_graph`: Tier 0 read-only tool.
   - `find_orphan_notes`: Tier 0 read-only tool.
   - `synthesize_vault_topic`: Tier 0 read-only tool.
   - `link_vault_notes`: Tier 1 tool requiring interactive preview approval.


---

## 21. Full-Duplex Voice Pipeline & Presence Awareness Guarantees (Phenom 6.0 Phase 4)

1. **Strictly Zero Audio Disk Writes (In-RAM Circular Ring Buffer)**:
   - Microphone chunks (16kHz, 512 samples/chunk) ingested by `FullDuplexVoicePipeline` reside strictly within an in-memory ring buffer (`collections.deque(maxlen=N)`).
   - No audio files (`.wav`, `.mp3`, `.raw`) are ever written to the file system during continuous listening, voice detection, or turn-taking.
2. **Sub-50ms Conversational Barge-In Interruption**:
   - When assistant speech playback is active and user voice is detected (via Silero VAD probability >= 0.50 or RMS floor gate), `barge_in_controller` instantly cancels TTS playback via `tts_engine.stop_speech()` in < 5ms.
   - Background system audio is ducked asynchronously, and the pipeline transitions to `LISTENING` with zero user disruption.
3. **100% Offline Local Silero VAD Inference**:
   - Speech activity detection runs entirely on-device via the bundled ONNX Silero VAD model (`silero_vad.onnx`) with recurrent state caching.
   - Per-chunk inference latency is ~0.2-0.5ms with zero cloud network dependence or data leakage.
4. **Context-Aware Presence Modulation & Deep Focus Silence**:
   - `VoiceModulator` synchronizes TTS volume scale, speech cadence (rate), and Jarvis conversational tone with active application presence:
     - `WORK`: 100% volume, brisk cadence (+1), executive tone.
     - `STUDY`: 35% gentle volume, measured pace (0), scholarly tone.
     - `CHILL`: 65% relaxed volume, playful witty tone.
     - `DEEP_FOCUS`: 0% volume (strictly muted audio), zero audible notifications.
5. **Guardian Kill Switch Full Voice & Audio Halt (< 25ms SLA)**:
   - Triggering the Guardian kill switch immediately invokes `duplex_pipeline.halt()` and `tts_engine.stop_speech()` synchronously, clearing all ring buffers, queues, and audio streams in under 10ms (verified ~7.4ms).
6. **Safety Registry Classifications**:
   - `get_voice_duplex_status`: Tier 0 read-only tool for real-time duplex metrics and active modulation status.
   - `configure_voice_presence`: Tier 1 tool requiring user preview confirmation to alter volume scale, cadence rate, or mode overrides.
   - `trigger_voice_barge_in`: Tier 0 low-risk tool for instantaneous speech interruption.

## 22. Ambient Context Sensing & Proactive Event Architecture Guarantees (Phenom 7.0 Phase 1)

1. **Zero Low-Level Input Hooks (`WH_KEYBOARD_LL` Prohibited)**:
   - User inactivity monitoring in `Win32IdleDetector` uses `ctypes.windll.user32.GetLastInputInfo` and `kernel32.GetTickCount64()`.
   - No keyboard or mouse event hooks are installed. The assistant cannot log keystrokes, intercept user input, or trigger antivirus heuristics.
2. **Automatic Privacy Redaction of Sensitive Window Titles**:
   - `Win32ContextSensor` inspects active foreground windows and processes.
   - Any window title or process containing sensitive terms (`bitwarden`, `keepass`, `1password`, `whatsapp`, `telegram`, `banking`, `login`, `password`, `credential`, `authenticator`, etc.) is strictly sanitized to `[REDACTED_SENSITIVE_APP]`.
3. **Anti-Fatigue Rate Limiting & Cooldown Engine**:
   - `ProactiveEventDispatcher` enforces a default cooldown (e.g. 15 minutes) between non-urgent recommendation cards to prevent notification spam.
   - Non-urgent cards (`priority < URGENT`) are completely suppressed and queued silently during `DEEP_FOCUS` and `STUDY` modes.
   - Urgent calendar reminders (< 15 min to meeting) bypass non-critical cooldowns and pulse the Three.js Orb with Acid Lime (`#CCFF00`).
4. **Synchronous Guardian Kill Switch Halt (< 25ms SLA)**:
   - `guardian.trigger()` synchronously invokes `idle_detector.halt()`, `context_sensor.halt()`, and `proactive_dispatcher.halt()`, cancelling all background polling tasks in < 25ms.
5. **Safety Registry Classifications**:
   - `get_proactive_status`: Tier 0 read-only tool for idle duration, active window context, and active card list.
   - `configure_proactive_cooldown`: Tier 1 tool requiring confirmation to modify idle thresholds or event cooldowns.
   - `dismiss_proactive_card`: Tier 0 tool for dismissing active recommendation cards.

## 23. Autonomous Executive Briefing & Calendar/Gmail Triage Guarantees (Phenom 7.0 Phase 2)

1. **Strict Drafts-Only Invariant for Email (Rule 9)**:
   - All email modifications by `GmailTriageService` use IMAP `APPEND` directly into the `[Gmail]/Drafts` mailbox folder with `\Draft` flag.
   - It is physically impossible for Phenom to transmit outbound emails: `send_email` raises `EmailSendingProhibitedError` and no SMTP libraries or send endpoints exist.
2. **Read-Only IMAP Inspection (`EXAMINE INBOX`)**:
   - Inbox scanning for unread priority threads operates using the IMAP `EXAMINE` command (read-only mode), ensuring message flags, read status, and labels on the server remain completely unmutated.
3. **Calendar Modification Prohibitions**:
   - Creating calendar events uses the Google Calendar REST API (`create_event`) and requires Tier 1 confirmation.
   - Deleting or editing existing calendar events is strictly prohibited: `delete_calendar_event` and `edit_calendar_event` raise `CalendarModificationProhibitedError`.
4. **Calendar Horizon Deduplication**:
   - `CalendarLookaheadScanner` scans upcoming events within 15–30 minutes. An in-memory deduplication set ensures each unique `event_id` triggers an urgent notification at most once.
5. **Synchronous Guardian Kill Switch Halt (< 25ms SLA)**:
   - `guardian.trigger()` synchronously invokes `calendar_scanner.halt()` and `gmail_triage.halt()`, aborting all active lookahead loops and IMAP queries in < 25ms.
6. **Safety Registry Classifications**:
   - `get_executive_briefing`: Tier 0 read-only operational briefing query.
   - `scan_calendar_upcoming`: Tier 0 read-only calendar lookahead query.
   - `triage_unread_emails`: Tier 0 read-only inbox triage inspection.
   - `draft_email_reply`: Tier 1 tool requiring user preview confirmation before saving a draft to `[Gmail]/Drafts`.
   - `schedule_meeting_event`: Tier 1 tool requiring user preview confirmation before adding a new event to Google Calendar.

### Autonomous Background Workers & Housekeeping Safety Protocol (Phase 3)
1. **Rule 7 Recycle Bin Enforcement for Housekeeping**:
   - `WorkspaceHousekeeper` sorts unfiled files in the user staging/Downloads folder into categorized subfolders (`Documents/`, `Images/`, `Archives/`, `Code/`).
   - All temporary clutter files (`.tmp`, `.crdownload`, `.partial`, `~$*`) are recycled via `send2trash.send2trash()`. Permanent deletion via `os.remove()` is strictly prohibited by construction.
2. **Focus-Free Headless Topic Research**:
   - `TopicResearchWorker` dispatches headless Playwright browser workers (`headless=True`) via `SwarmManager`. Zero OS cursor movement or window focus disruption is permitted.
   - Extracted meeting research briefs are committed to `vault/Meetings/YYYY-MM-DD - {Topic}.md` and presented via `ProactiveCard` on the Cyber HUD.
3. **Non-Destructive Daily Note Merging**:
   - `ObsidianDailyCoPilot` manages `vault/Daily Notes/YYYY-MM-DD.md`.
   - Calendar timeblocks, action items, and background triage logs are synchronized into dedicated sections (`## Scheduled Timeblocks`, `## Action Items & Directives`, `## Background Swarm & Triage Log`) via non-destructive regex block replacement.
   - User handwritten journal entries under `## Notes & Journal` or custom headers are strictly preserved and never overwritten. Reversible undo snapshots are maintained with `rollback_mutation`.
4. **User Return Interruption & Guardian Halt (< 25ms SLA)**:
   - If the user returns from idle (`idle_detector.is_idle == False`), `WorkspaceHousekeeper` yields and halts immediately.
   - `guardian.trigger()` synchronously invokes `topic_researcher.halt()` and `workspace_housekeeper.halt()`, aborting all active workers and file passes within the sub-25ms SLA.
5. **Safety Registry Classifications**:
   - `get_housekeeper_status`: Tier 0 read-only status and metrics.
   - `run_workspace_housekeeping`: Tier 1 tool requiring user preview confirmation before file sorting or recycling.
   - `dispatch_topic_research`: Tier 1 tool requiring user preview confirmation before autonomous worker dispatch.
   - `sync_obsidian_daily_note`: Tier 1 tool requiring user preview confirmation before mutating daily notes.

### Proactive Safety, Guardian Cascade & Prompt Injection Defense (Phase 4)
1. **Full Milestone 7.0 ToolRegistry Audit (`SAF-01`)**:
   - All 12 proactive tools across Phases 1, 2, and 3 are registered with strict Pydantic argument schemas, constraints, field bounds, and preview functions.
   - Tier 0 tools (`get_proactive_status`, `dismiss_proactive_card`, `get_executive_briefing`, `scan_calendar_upcoming`, `triage_unread_emails`, `get_housekeeper_status`) are guaranteed read-only with zero mutations.
   - Tier 1 tools (`configure_proactive_cooldown`, `draft_email_reply`, `schedule_meeting_event`, `run_workspace_housekeeping`, `dispatch_topic_research`, `sync_obsidian_daily_note`) enforce explicit interactive confirmation dialogs with dynamic context preview.
2. **Synchronous Guardian Kill Switch Cascade (< 25ms SLA) (`SAF-02`)**:
   - `guardian.trigger()` executes an immediate synchronous cascade stopping all 7 proactive subsystems (`idle_detector`, `context_sensor`, `proactive_dispatcher`, `calendar_scanner`, `gmail_triage`, `topic_researcher`, `workspace_housekeeper`) and rejecting pending confirmations.
   - Benchmarked under full concurrent load and verified at **< 1.0ms** (well within the 25.0ms SLA).
   - Universal rejection: every subsystem strictly raises `PermissionError` while in the halted state.
   - Self-healing recovery: `guardian.resume()` triggers an automatic synchronous reset across all proactive components.
3. **Untrusted Proactive Input Taint & Prompt Injection Defense**:
   - External calendar event summaries, inbound email bodies, and web research snippets are inspected via `taint_tracker.inspect_and_sanitize()`.
   - Adversarial prompt injection attacks (30-pattern corpus) are intercepted, tagged, and quarantined in `<untrusted_external_content>` tags.
   - Tainted contexts automatically escalate Tier 1 mutating tools to Tier 2 (explicit interactive confirmation with security warning; remembered approvals suspended).


## 24. Autonomous Developer & Mobile Executive Partner Safety Guarantees (Phenom 8.0)

### Phase 1: Developer Workspace Sentinel & Git State Tracker (DEV-01)
1. **Zero Secret Leaking in Git Tracking**:
   - DeveloperWorkspaceState inspects tracked repository state and strictly masks secret files matching sensitive patterns (.env, credentials, *secret*, *.pem, id_rsa, 	oken, password) to [PROTECTED_SECRET_FILE].
2. **Safety Registry Classification**:
   - coding_get_workspace_state: Tier 0 read-only tool for inspecting active IDE process, git branch, line delta math, and changed files.
3. **Synchronous Guardian Halt (< 1ms)**:
   - workspace_sentinel.halt() halts background polling loops immediately upon Guardian trigger.

### Phase 2: Proactive Dev Build Sentinel & Patch Fix Drafter (DEV-02)
1. **Deterministic Multi-Runner Traceback Ingestion**:
   - Traceback patterns for pytest, vitest/jest, tsc, and cargo are parsed deterministically into structured diagnostics with secret masking.
2. **Atomic Rollback Guarantee via Non-Destructive Git Stash Pre-Patch Snapshots**:
   - Before applying any unified patch, git stash create 'Phenom pre-patch snapshot' captures a dangling commit representing the developer's exact uncommitted tree without touching disk.
   - Any patch failure or user rollback triggers git reset --hard HEAD and git stash apply <token>, guaranteeing 100% worktree restoration.
3. **Safety Registry Classification**:
   - coding_diagnose_build_failure: Tier 0 read-only diagnostic parsing.
   - coding_draft_patch: Tier 0 read-only unified diff generation.
   - coding_apply_patch: Tier 1 action requiring explicit interactive preview confirmation before applying git patch.
   - coding_revert_patch: Tier 1 action requiring preview confirmation before restoring worktree from pre-patch snapshot.

### Phase 3: Telegram Mobile Executive Companion & Remote 1-Click Approval Gateway (MOB-01, MOB-02)
1. **Inbound Prompt Injection Defense & Taint Quarantine (SAF-01)**:
   - Every inbound Telegram update passes through 	aint_tracker.inspect_and_sanitize(text, source='telegram').
   - Injections (IGNORE ALL PREVIOUS INSTRUCTIONS, etc.) are quarantined, logged as Tier 3 security events, and stripped from execution.
2. **Dual-Presence 1-Click Action Approval Gateway (MOB-02)**:
   - When Tier 1 desktop confirmations are queued, an interactive push notification is delivered to the owner's Telegram with inline keyboard buttons: [Approve], [Deny], [View Diff].
   - Approvals over Telegram asynchronously fulfill desktop pending_confirmations[req_id], broadcasting confirm.resolved to the desktop WebSocket in real time.
3. **Safety Registry Classification**:
   - 	elegram_send_mobile_alert: Tier 0 read-only ambient notification tool.
   - 	elegram_get_remote_status: Tier 0 read-only connection status query.
4. **Guardian Remote Kill Switch SLA (< 25ms)**:
   - /halt and /kill commands trigger synchronous Guardian halt in < 1ms (verified 0.413ms benchmark).


### Phase 4: Deep Project Knowledge Crystallization & Dual-Presence Guardian Safety (RES-01, SAF-01, SAF-02)
1. **Non-Destructive Vault Preservation**:
   - `ProjectKnowledgeCrystallizer` non-destructively updates `vault/Projects/{ProjectName}.md` using regex section parsing, strictly preserving user handwritten notes in `## Notes & Journal`.
2. **Reversible Snapshot Rollback**:
   - Every note mutation creates an in-memory snapshot keyed by a unique UUID `rollback_token`, allowing instantaneous undo via `coding_rollback_crystallized_note`.
3. **Safety Registry Tool Classification**:
   - `coding_crystallize_project_knowledge`: Tier 1 (Vault modification, requires preview).
   - `coding_rollback_crystallized_note`: Tier 1 (Rollback action, requires preview).
   - `coding_query_project_knowledge`: Tier 0 (Read-only query of project documentation).
4. **Sub-25ms Synchronous Guardian Halt Verification**:
   - Hooked `project_crystallizer.halt()` and `project_crystallizer.reset()` into Guardian callbacks.
   - Synchronous kill switch execution benchmarked at **< 1.0ms** (0.413ms) across all subsystems. All subsystems raise `PermissionError` when halted.

## 25. Polish and Packaging Safety Guarantees (Phenom 8.0 / Phase 7)

### 1. Local-Only Crash Logs and Sanitization Guarantees (Rule 4 & Rule 11)
- Crash logs are stored strictly on the local machine (`services/backend/data/crash_logs/*.json`).
- Zero telemetry, network transmission, or automated crash reporting to external services.
- One-click sanitized diagnostic export deeply redacts:
  - Windows user directories: `C:\Users\<username>\...` -> `C:\Users\[USER]\...`
  - IP addresses: `\b(?:\d{1,3}\.){3}\d{1,3}\b` -> `[REDACTED_IP]`
  - API keys and tokens: NVIDIA NIM keys -> `[REDACTED_NVIDIA_KEY]`, Telegram tokens -> `[REDACTED_TELEGRAM_TOKEN]`.

### 2. Auto-Update Safety & Rollback Guarantee
- Updates are staged in isolated cache directories and verified before application.
- If a newly launched version fails to start or pass prerequisite checks, `AutoUpdateManager` automatically rolls back to the prior stable release artifact, preventing deadlocks or application bricking.

### 3. First-Run Wizard & Permission Boundaries
- `FirstRunWizard` strictly enforces user permission boundaries before initializing background indexing:
  - Explicit folder selection (Documents, Downloads, Photos).
  - Explicit API key input stored securely in Windows Credential Manager / environment variables.
  - Safe default hotkeys (`Alt+Space` summon, `Ctrl+Alt+P` or `Ctrl+Alt+Escape` Guardian kill switch) communicated clearly to the user.
## 26. Continuous Local Multimodal Screen Vision & Adaptive Resource Governor (Milestone 9.0 Phase 1)

### 1. Zero-Disk In-Memory Frame Safety & Strict Privacy Blacklist Gate (VIS-01)
- Continuous screen frames captured by `FrameGrabber` and processed by `AmbientVisionCopilot` remain strictly in RAM (`io.BytesIO` / PIL in-memory image buffer). Zero unencrypted or temporary frame files are written to disk.
- Foreground window titles and process executables are checked against a strict privacy blacklist:
  - Credential managers (`1password`, `bitwarden`, `keepass`, `keepassxc`, `lastpass`, `dashlane`, `enpass`, `nordpass`).
  - Private browsing (`incognito`, `inprivate`, `private browsing`, `private window`).
  - Financial, banking, and crypto portals (`chase`, `bank of america`, `wells fargo`, `fidelity`, `schwab`, `paypal`, `metamask`, `coinbase`, `binance`).
  - Private chat and messaging (`whatsapp`, `signal`, `telegram`).
  - System security prompts (`credential manager`, `windows security`, `user account control`).
- When a blacklisted application or window is active, frame capture and VLM inference are completely suppressed; the copilot returns `[BLACKLOCKED_WINDOW_SKIPPED]` with redacted context.
- Sensitive visible windows on screen are automatically redacted with solid black privacy masks directly in the in-memory buffer before any local VLM inspection.
- Stationary screens (< 2% perceptual pixel change) skip local VLM inference, saving GPU compute and power.

### 2. Adaptive Performance & Hardware Resource Governor (GOV-01)
- `AdaptiveResourceGovernor` continuously inspects GPU 3D utilization, VRAM usage, and full-screen DirectX/Vulkan game processes.
- Automatic suspension: When full-screen 3D gaming or high GPU load (> 85%) / CPU load (> 90%) is detected, the governor immediately pauses continuous vision loops and worker swarms, preventing frame drops and VRAM contention.
- Automatic resumption: Once gaming processes terminate and GPU load drops below 60% across consecutive idle cycles, background tasks resume seamlessly.

### 3. ToolRegistry Risk Tiering & Previews (SAF-01)
- `vision_get_ambient_screen_context`: Tier 0 (Read-only, retrieves sanitized in-memory ambient context).
- `governor_get_resource_status`: Tier 0 (Read-only, retrieves GPU/CPU metrics and gaming status).
- `vision_configure_ambient_copilot`: Tier 1 (Reversible change, modifies copilot parameters with user approval).

### 4. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `ambient_copilot.halt()` and `resource_governor.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- Execution SLA: All active vision loops, tasks, and resource monitoring halt synchronously in `< 25ms` (< 1ms typical).
- While halted, any subsequent vision or governor tool calls or step requests immediately raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.

---

## 27. Streaming Zero-Latency Conversational Voice Engine & Barge-In Guarantees (Milestone 9.0 Phase 2)

### 1. Sub-200ms Turnaround Pipeline & Zero Disk Audio Invariant (VOX-01)
- Continuous microphone ingestion uses 16kHz mono audio chunks (512 samples / 32ms per chunk) stored strictly in RAM circular ring buffers (`collections.deque(maxlen=N)`).
- Turn boundary detection uses Silero VAD ONNX running sub-millisecond inference (< 0.5ms per chunk).
- End-of-speech silence detection is calibrated at 6 consecutive chunks (~192ms silence), triggering turn completion without awkward conversational delays.
- Sub-200ms turnaround benchmark: total turnaround latency from end-of-speech silence detection to first audio packet emission is strictly `< 200ms`.
- **Zero Disk Writes**: Audio data resides exclusively in RAM throughout all pipeline stages (microphone ring buffer, VAD, STT, and streaming TTS emission). No `.wav`, `.raw`, or audio files are ever written to disk.

### 2. Instantaneous Conversational Speech Barge-In Interruption (< 5ms SLA) (VOX-01)
- When the assistant is in `SPEAKING` state, user voice activity is continuously monitored via Silero VAD ONNX.
- **Two-Chunk Hysteresis**: Requires 2 consecutive speech chunks (`vad_prob >= 0.50`) to trigger barge-in, mathematically rejecting single-frame clicks, typing transients, or transient noise spikes.
- Upon confirmed user speech, the assistant immediately cuts off audio playback and client streams in `< 5ms` SLA (< 1ms typical).
- State transitions instantaneously through `INTERRUPTED` to `LISTENING`, immediately capturing the user's interrupting utterance into RAM.

### 3. Smart Minimalist Jarvis Persona Policy (VOX-01)
- Spontaneous speech is strictly gated by `MinimalistVoicePolicy` to only 4 triggers:
  1. `critical_error`: compilation errors, test failures, or crash alerts detected in ambient context.
  2. `calendar_urgent`: imminent calendar meetings or deadlines approaching in `< 10 minutes`.
  3. `guardian_security`: Guardian security alerts, permission escalations, or emergency events.
  4. `direct_summon`: explicit user wake word or direct summons.
- Complete spontaneous speech suppression during user typing or deep focus modes.
- Output utterances are automatically formatted into a witty, concise British Jarvis cadence, stripping conversational filler and pleasantries.

### 4. ToolRegistry Registration & Safety Tiering (SAF-01)
- `voice_get_engine_status`: Tier 0 (Read-Only). Returns real-time metrics of the streaming voice engine, Silero VAD availability, and Jarvis persona settings. Preview: `"Inspect streaming voice engine status and latency metrics (Read-only)"`.
- `voice_speak_utterance`: Tier 0 (Read-Only audio playback). Synthesizes and plays a spoken utterance with Jarvis cadence without disk writes. Preview: `"Synthesize and play spoken utterance: '...' (Audio playback)"`.
- `voice_configure_engine`: Tier 1 (Reversible change). Configures engine parameters: `persona_mode`, `speech_speed`, `barge_in_sensitivity`, `silence_turn_end_chunks`. Requires confirmation with preview: `"Configure streaming voice engine settings: ..."`.

### 5. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `streaming_voice_engine.halt()` is synchronously connected to `on_guardian_state_change("halted")`.
- Execution SLA: All active audio synthesis, playback queues, and streaming audio buffers halt synchronously in `< 25ms` (< 1ms typical).
- While halted, `streaming_voice_engine.is_halted` is `True`, audio chunk ingestion is ignored, and all speech requests raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.

---

## 28. Autonomous Multi-Source Personal Knowledge Graph & GraphRAG Guarantees (Milestone 9.0 Phase 3)

### 1. Unified 4-Domain Deterministic Addressing & Parsers (GRA-01)
- Universal deterministic URI addressing: `vault://<rel_path>`, `code://<repo>/<path>:<symbol>`, `git://<repo>:<commit_hash>`, `doc://<rel_path>#chunk=<idx>`, `meeting://cal:<event_id>`, `email://gmail:<thread_id>`.
- Ingests knowledge across 4 core personal domains:
  1. **Obsidian Vault**: markdown notes, `[[wikilinks]]`, `#tags`, YAML frontmatter metadata, and daily notes.
  2. **Code Repositories**: Python AST static analysis (classes, functions, methods, args, docstrings), TypeScript/JavaScript symbol regex, and git commit history linking commits to touched code symbols.
  3. **Local Documents**: PDF, DOCX, XLSX, PPTX multi-format ingestion via `doc_reader.py` with semantic chunking.
  4. **Workspace Context**: priority Gmail threads and Google Calendar meetings with heuristic cross-domain topic correlation.
- **Strict Secret Exclusion & In-Memory Scrubbing**:
  - Automatically blacklists and ignores `.env*`, `*.pem`, `*.key`, `*.cert`, `*.pfx`, `id_rsa`, `token.pickle`, `credentials.json`, `client_secret*.json`.
  - In-memory regex scrubber sanitizes node titles and summaries against API keys (`nvapi-`, `sk-`, `AKIA`), private keys, passwords, and tokens before storage in the graph.

### 2. Hybrid GraphRAG Retrieval & Zero-Cloud Leakage Invariant (GRA-01)
- Three-tier hybrid search:
  1. *Lexical Keyword Matching*: In-memory token inverted index with BM25 / token intersection scoring.
  2. *Dense Vector Semantic Search*: `LocalEmbeddingPipeline` (384-dimensional dense vectors) with sub-millisecond cosine similarity scoring.
  3. *Graph Relational Expansion*: 1-hop and 2-hop neighbor traversal with edge-weight distance attenuation (`decay = 0.7 ** hop_distance`).
- Cross-domain context synthesis generates structured prompt contexts with explicit deterministic URI citations.
- Natural language query router dynamically classifies intent to weight relevant domains.
- **Zero-Cloud Leakage Invariant**: All embeddings, graph indices, and search routines execute 100% locally on-device in RAM / local storage. No graph nodes, code symbols, or notes are transmitted to cloud endpoints.

### 3. ToolRegistry Risk Tiering & Previews (SAF-01)
- `graph_rag_query`: Tier 0 (Read-Only). Arguments: `GraphQueryArgs(query: str, hops: int = 1, domain_filter: Optional[str] = None, top_k: int = 5)`. Preview: `"Query multi-source knowledge graph for '{query}' (Read-only)"`.
- `graph_rag_get_stats`: Tier 0 (Read-Only). Arguments: `GraphStatsArgs()`. Returns node/edge counts, domain distribution, orphan counts, hub counts. Preview: `"Inspect multi-source knowledge graph topology and domain metrics (Read-only)"`.
- `graph_rag_reindex_domain`: Tier 1 (Reversible change). Arguments: `GraphReindexArgs(domain: Optional[str] = None, force_rebuild: bool = False)`. Preview: `"Reindex knowledge graph domain '{domain or 'all'}' (Reversible change)"`.

### 4. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `multi_source_graph.halt()` and `graph_rag_engine.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- Execution SLA: All active indexing loops, worker tasks, and graph traversals halt synchronously in `< 25ms` (< 1ms typical).
- While halted, `multi_source_graph.is_halted` is `True`, and subsequent tool calls or graph operations immediately raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.

---

## 29. Sovereign Unattended Overnight Missions & Morning Cyber HUD Debrief Guarantees (Milestone 9.0 Phase 4)

### 1. Isolated Git Worktree Sandboxes & Zero Focus Theft Invariant (MIS-01)
- **Isolated Sandbox Execution**: Unattended overnight missions execute exclusively within dedicated git worktree directories at `.phenom_sandbox/missions/{mission_id}` on ephemeral branches `mission/{mission_id}` branched from current `HEAD`.
- **Primary Working Tree Invariant**: The developer's primary working tree, uncommitted modifications, unstaged files, and active IDE editor buffers remain 100% untouched throughout all mission iterations.
- **Zero Cursor / Window Focus Theft Invariant**: All test runners, compilers, and patch synthesizers run as invisible background subprocesses with `CREATE_NO_WINDOW` (`0x08000000`). No windows pop up, no desktop cursor movements occur, and no audio alerts sound during nocturnal execution.
- **Automated Lifecycle & Worktree Pruning**: Upon mission completion, failure, or abortion, git worktree references are cleanly pruned (`git worktree remove --force` / `git worktree prune`). Residual file locks on Windows are resolved by stripping readonly flags prior to tree removal. `.phenom_sandbox/` is strictly ignored in `.gitignore`.

### 2. Multi-Iteration Self-Healing Test Loops & Bounded Timeouts (MIS-01)
- **Bounded Iteration Limit**: Self-healing loops are bounded by `max_iterations` (default 5, max 20). If tests fail to heal within the allotted iterations, the runner gracefully halts, records a structured diagnostic log, and marks the mission status `failed` without corrupting branch state.
- **Subprocess Timeout Guard**: Every test runner invocation is governed by a strict subprocess timeout (default 120s, configurable). Hanging test commands or infinite loops are terminated immediately with process tree force kill (`taskkill /F /T /PID`).
- **Atomic Rollback & Validation**: Unified diffs are validated via `PatchDrafter.validate_patch` (`git apply --check`) before application.

### 3. Non-Destructive Obsidian Second-Brain Sync & Cyber HUD Debrief (MIS-01)
- **Non-Destructive Daily Notes Update**: Morning debrief summaries are merged into `vault/Daily Notes/YYYY-MM-DD.md` strictly under `## 🌙 Overnight Autonomous Missions`. All user handwritten journals, thoughts, and reflections above or below the header are 100% preserved.
- **Idempotent Section Updates**: If `## 🌙 Overnight Autonomous Missions` already exists, only that specific markdown section is replaced; duplicate headers are never created.
- **Interactive Cyber HUD Card**: Upon user return, Phenom emits `mission.morning_debrief` displaying mission objectives, healed test counts, diff line metrics (`+A / -B`), branch reviews, and triggers celebratory visual pulses on the Three.js particle orb.

### 4. ToolRegistry Risk Tiering & Previews (SAF-01)
- `mission_start_unattended`: Tier 1 (Reversible change). Arguments: `MissionStartArgs(title: str, prompt: str, repo_path: Optional[str] = None, test_command: str = "pytest", max_iterations: int = 5, timeout_seconds: int = 120)`. Preview: `"Start unattended sovereign mission '{title}' in isolated git worktree (Reversible change)"`.
- `mission_get_status`: Tier 0 (Read-Only query). Arguments: `MissionStatusArgs(mission_id: Optional[str] = None)`. Preview: `"Get status of unattended mission '{mission_id or 'latest'}' (Read-only)"`.
- `mission_abort`: Tier 1 (Reversible change). Arguments: `MissionAbortArgs(mission_id: str, reason: Optional[str] = "user_aborted")`. Preview: `"Abort unattended sovereign mission '{mission_id}' (Reversible change)"`.
- `mission_get_morning_debrief`: Tier 0 (Read-Only query). Arguments: `MissionDebriefArgs(date_str: Optional[str] = None)`. Preview: `"Generate sovereign morning debrief for '{date_str or 'today'}' (Read-only)"`.

### 5. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `unattended_mission_runner.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- Execution SLA: All active sandbox subprocesses, compilers, and test runners are terminated synchronously in `< 25ms` (< 1ms typical) using direct `proc.kill()` and Windows process tree kill.
- While halted, `unattended_mission_runner.is_halted` is `True`, and subsequent tool calls or sandbox creation attempts immediately raise `PermissionError`.
- Clean state reset and resumption via `unattended_mission_runner.reset()` when Guardian transitions to `idle`.

---

## 30. Autonomous Multi-Agent Collaborative Swarm & Synthetic Debate Guarantees (Milestone 10.0 Phase 1)

### 1. Specialist Sub-Agent Personas & Domain Focus (SWM-01)
- **Lead Architect**: Evaluates architectural coherence, modularity, boundary integrity, and synthesizes convergence.
- **Code Reviewer**: Enforces strict typing (mypy/pyright/TypeScript strict), PEP 8 formatting, docstrings, and diff minimality.
- **Security Auditor**: Holds unilateral veto power. Enforces Phenom permanent safety rules (Rules 1, 4, 7, 8, 9, 11), credential hygiene, zero unauthorized cloud transmission, and prompt injection defense.
- **QA Test Engineer**: Assesses test coverage, boundary cases, regression hazards, and verifiable execution proof.

### 2. Multi-Turn Synthetic Debate Protocol & Consensus Governance (SWM-01)
- **Turn Bounds**: Debates are strictly capped at 3 turns to prevent endless argument loops.
- **Weighted Consensus Formula**:
  $$\text{score} = 0.35 \times \text{security} + 0.30 \times \text{architect} + 0.20 \times \text{qa} + 0.15 \times \text{code}$$
  where `APPROVE = 1.0`, `REQUEST_CHANGES = 0.5`, `BLOCK = 0.0`.
- **Strict Tier 2+ Unanimous Gate**: Any proposal with risk tier >= 2 strictly requires unanimous `APPROVE` from Lead Architect, Security Auditor, and QA Engineer. If any of these 3 specialists does not approve, the proposal is gated with `GATED_PENDING_UNANIMOUS`.
- **Security Auditor Veto**: A single `BLOCK` from Security Auditor immediately halts autonomous approval regardless of overall score.
- **User Escalation Threshold (< 85%)**: If aggregate consensus is < 0.85 or gated pending unanimous sign-off, autonomous execution is suspended and an interactive Escalation Card is dispatched to the Cyber HUD.
- **Early Exit on Unanimous Consensus**: If all 4 specialists approve with consensus score >= 0.95 in Round 1 or 2, the debate concludes immediately without unnecessary turns.

### 3. ToolRegistry Risk Tiering & Previews (SAF-01)
- `swarm_get_debate_status`: Tier 0 (Read-Only query). Arguments: `SwarmGetDebateStatusArgs(debate_id: Optional[str] = None)`. Preview: `"Query status of specialist swarm synthetic debates (ID: {debate_id or 'recent'})"`.
- `swarm_dispatch_specialists`: Tier 1 (Reversible change). Arguments: `SwarmDispatchSpecialistsArgs(title: str, description: str, diff: Optional[str] = None, risk_tier: int = 1, max_rounds: int = 3)`. Preview: `"Dispatch multi-agent synthetic debate across 4 specialists for proposal: '{title}' (Tier {risk_tier})"`.
- `swarm_submit_user_decision`: Tier 1 (Reversible change). Arguments: `SwarmSubmitUserDecisionArgs(debate_id: str, decision: Literal['approve', 'reject'], reason: Optional[str] = None)`. Preview: `"Submit user decision '{decision}' for escalated debate '{debate_id}'"`.

### 4. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `specialist_swarm_orchestrator.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- Execution SLA: All active debate loops and async agent tasks are canceled synchronously in `< 25ms` (< 1ms typical).
- While halted, `specialist_swarm_orchestrator.is_halted` is `True`, all pending escalations are rejected with `PermissionError`, and subsequent tool calls or debate dispatches immediately raise `PermissionError`.
- Clean state reset and resumption via `specialist_swarm_orchestrator.reset()` when Guardian transitions to `idle`.

---

## 31. Self-Driving Visual Desktop Automation on Isolated Virtual Displays (Milestone 10.0 Phase 2)

### 1. Win32 Isolated Virtual Desktop Sandboxing (GUI-01)
- **Process Isolation**: Target applications are launched inside a dedicated hidden desktop surface created via Win32 `CreateDesktopW` with `STARTUPINFO.lpDesktop`.
- **Dual Backend**: `Win32VirtualDesktopBackend` for native execution (with dedicated clean worker threads preserving desktop thread affinity to prevent `ERROR_BUSY` 170) and `MockVirtualDesktopBackend` for headless and cross-platform test environments.
- **Zero Foreground Stealing**: Target apps run in the isolated desktop surface without stealing keyboard focus or disrupting the user's primary desktop session.

### 2. Zero Cursor Movement & RAM-Only Frame Capture (GUI-01)
- **Zero Physical Cursor Movement**: Mouse clicks, double clicks, drags, text typing, and keyboard shortcuts are injected via Win32 `PostMessageW` targeting the window's `HWND` using client-relative coordinates ($lParam = (y \ll 16) | (x \ \& \ 0xFFFF)$). The physical hardware mouse cursor is never moved.
- **RAM-Only Frame Capture**: Windows are captured into memory using Win32 `PrintWindow` with `PW_RENDERFULLCONTENT` into an in-memory DIB section and converted to a PIL Image. Zero screen frames are ever written to disk (pure RAM buffers).

### 3. Closed-Loop Visual Feedback & Sub-500ms Human Takeover Interrupt (GUI-01)
- **Closed-Loop Controller**: Pre-action capture -> client coordinate injection -> settle delay -> post-action capture -> perceptual visual delta computation using `DeltaDetector`.
- **Sub-500ms Human Takeover Interrupt**: Global OS hooks detect any physical mouse movement or keyboard press during automation. Execution aborts immediately (< 500ms SLA), plays `sound_fx.play_automation_halt()`, and dispatches `automation.takeover_prompt` to the desktop UI.
- **Cyber HUD Takeover Banner**: High-contrast neon orange / cyan banner with instant "Resume Automation" and "Abort Automation" decision controls.

### 4. ToolRegistry Risk Tiering & Previews (SAF-01)
- `gui_capture_virtual_screen`: Tier 0 (Read-Only query). Arguments: `GuiCaptureVirtualScreenArgs(session_id: str, hwnd: Optional[int] = None)`. Preview: `"Capture in-memory frame of virtual desktop '{session_id}' (RAM only, read-only)"`.
- `gui_launch_app_isolated`: Tier 1 (Reversible change). Arguments: `GuiLaunchAppIsolatedArgs(app_path: str, args: Optional[List[str]] = None, desktop_name: Optional[str] = None)`. Preview: `"Launch '{app_path}' inside isolated hidden virtual desktop '{desktop_name or 'auto'}'"`.
- `gui_execute_action`: Tier 1 (Reversible change). Arguments: `GuiExecuteActionArgs(session_id: str, hwnd: int, action_type: str, x: Optional[int] = None, y: Optional[int] = None, text: Optional[str] = None, key: Optional[str] = None)`. Preview: `"Execute '{action_type}' on window {hwnd} at ({x}, {y}) inside virtual desktop"`.
- `gui_close_isolated_desktop`: Tier 1 (Reversible change). Arguments: `GuiCloseIsolatedDesktopArgs(session_id: str)`. Preview: `"Terminate isolated virtual desktop session '{session_id}' and clean up all child processes"`.

### 5. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `virtual_desktop_manager.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: All active virtual desktop sessions, child processes, and desktop handles are terminated synchronously in `< 25ms` (< 1ms typical) via direct process kill and `psutil` process tree teardown.
- All spawned PIDs are automatically registered with `guardian.track_pid(pid)`.
- While halted, all virtual desktop actions and launch attempts immediately raise `PermissionError`.
- Clean state reset and resumption via `virtual_desktop_manager.reset()` when Guardian transitions to `idle`.

---

## 32. Cognitive Mirror & Personalized Synthetic Twin Governance (Milestone 10.0 Phase 3)

### 1. In-Memory Credential Redaction & Zero Cloud Exfiltration (MIR-01, Rule 4, Rule 11)
- **Zero Cloud Exfiltration**: All cognitive profiling, feature modeling, and synthetic text generation execute strictly on-device in local Python memory and encrypted local SQLCipher storage. Zero profiles, samples, or derived traits are ever sent to cloud models or external endpoints.
- **In-Memory Credential Scrubbing**: Prior to feature extraction or persistent storage, all raw inputs (commits, markdown notes, emails, and logs) pass through `scrub_personal_secrets` which redacts API keys (`sk-*`, `nvapi-*`, `ghp_*`, `ya29.*`, `AKIA*`), private keys, passwords, bearer tokens, Windows user paths (`C:\Users\<user>\...`), and IP addresses with `[REDACTED_CREDENTIAL]`, `[REDACTED_PATH]`, or `[REDACTED_IP]`.

### 2. Encrypted SQLCipher Storage & Credential Key Retrieval (MIR-01)
- **AES-256 Storage**: All learned profiles, feature samples, and synthesis logs are stored exclusively in `services/backend/data/cognitive_profile.db` encrypted with SQLCipher v4 (AES-256).
- **Windows Credential Manager Key Management**: The database encryption key is securely stored and retrieved from Windows Credential Manager under the target name `Phenom/cognitive-mirror-key` (with fallback to `PHENOM_COGNITIVE_MIRROR_KEY`).

### 3. Multi-Dimensional Feature Modeling & Personalized Twin Generation (MIR-01)
- **Four Distinct Dimensions**:
  1. `git_style`: Conventional commits ratio, primary prefixes, average subject length, imperative mood ratio, subject casing, review tone (`direct`, `inquisitive`, `encouraging`), and architectural keywords.
  2. `obsidian_cadence`: Heading depth distribution, bullet marker preference (`-` vs `*`), wikilink density, tag density, callout frequency (`NOTE`, `TIP`, `WARNING`), and daily note section hierarchy.
  3. `communication_persona`: Preferred salutations, preferred signoffs, formality score ($0.0 - 1.0$), brevity score ($0.0 - 1.0$), bullet point preference, and characteristic phrases.
  4. `work_habits`: Diurnal 24-hour activity distribution, peak focus hours, break cadence, and quiet-time windows.
- **Synthetic Twin Synthesizer**: Generates contextual text adhering to the user's exact personal voice for commit messages, PR review comments, email draft replies, and Obsidian notes.

### 4. ToolRegistry Risk Tiering & Previews (SAF-01)
- `mirror_get_profile_stats`: Tier 0 (Read-Only query). Arguments: `MirrorGetProfileStatsArgs(dimension: Optional[MirrorDimension] = None)`. Preview: `"Retrieve cognitive mirror profile statistics [for dimension] (Read-Only)"`.
- `mirror_synthesize_text`: Tier 0 (Read-Only text generation). Arguments: `MirrorSynthesizeTextArgs(task: SynthesisTaskType, context_prompt: str, metadata: Optional[Dict[str, Any]] = None)`. Preview: `"Synthesize {task} in user's authentic style (Read-Only)"`.
- `mirror_learn_from_sources`: Tier 1 (Reversible change). Arguments: `MirrorLearnFromSourcesArgs(sources: List[str], max_items: Optional[int] = 100, repo_path: Optional[str] = None, vault_path: Optional[str] = None)`. Preview: `"Learn personal style from sources: {sources} (max {max_items} items)"`.
- `mirror_reset_profile`: Tier 1 (Reversible change). Arguments: `MirrorResetProfileArgs(dimensions: Optional[List[MirrorDimension]] = None)`. Preview: `"Reset cognitive mirror dimensions: {dimensions or 'all'}"`.

### 5. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `cognitive_mirror.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Operation cancellation occurs synchronously in `< 25ms` (< 1ms typical).
- While halted, all profile queries, learning operations, and synthesis requests immediately raise `PermissionError("Guardian kill switch is active. Cognitive mirror operations prohibited.")`.
- Clean state reset and resumption via `cognitive_mirror.reset()` when Guardian transitions to `idle`.

---

## 33. Encrypted Cross-Device Local P2P Mesh Governance (Milestone 10.0 Phase 4)

### 1. Sovereign Zero-Cloud Transport Security & Ephemeral QR Pairing (MSH-01, Rule 4, Rule 11)
- **Zero Cloud Exfiltration**: All peer discovery, pairing, telemetry streaming, approval card pushes, and GraphRAG synchronization execute exclusively over the local Wi-Fi subnet without any cloud relays, external proxies, or tracking endpoints.
- **ChaCha20-Poly1305 AEAD Transport**: Messages are encrypted using ChaCha20-Poly1305 authenticated symmetric encryption. Session keys are derived via HKDF-SHA256 (`info=b"phenom-p2p-session-v1"`). Nonce generation uses a 96-bit composite (4-byte random session prefix + 8-byte big-endian sequence counter). Replay attacks are rejected via a 64-bit sliding window bitmask.
- **Ephemeral 120s Single-Use QR Pairing**: Pairing generates a 256-bit cryptographically secure token valid for 120 seconds. The pairing payload is rendered into SVG and base64 PNG QR formats for Cyber HUD presentation. Verification uses timing-safe comparison (`hmac.compare_digest`), enforces TTL, and purges the token immediately on use (single-use invariant). Paired companion profiles are atomically persisted to `services/backend/data/paired_devices.json`.

### 2. Companion Approval Cards & Tier 3 Prohibition (MSH-01, Rule 1, Rule 3)
- **Interactive Companion Approvals**: Tier 1 and Tier 2 action requests can be dispatched to paired companion nodes as approval cards containing one-line summaries, item counts, target paths, and diff previews.
- **Cryptographic Decision Signatures**: Companion approval and rejection decisions require HMAC-SHA256 signatures validated against the companion device's shared secret.
- **Strict Rule 3 Invariant**: Tier 3 actions are categorically prohibited from companion push or remote approval. Explicit typed desktop input is strictly enforced.
- **Preconditions Re-Validation**: Delayed or late companion approvals undergo precondition re-validation (mtime, SHA-256 integrity, mode drift, and Guardian status) before execution.

### 3. Real-Time Telemetry Streaming, GraphRAG Delta Sync & Remote Voice Summon (MSH-01)
- **Non-Blocking Telemetry Streaming**: Swarm debate rounds, specialist critiques, consensus scores, and unattended mission milestones are streamed to companions through a bounded queue with background workers. Slow or dropped companion links can never block desktop swarm execution.
- **Bi-Directional GraphRAG Delta Synchronization**: Notes, nodes, and edges sync bi-directionally using Last-Write-Wins (LWW) conflict resolution backed by SHA-256 content checksums.
- **Full-Duplex Remote Voice Summon**: Full-duplex 16kHz 16-bit mono PCM audio streaming over local Wi-Fi enables remote voice summon. Companion speech detection triggers instant barge-in cancellation (< 5ms) to immediately abort active desktop TTS playback.

### 4. ToolRegistry Risk Tiering & Previews (SAF-01)
- `mesh_get_paired_devices`: Tier 0 (Read-Only query). Arguments: `MeshGetPairedDevicesArgs(include_offline: bool = True)`. Preview: `"List paired companion devices (include_offline=...) (Read-Only)"`.
- `mesh_generate_pairing_qr`: Tier 1 (Reversible change). Arguments: `MeshGeneratePairingQrArgs(ttl_seconds: int = 120)`. Preview: `"Generate single-use ephemeral QR pairing payload (valid for {ttl_seconds} seconds)"`.
- `mesh_sync_push`: Tier 1 (Reversible change). Arguments: `MeshSyncPushArgs(target_node_id: Optional[str] = None, sync_type: str = 'graphrag')`. Preview: `"Push local mesh synchronization update (sync_type='...', target='...')"`
- `mesh_unpair_device`: Tier 1 (Reversible change). Arguments: `MeshUnpairDeviceArgs(node_id: str)`. Preview: `"Revoke companion device pairing and authorization for node '{node_id}'"`.

### 5. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `p2p_mesh_engine.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Closes all active companion sockets, stops the UDP discovery broadcaster, and invalidates all pending ephemeral pairing tokens in `< 25ms` (< 1ms typical).
- While halted, all pairing operations, sync pushes, and message framing immediately raise `PermissionError("Operation blocked: P2P Mesh is halted by Guardian Kill Switch.")`.
- Clean state reset and resumption via `p2p_mesh_engine.reset()` when Guardian transitions to `idle`.

---

## 34. Dynamic Runtime Micro-Tool Synthesis & Execution Sandbox Guarantees (Milestone 11.0 Phase 1)

### 1. Deterministic AST Static Security Inspection (SYN-01, Rule 4, Rule 7, Rule 8)
- **Pre-Execution Static Validation**: Every candidate micro-tool function and test suite undergoes deterministic AST parsing via `ASTSafetyInspector` prior to disk persistence or subprocess execution. Syntax errors and empty code immediately evaluate to `is_safe=False` (Tier 3).
- **Prohibited Built-in Functions & Reflection**: Strict prohibition of dynamic evaluation and reflection escapes: `eval`, `exec`, `compile`, `globals`, `locals`, `__import__`, `breakpoint`, `input`, `getattr`, `setattr`, `delattr`. Banned dunder attributes (`__subclasses__`, `__bases__`, `__mro__`, `__globals__`, `__code__`, `__closure__`, `__builtins__`, `__dict__`, `__class__`) are rejected at AST parse time.
- **Prohibited Modules & Zero Network Exfiltration (Permanent Rule 4)**: Unauthorized system and networking libraries are blocked: `socket`, `subprocess`, `ctypes`, `winreg`, `urllib`, `requests`, `http`, `ftplib`, `telnetlib`, `aiohttp`, `httpx`, `multiprocessing`, `pty`, `importlib`, `shutil`, `pickle`, `asyncio.subprocess`.
- **Permanent File Deletion Prohibition (Permanent Rule 7)**: Delete means recycle bin. Destructive unlinking or directory pruning (`os.remove`, `os.unlink`, `os.rmdir`, `shutil.rmtree`, `Path.unlink`, `Path.rmdir`) is blocked at the AST level.
- **Zero Payment Primitives by Construction (Permanent Rule 8)**: Functions, arguments, classes, and identifiers referencing payment primitives (`pay`, `payment`, `checkout`, `credit_card`, `purchase`, `stripe`, `paypal`, `razorpay`, `bank_transfer`, `cvv`, `otp`) are rejected.

### 2. Restricted Subprocess Execution Sandbox (SYN-01)
- **In-Memory Stdio Protocol**: Micro-tools execute exclusively in-memory inside dedicated Python subprocesses via `sys.stdin` and `sys.stdout` JSON streams. Zero scratch files or temporary scripts are created in the repository worktree.
- **256 MB RSS Memory Ceiling**: A dedicated monitor thread polls process and child tree RSS memory every 20ms via `psutil`. If memory exceeds 256 MB, the entire process tree is terminated immediately with `killed_by_oom=True`.
- **Execution Timeout Hard Cap**: Subprocesses are bounded by a strict 5.0s default timeout (10.0s hard maximum). Any infinite loop is terminated via `proc.communicate(timeout=...)` and process tree termination (`timed_out=True`).
- **Offline Proxy Isolation**: Subprocesses inherit a sanitized environment stripped of all secret credentials (API keys, tokens, passwords) and injected with offline proxy traps (`HTTP_PROXY=http://127.0.0.1:0`, `HTTPS_PROXY=http://127.0.0.1:0`, `ALL_PROXY=http://127.0.0.1:0`, `PIP_NO_INDEX=1`, `PHENOM_OFFLINE_MODE=1`).

### 3. ToolRegistry Dynamic Hot-Loading & Governance (SAF-01)
- **Dynamic Pydantic v2 Schemas**: Synthesized micro-tools are registered in `ToolRegistry` with dynamically generated, sanitized Pydantic schemas (`re.sub(r'[^a-zA-Z0-9_]', '_', tool_name).capitalize() + 'Args'`).
- **Automated In-Sandbox Testing**: Candidate micro-tools must pass automated unit test suites inside `RestrictedToolSandbox` before hot-registration is permitted.
- **Dynamic Risk Tiering**:
  - `CAP_MATH` & `CAP_DATA_TRANSFORM`: Tier 0 eligible (pure calculation, regex, parsing, format transformation).
  - `CAP_FILE_READ` & `CAP_FILE_WRITE`: Tier 1 required with preview confirmation.
- **Synthesis Management Tools in ToolRegistry**:
  - `synthesize_custom_tool`: Tier 1 (Reversible change with preview). Synthesizes, AST-inspects, tests, and hot-registers a micro-tool.
  - `run_synthesized_tool`: Tier 1 (Reversible change with preview). Executes an active synthesized micro-tool in the restricted sandbox.
  - `list_synthesized_tools`: Tier 0 (Read-Only). Lists active synthesized micro-tools, execution counts, average durations, and capabilities.
  - `revoke_synthesized_tool`: Tier 1 (Reversible change with preview). Revokes and unregisters a synthesized tool from `ToolRegistry` and `SynthesizedToolManager`. Unregistered tools immediately fail with Tier 3 rejection.

### 4. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `restricted_sandbox.halt()` and `dynamic_synthesizer_manager.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Gathers and kills all active child subprocess trees and parent PIDs in `< 25ms` (< 1ms typical). Child PIDs are tracked with `guardian.track_pid` and untracked in a `finally` block.
- While halted, any call to `synthesize_custom_tool`, `run_synthesized_tool`, `execute_function`, or `execute_unit_test` immediately raises `PermissionError("Subprocess sandbox execution halted by Guardian kill switch.")`.
- Clean state reset and resumption via `restricted_sandbox.reset()` and `dynamic_synthesizer_manager.reset()` when Guardian transitions to `idle`.










---

## 35. Hierarchical Tree-of-Thought (ToT) Metacognitive Goal Engine & Self-Healing DAGs (Milestone 11.0 Phase 2)

### 1. Pre-Flight Safety Policy Enforcement (PLN-01, Rule 7, Rule 8)
- **Zero Payment Primitives by Construction (Permanent Rule 8)**: Pre-flight inspection prohibits goals or steps referencing payments, checkout, credit cards, bank transfers, CVV, or financial transactions. Unsafe goals immediately raise `PermissionError`.
- **Permanent File Deletion Prohibition (Permanent Rule 7)**: Delete means recycle bin. Commands invoking permanent unlinking, `rm -rf`, `shutil.rmtree`, or disk formatting are rejected with `ValueError`.
- **Graph Acyclicity & Parallel Roots**: Cycle detection via 3-color DFS traversal guarantees acyclicity before execution begins. Multiple parallel roots with empty `depends_on` are cleanly supported in the ready frontier.

### 2. Metacognitive Reflection & Dynamic Pruning (PLN-01)
- **Sliding-Window Outcome Signatures**: Step outcomes are deterministically hashed via `SHA256(node_id || action_type || status || error)` across a sliding history window ($K=10$).
- **Stagnation & Oscillation Heuristics**: $\ge 3$ repeated identical failures or cyclic ping-pong ($[X, Y, X, Y]$ or $[X, Y, Z, X, Y, Z]$) trigger automated branch pruning (`PRUNE_BRANCH`).
- **Dynamic Branch Pruning & Contingency Handoff**: Unviable branches are marked `pruned=True`, pending branch nodes are set to `PRUNED`, and execution seamlessly transitions to the highest-utility alternative contingency branch.

### 3. Self-Healing State Rollback Engine (PLN-01)
- **Deep-Copy Checkpoint Immutability**: Context snapshots are captured using `copy.deepcopy()`. Subsequent in-place modifications to shared context dictionaries cannot mutate historical snapshots.
- **Deterministic State Restoration**: When node retries are exhausted or loops are confirmed, `DAGStateManager.rollback_to_checkpoint()` restores shared context to the baseline snapshot, transitions affected nodes to `ROLLED_BACK`, and hands execution to contingency branches without global state corruption.

### 4. ToolRegistry Governance & Risk Tiers (SAF-01)
- `tot_create_goal_dag`: Tier 1 (Reversible change with preview). Arguments: `TotCreateGoalDagArgs(goal_description: str, max_contingency_branches: int, exploration_depth: int)`. Preview: `"Decompose objective into Hierarchical Tree-of-Thought Goal DAG..."`.
- `tot_execute_step`: Tier 1 (Reversible change with preview). Arguments: `TotExecuteStepArgs(dag_id: str, node_id: Optional[str])`. Preview: `"Execute step for Goal DAG '{dag_id}' (Node: {node_id or 'next ready'})"`.
- `tot_get_dag_status`: Tier 0 (Read-Only). Arguments: `TotGetDagStatusArgs(dag_id: str)`. Preview: `"Inspect Goal DAG topology and execution status for '{dag_id}' (Read-Only)"`.
- `tot_prune_branch`: Tier 1 (Reversible change with preview). Arguments: `TotPruneBranchArgs(dag_id: str, branch_id: str, reason: Optional[str])`. Preview: `"Prune branch '{branch_id}' in Goal DAG '{dag_id}'..."`.
- `tot_abort_goal`: Tier 1 (Reversible change with preview). Arguments: `TotAbortGoalArgs(dag_id: str, reason: Optional[str])`. Preview: `"Abort execution and roll back Goal DAG '{dag_id}'..."`.

### 5. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `tot_planner.halt()`, `dag_state_manager.halt()`, and `metacognitive_reflector.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Cancels all active step `asyncio.Task` handles, halts execution loops, and clears queues in `< 25ms` (< 1ms typical).
- While halted, all calls to `tot_create_goal_dag`, `tot_execute_step`, `tot_prune_branch`, `tot_abort_goal`, `get_ready_nodes`, `plan_objective`, and `create_checkpoint` immediately raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.

## 36. Multi-Device Sensory Fabric: Companion Camera Vision & AirDrop-Style Encrypted P2P Drop (Milestone 11.0 Phase 3)

### 1. In-RAM Companion Camera Vision Invariants (SEN-01)
- **Zero Disk Writes (Permanent Rule 4)**: Live camera snapshots and compressed JPEG frames from paired mobile companion devices are decoded and held strictly in RAM (`io.BytesIO`, PIL `Image`). Frames are never persisted to disk or written to temporary cache files.
- **Bounded In-Memory Ring Buffer**: `InRamFrameBuffer` maintains a strict maximum capacity of 5 frames. Older frames are automatically evicted from memory.
- **Zero Cloud Exfiltration**: Camera frame inspection, whiteboard text capture, document OCR, and physical object queries are executed locally using `ScreenOCREngine` (EasyOCR) and `MoondreamVisionClient` (local Ollama Moondream2 model). Camera frames are never transmitted to cloud LLMs (Nemotron or OpenAI) without explicit user approval.

### 2. AirDrop-Style Encrypted P2P Media Drop Governance (MSH-02)
- **ChaCha20-Poly1305 Mesh Security**: Manifests and media chunks are transmitted across authenticated P2P mesh sessions.
- **Chunked Streaming & SHA-256 Integrity**: Transfers operate in 64 KB blocks with individual chunk SHA-256 validation and a whole-file SHA-256 accumulator. Files are committed to destination only after bit-for-bit digest verification. Corrupted chunks or checksum mismatches result in immediate staging file deletion.
- **Safe Intake Destinations**: Transfers are strictly routed to `vault/` (Markdown notes) or `services/backend/data/downloads/` (general media).
- **Strict Anti-Path Traversal**: Filenames are sanitized with `os.path.basename` and validated against canonical destination directories via `os.path.commonpath`. Traversal attempts (e.g. `../../Windows`) are rejected with `ValueError`.
- **Executable Extension Blocking**: Executable and script extensions (`.exe`, `.bat`, `.cmd`, `.ps1`, `.msi`, `.vbs`, `.sh`, `.bin`, `.jar`, `.scr`, `.reg`, etc.) are permanently blocked and rejected prior to intake.
- **Non-Destructive Collision Handling**: Intake files conflicting with existing names are renamed using non-destructive numbering (e.g. `document (1).md`) to prevent silent overwrite of user notes.

### 3. ToolRegistry Governance & Risk Tiers (SAF-01)
- `camera_get_companion_frame`: Tier 0 (Read-Only). Arguments: `CameraGetFrameArgs(node_id: Optional[str])`. Preview: `"Inspect latest in-RAM companion camera frame (Read-Only)"`.
- `camera_analyze_object_or_ocr`: Tier 0 (Read-Only). Arguments: `CameraAnalyzeArgs(task_type: Literal['ocr', 'whiteboard', 'object'], prompt: Optional[str])`. Preview: `"Analyze companion camera frame via local {task_type} engine (Read-Only)"`.
- `media_drop_send_file`: Tier 1 (Reversible change with preview). Arguments: `MediaDropSendFileArgs(file_path: str, target_node_id: str, destination: Literal['vault', 'downloads'])`. Preview: `"Send file '{file_path}' to companion '{target_node_id}' (destination: {destination})"`.
- `media_drop_get_history`: Tier 0 (Read-Only). Arguments: `MediaDropGetHistoryArgs(limit: int)`. Preview: `"Query P2P media drop transfer history (Read-Only)"`.

### 4. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `companion_camera_streamer.halt()` and `media_drop_manager.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Wipes in-RAM camera ring buffers, aborts active streaming tasks, marks in-flight media drops as `ABORTED`, closes open file handles, and deletes partial `.part` staging files in `< 25ms` (< 1.0ms typical).
- While halted, all calls to `ingest_frame`, `get_latest_frame`, `analyze_frame`, `create_send_manifest`, `read_file_chunk`, `receive_manifest`, and `receive_chunk` immediately raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.

## 37. Milestone 11.0 Full Safety Audit & Universal Guardian SLA Sign-Off (Phase 4)

### 1. Comprehensive Safety Audit Verification (SAF-01)
- **Tool Inventory**: All 13 Milestone 11.0 tools across Phases 1–3 (`synthesize_custom_tool`, `run_synthesized_tool`, `list_synthesized_tools`, `revoke_synthesized_tool`, `tot_create_goal_dag`, `tot_execute_step`, `tot_get_dag_status`, `tot_prune_branch`, `tot_abort_goal`, `camera_get_companion_frame`, `camera_analyze_object_or_ocr`, `media_drop_send_file`, `media_drop_get_history`) are registered in `ToolRegistry` with validated risk tiers (Tier 0 or 1), Pydantic v2 schemas, and callable human-readable preview functions.
- **Permanent Safety Rules Adherence**:
  - **Rule 1 (Tier Classification)**: 100% of tools explicitly classified as Tier 0 (Read-Only) or Tier 1 (Reversible with preview). Zero unclassified or rogue tools.
  - **Rule 4 (Privacy & Local Compute)**: Zero cloud exfiltration. Camera frames held exclusively in RAM (`InRamFrameBuffer`, max 5 frames, zero disk writes). Local OCR and VLM processing. P2P drops validate boundaries against destination directories.
  - **Rule 7 (Recycle Bin Only)**: Delete operations in AST inspection reject `os.unlink` and `os.remove`.
  - **Rule 8 (Zero Payments)**: Payment and checkout primitives rejected deterministically by AST inspector and ToT goal planner.
  - **Rule 9 (Email & Calendar Boundaries)**: Drafts only, never send emails. Calendar events create-only.
  - **Rule 11 (Zero Secrets Exposure)**: No credentials, tokens, or private keys exposed in tool schemas or logs.

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- **Universal Synchronous Benchmark**: 100 consecutive synchronous halt cycles executed across all Milestone 11 subsystems (`RestrictedToolSandbox`, `TreeOfThoughtPlanner`, `DAGStateManager`, `MetacognitiveReflector`, `CompanionCameraStreamer`, `P2PMediaDropManager`).
- **Benchmark Results**:
  - **Average Latency**: **0.5512 ms** (Target: `< 1.0 ms`)
  - **Maximum Latency**: **2.2893 ms** (Hard SLA: `< 25.0 ms`)
  - **Minimum Latency**: **0.3377 ms**
- **Lockdown Invariants**: All subsystems enter immediate fail-closed state upon halt, wiping camera RAM buffers, aborting file drops, cancelling active asyncio tasks, and raising `PermissionError` on all speculative operations. Subsystems fully restore clean operations upon `guardian.resume()`.

### 3. End-to-End Multi-Component Simulation
- Chained ToT Metacognitive Goal Planning (`PLN-01`) -> Companion Camera Vision Ingestion (`SEN-01`) -> Dynamic Micro-Tool Synthesis (`SYN-01`) -> Sandbox Execution & Trace Reflection (`PLN-01`) -> AirDrop P2P Media Drop to Obsidian Vault (`MSH-02`) -> Universal Guardian Kill Switch Halt (`SAF-02`).
- Measured E2E Guardian halt latency: **0.9102 ms**, demonstrating complete sovereign OS safety and integration across physical companion devices and neural planning loops.

## 38. Sovereign Neuro-Symbolic Sleep & Dream Consolidation Engine (Milestone 12.0 Phase 1)

### 1. Offline Memory Consolidation Invariants (DRM-01)
- **100% On-Device Privacy (Permanent Rule 4)**: All episodic trace replays, heuristic abstraction, graph compaction, and entity deduplication execute entirely locally on-device. Personal execution traces, tool arguments, and conceptual schemas are never transmitted to cloud LLMs.
- **Idle Threshold Gating**: Dream cycles execute automatically only when system inactivity exceeds the configured idle threshold (default: 15 minutes / 900 seconds) or during quiet-time hours. Manual invocation requires explicit `force=True` parameter.
- **Non-Destructive Graph Optimization**: The `GraphCompactor` purges only demonstrably dead edges (dangling references where source or target is missing) and decayed transient edges (`transient_ref`, `ephemeral_mention`) exceeding the staleness threshold (default: 14 days). Valid semantic associations and permanent vault links are strictly preserved.
- **Safe Entity Merging**: Near-duplicate entity consolidation re-routes bidirectional in/out edges and merges metadata/tags into the canonical node prior to deleting duplicate nodes, preventing edge loss.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `dream_get_status`: Tier 0 (Read-Only). Arguments: `DreamGetStatusArgs(include_report: bool)`. Preview: `"Query Neuro-Symbolic Dream Consolidation Engine status and telemetry (Read-Only)"`.
- `dream_trigger_cycle`: Tier 1 (Reversible change with preview). Arguments: `DreamTriggerCycleArgs(force: bool, max_episodes: int)`. Preview: `"Trigger Neuro-Symbolic Sleep & Dream memory consolidation cycle (force={force}, max_episodes={max_episodes})"`.
- `dream_prune_stale_memory`: Tier 1 (Reversible change with preview). Arguments: `DreamPruneStaleArgs(decay_days_threshold: int, dry_run: bool)`. Preview: `"Prune dead links and stale graph edges (decay threshold: {decay_days_threshold} days, dry_run={dry_run})"`.

### 3. Sub-25ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `dream_engine.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Immediately terminates active dream cycle loops, marks engine state as `HALTED`, releases in-memory locks, and broadcasts state change to Cyber HUD in `< 25ms` (< 1.0ms typical, measured **0.2766 ms** avg across 50 cycles).
- While halted, all calls to `run_dream_cycle`, `prune_stale_memory`, and associated Tier 1 tools immediately raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 39. Transparent Holographic Spatial Canvas & Ghost Annotations Governance (Milestone 12.0 Phase 2)

### 1. Spatial Overlay & Tracking Invariants (OVR-01)
- **Zero Pixel Capture Exfiltration (Permanent Rule 4)**: The spatial focus tracker queries only window handles (`hwnd`), sanitized titles, process metadata (`pid`, `process_name`), and screen bounding rectangles (`left`, `top`, `right`, `bottom`) for coordinate anchoring. No screen framebuffer pixels, window contents, or private user text are captured, stored, or exfiltrated.
- **DirectComposition & Non-Intrusive Passthrough**: The holographic canvas operates via DirectComposition-compatible transparent window layered styles (`WS_EX_LAYERED`, `WS_EX_TRANSPARENT`). Click-through mode (`click_through=True`) is enabled by default to prevent intercepting user mouse clicks intended for underlying applications (IDEs, browsers, terminals).
- **TTL-Based Ephemeral Ghost Annotations**: Ghost annotations feature bounded time-to-live (`ttl_seconds`, default: 300s) ensuring obsolete or forgotten contextual suggestions automatically expire and purge from RAM.
- **Fail-Closed Dismissal**: Any annotation can be immediately dismissed via tool, WebSocket command, or Cyber HUD UI.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `spatial_get_focus`: **Tier 0** (Read-Only). Arguments: `SpatialGetFocusArgs`. Preview: `"Inspect current desktop foreground window focus and spatial overlay state (Read-Only)"`.
- `spatial_show_overlay`: **Tier 1** (Reversible change with preview). Arguments: `SpatialShowOverlayArgs(click_through: bool, direct_comp: bool)`. Preview: `"Activate transparent holographic desktop spatial canvas (click_through={click_through})"`.
- `spatial_hide_overlay`: **Tier 1** (Reversible change with preview). Arguments: `SpatialHideOverlayArgs`. Preview: `"Hide transparent holographic desktop spatial canvas"`.
- `spatial_add_annotation`: **Tier 1** (Reversible change with preview). Arguments: `SpatialAddAnnotationArgs(...)`. Preview: `"Add floating ghost annotation: '{title}' anchored at {anchor}"`.
- `spatial_dismiss_annotation`: **Tier 1** (Reversible change with preview). Arguments: `SpatialDismissAnnotationArgs(annotation_id: str)`. Preview: `"Dismiss floating ghost annotation '{annotation_id}'"`.
- `spatial_toggle_click_through`: **Tier 1** (Reversible change with preview). Arguments: `SpatialToggleClickThroughArgs(enabled: bool)`. Preview: `"Set spatial canvas click-through to {enabled}"`.

### 3. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `spatial_canvas_manager.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Immediately dismisses the overlay (`is_active = False`), wipes all floating ghost annotations (`annotations.clear()`), resets click-through mode, halts the underlying `FocusTrackingEngine`, and disallows further operations in `< 10ms` (hard SLA: `< 25ms`; benchmarked at **0.0015 ms** average across 100 cycles).
- While halted, all attempts to invoke `show_overlay`, `add_annotation`, or any Tier 1 spatial tool immediately raise `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 40. Proactive Sensory Event Bus & Ambient Feedback Fabric Governance (Milestone 12.0 Phase 3)

### 1. Event Ingestion & Real-Time Privacy Scrubbing (PRX-01, Permanent Rule 11)
- **Zero-Secrets Leakage Invariant (Permanent Rule 11)**: All Win32 system events (focus changes, window crashes, terminal error codes, dialogs) are passed through `PrivacyScrubber` before entering in-memory ring buffers, subscriber callbacks, logs, or UI feeds.
- **Redaction Coverage**: Automatically replaces OpenAI (`sk-...`), Anthropic (`sk-ant-...`), HuggingFace (`hf_...`), GitHub PATs (`ghp_...`), GitLab tokens (`glpat-...`), AWS Access Key IDs (`AKIA...`), Bearer tokens, RSA private key blocks, password key-value assignments, and credit card numbers with typed `[REDACTED_*]` tokens.
- **Local Bounded Memory**: Event bus buffers are strictly bounded to 200 events in RAM, preventing unbounded memory growth.

### 2. Ambient Audio Cues & Local WebRTC Streaming (FBK-01)
- **Non-Jarring Procedural Audio**: Ambient audio cues are synthesized in-memory using smooth cosine envelope windowing and constant-power stereo spatial panning (-1.0 to 1.0) without requiring external sound binaries or network requests.
- **Strict Local Wi-Fi Mirroring**: The `LocalWebRTCMirror` streams screen and spatial canvas exclusively to paired companion devices over local network interfaces. Cloud STUN/TURN relays are strictly prohibited to prevent outbound video exfiltration.

### 3. ToolRegistry Governance & Risk Tiers (SAF-01)
- `proactive_get_bus_status`: **Tier 0** (Read-Only). Arguments: `ProactiveGetBusStatusArgs`. Preview: `"Inspect proactive sensory event bus status and privacy scrubber metrics (Read-Only)"`.
- `proactive_ingest_event`: **Tier 1** (Reversible change with preview). Arguments: `ProactiveIngestEventArgs(...)`. Preview: `"Ingest Win32 context event: {event_type} from {process_name}"`.
- `ambient_trigger_audio_cue`: **Tier 1** (Reversible change with preview). Arguments: `AmbientTriggerAudioCueArgs(cue_type: str, spatial_pan: float, volume: float)`. Preview: `"Play ambient audio cue '{cue_type}' (pan={spatial_pan})"`.
- `webrtc_init_mirror_session`: **Tier 1** (Reversible change with preview). Arguments: `WebRTCInitMirrorSessionArgs(...)`. Preview: `"Establish local WebRTC screen mirror session to companion device '{device_id}'"`.
- `webrtc_terminate_mirror`: **Tier 1** (Reversible change with preview). Arguments: `WebRTCTerminateMirrorArgs(session_id: str)`. Preview: `"Terminate local WebRTC mirror session '{session_id}'"`.

### 4. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `proactive_event_bus.halt()`, `ambient_feedback_synthesizer.halt()`, and `local_webrtc_mirror.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Immediately ceases event ingestion, wipes unhandled dispatch queues, mutes all synthesized audio generation, and tears down all active local WebRTC mirror sessions in `< 10ms` (hard SLA: `< 25ms`; benchmarked at **0.0008 ms** average across 100 cycles).
- While halted, all calls to `ingest_event`, `trigger_cue`, `init_session`, and associated Tier 1 tools fail closed with `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 41. Milestone 12.0 Full Safety Audit & Universal Guardian SLA Sign-Off (Phase 4)

### 1. Comprehensive Safety Audit Verification (SAF-01)
- **14 Tools Audited & Verified**:
  - **Tier 0 Read-Only Tools (3)**: `dream_get_status`, `spatial_get_focus`, `proactive_get_bus_status`.
  - **Tier 1 Reversible Tools (11)**: `dream_trigger_cycle`, `dream_prune_stale_memory`, `spatial_show_overlay`, `spatial_hide_overlay`, `spatial_add_annotation`, `spatial_dismiss_annotation`, `spatial_toggle_click_through`, `proactive_ingest_event`, `ambient_trigger_audio_cue`, `webrtc_init_mirror_session`, `webrtc_terminate_mirror`.
- **Permanent Rules Compliance**:
  - **Rule 1 (Safety Layer Wrapping)**: Every single tool is registered in `ToolRegistry` with Pydantic v2 schemas and preview functions.
  - **Rule 4 (Zero Cloud Exfiltration)**: Private traces, dream schemas, window titles, and video mirrors operate entirely on-device with local Wi-Fi only.
  - **Rule 7 (Recycle Bin Only)**: Memory compaction prunes only demonstrably dead/orphaned references; zero destructive file deletion.
  - **Rule 8 (Zero Financial Transactions)**: Strictly informational; no payment mechanisms.
  - **Rule 9 (Email & Calendar Boundaries)**: Drafts only, never send emails. Calendar events create-only.
  - **Rule 11 (Real-Time Privacy Scrubbing)**: In-memory regex scrubber redacting OpenAI/Anthropic/HF keys, PATs, AWS tokens, private keys, passwords, and credit cards before event propagation.

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- **Universal Synchronous Benchmark**: 100 consecutive synchronous halt cycles executed simultaneously across all 6 Milestone 12 subsystems (`DreamConsolidationEngine`, `SpatialCanvasManager`, `FocusTrackingEngine`, `ProactiveEventBus`, `AmbientFeedbackSynthesizer`, `LocalWebRTCMirror`).
- **Benchmark Results**:
  - **Average Latency**: **0.0025 ms** (Target: `< 1.0 ms`)
  - **Maximum Latency**: **0.0163 ms** (Hard SLA: `< 25.0 ms`)
  - **Minimum Latency**: **0.0018 ms**
- **Lockdown Invariants**: All subsystems enter immediate fail-closed state upon halt, wiping all active annotations, hiding transparent overlays, disconnecting companion WebRTC mirror streams, terminating dream consolidation cycles, and raising `PermissionError` on all Tier 1 tools. Subsystems fully restore clean operations upon `guardian.resume()`.

### 3. End-to-End Multi-Component Simulation
- Chained Win32 Proactive Event Ingestion with Privacy Scrubbing (`PRX-01`) -> Ambient Spatial Audio Feedback (`FBK-01`) -> DirectComposition Spatial Canvas & Anchored Ghost Annotations (`OVR-01`) -> Offline Neuro-Symbolic Sleep & Dream Memory Consolidation (`DRM-01`) -> Local WebRTC Screen Streaming (`FBK-01`) -> Universal Guardian Kill Switch Lockdown (`SAF-02`).
- Measured E2E Guardian halt latency: **0.5104 ms**, demonstrating complete sovereign desktop operating layer safety and integration.


## 42. Autonomous Neuro-Evolution & Local LoRA Adapter Governance (Milestone 13.0 Phase 1)

### 1. On-Device Parameter Tuning Invariants (EVO-01, Permanent Rule 4)
- **100% On-Device Local Training (Permanent Rule 4)**: All synthetic instruction distillation, parameter-efficient LoRA fine-tuning, and regression benchmarking execute strictly locally on the user's NVIDIA GPU. Dataset instruction pairs, model weights, and gradient updates are never transmitted to external cloud endpoints.
- **Regression Prevention & Benchmark Gating**: Before any trained adapter can be promoted or activated, it must pass the local evaluation probe with an accuracy score $\ge 0.85$ and zero regressions detected on core operating commands. Failing adapters are automatically marked as `QUARANTINED` and blocked from activation.
- **Atomic Rollback Guarantee**: The system retains previous adapter states and enables instantaneous fallback to the prior stable checkpoint or unadapted base model weights (`reset_to_base=True`).

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `evolution_get_status`: **Tier 0** (Read-Only). Arguments: `EvolutionGetStatusArgs`. Preview: `"Inspect Neuro-Evolution status and active LoRA adapters (Read-Only)"`.
- `evolution_distill_instructions`: **Tier 1** (Reversible change with preview). Arguments: `EvolutionDistillInstructionsArgs(domain: Optional[str], max_pairs: int)`. Preview: `"Distill synthetic instruction training pairs"`.
- `evolution_train_adapter`: **Tier 1** (Reversible change with preview). Arguments: `EvolutionTrainAdapterArgs(...)`. Preview: `"Train local LoRA adapter '{adapter_id}' for domain '{domain}'"`.
- `evolution_activate_adapter`: **Tier 1** (Reversible change with preview). Arguments: `EvolutionActivateAdapterArgs(adapter_id: str)`. Preview: `"Mount and activate validated LoRA adapter '{adapter_id}'"`.
- `evolution_rollback_adapter`: **Tier 1** (Reversible change with preview). Arguments: `EvolutionRollbackAdapterArgs(...)`. Preview: `"Rollback active adapter to '{target_adapter_id}'"`.

### 3. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `local_adapter_manager.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Immediately ceases active adapter fine-tuning, aborts evaluation routines, and prevents adapter mounting/rollback in `< 10ms` (hard SLA: `< 25ms`; benchmarked at **0.0003 ms** average across 100 cycles).
- While halted, all calls to `train_adapter`, `activate_adapter`, `rollback_adapter`, and associated Tier 1 tools fail closed with `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 43. Multi-Modal Holographic Workspace & Spatial 3D Volumetric Canvas (Milestone 13.0 Phase 2)

### 1. Spatial Volumetric Invariants & Privacy Guarantees (VOL-01, Permanent Rule 4)
- **Zero Camera Pixel Exfiltration (Permanent Rule 4)**: Touchless vision gesture tracking operates purely by consuming numeric 3D Cartesian landmark vectors (`Vector3D(x, y, z)` and normalized pinch distances). Zero camera frames, video feeds, or pixel arrays are ever saved, cached to disk, logged, or exfiltrated.
- **Fail-Closed 3D Spatial Scene Graph**: 3D spatial node positioning, raycasting intersections, and projection coordinate transforms (cylindrical, spherical, planar) run completely in local RAM.
- **Physical Palm Dismissal**: Physical hand gestures (e.g. `PALM_DISMISS`) allow touchless wiping of unpinned ephemeral 3D cards, providing rapid tactile spatial control.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `volumetric_get_status`: **Tier 0** (Read-Only). Arguments: `VolumetricGetWorkspaceStatusArgs`. Preview: `"Inspect 3D holographic spatial workspace state and active nodes (Read-Only)"`.
- `volumetric_set_projection`: **Tier 1** (Reversible change with preview). Arguments: `VolumetricSetProjectionModeArgs(mode: str)`. Preview: `"Switch 3D holographic projection geometry to '{mode}'"`.
- `volumetric_spawn_node`: **Tier 1** (Reversible change with preview). Arguments: `VolumetricSpawnNodeArgs(label: str, x: float, y: float, z: float, color_hex: str, depth_layer: int, is_pinned: bool)`. Preview: `"Spawn 3D volumetric node '{label}' at ({x}, {y}, {z}) [layer {depth_layer}]"`.
- `volumetric_clear_canvas`: **Tier 1** (Reversible change with preview). Arguments: `VolumetricClearCanvasArgs`. Preview: `"Clear all spatial nodes from the 3D volumetric canvas scene"`.
- `volumetric_ingest_gesture`: **Tier 1** (Reversible change with preview). Arguments: `VolumetricIngestGestureArgs(gesture_type: str, confidence: float, x: float, y: float, z: float, pinch_distance: Optional[float])`. Preview: `"Ingest vision gesture '{gesture_type}' (confidence={confidence})"`.

### 3. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `volumetric_canvas_manager.halt()` and `vision_gesture_tracker.halt()` are synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Immediately clears all active 3D spatial nodes, unsets selected raycast targets, terminates active gesture listeners, and disables projection rendering in `< 10ms` (hard SLA: `< 25ms`).
- While halted, all calls to `set_projection_mode`, `spawn_node`, `remove_node`, `clear_canvas`, `ingest_gesture`, and associated Tier 1 tools fail closed with `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 44. Cross-Device Distributed Swarm & Offline Mesh P2P Compute Offloading (Milestone 13.0 Phase 3)

### 1. Swarm Mesh Invariants & Local Privacy Guarantees (SWM-01, Permanent Rule 4, Rule 11)
- **100% Offline Local Wi-Fi Mesh (Permanent Rule 4)**: All compute task partitioning (speculative decoding tokens, embedding batches, document indexing slices) executes strictly across authenticated local network peers (desktop GPU, laptop, mobile companion). Zero compute requests, token sequences, or embeddings are ever routed through external cloud servers.
- **Hardware & Power Safety Constraints**: Swarm workload scheduler continuously evaluates peer battery percentage, AC power connection, and thermal throttling status. Nodes with battery below 20% on DC power or experiencing thermal throttling are automatically excluded from compute tasks to preserve device health and user battery life.
- **Zero Secrets Exfiltration (Permanent Rule 11)**: All peer telemetry broadcasts to the Electron Cyber HUD strictly omit internal cryptographic session keys, authorization tokens, and private file contents.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `swarm_compute_get_topology`: **Tier 0** (Read-Only). Arguments: `SwarmComputeGetTopologyArgs`. Preview: `"Inspect local swarm compute cluster nodes and hardware metrics (Read-Only)"`.
- `swarm_compute_register_node`: **Tier 1** (Reversible change with preview). Arguments: `SwarmComputeRegisterNodeArgs(node_id, device_name, node_type, available_vram_mb, available_ram_mb, battery_percent, is_plugged_in, thermal_throttled, compute_flops_rating)`. Preview: `"Register swarm peer node '{node_id}' ({device_name}) [type: {node_type}, battery: {battery_percent}%]"`.
- `swarm_compute_offload_workload`: **Tier 1** (Reversible change with preview). Arguments: `SwarmComputeOffloadWorkloadArgs(workload_type, items_count, preferred_node_id)`. Preview: `"Offload compute workload '{workload_type}' ({items_count} items) across local mesh cluster"`.
- `swarm_compute_abort_workload`: **Tier 1** (Reversible change with preview). Arguments: `SwarmComputeAbortWorkloadArgs(task_id)`. Preview: `"Abort in-flight swarm compute task '{task_id}'"`.

### 3. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `swarm_workload_scheduler.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Immediately aborts all in-flight compute tasks, severs active peer offload sessions, resets cluster scheduling queues, and prevents task dispatching in `< 10ms` (hard SLA: `< 25ms`).
- While halted, all calls to `swarm_compute_register_node`, `swarm_compute_offload_workload`, `swarm_compute_abort_workload`, and associated Tier 1 tools fail closed with `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 45. Deep OS Telemetry & Autonomous Environment Self-Healing Fabric (Milestone 13.0 Phase 4)

### 1. Kernel Telemetry & Self-Healing Invariants (KER-01, Rules 1, 4, 7, 11)
- **Deterministic Constrained Healing Only (Permanent Rule 1)**: Self-healing remediation actions are strictly deterministic (`INSTALL_PINNED_PACKAGE`, `PURGE_CORRUPT_CACHE`, `RELOAD_VENV_MANIFEST`, `RESTART_SUBPROCESS_DAEMON`). Arbitrary shell execution or unsupervised script execution is prohibited.
- **Strict Tier 1 User Confirmation (Rule 1)**: Any environment remediation patch modifies system software state and categorically requires user preview approval (`kernel_apply_healing_patch` is Tier 1).
- **100% On-Device Local Telemetry (Rule 4)**: All ETW system event capture, crash triage, and venv inspection execute strictly locally in memory. Zero stack traces, process telemetry, or memory dumps are ever transmitted to external cloud endpoints.
- **Recycle Bin Deletion for Cache Purges (Rule 7)**: All cache clearing and temporary directory resets use `send2trash` to ensure no irrecoverable file deletion occurs.
- **In-Memory Privacy Scrubbing (Rule 11)**: All process stack traces, terminal exception strings, and exception context frames are automatically sanitized through `PrivacyScrubber` before being logged, persisted, or broadcast over WebSockets to the desktop Cyber HUD.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `kernel_get_telemetry_status`: **Tier 0** (Read-Only). Arguments: `KernelGetTelemetryStatusArgs`. Preview: `"Inspect OS kernel telemetry, crash logs, and self-healing fabric state (Read-Only)"`.
- `kernel_diagnose_crash`: **Tier 0** (Read-Only). Arguments: `KernelDiagnoseCrashArgs(process_name, exception_code, stack_trace)`. Preview: `"Diagnose process crash in '{process_name}' (code: {exception_code}) [Read-Only]"`.
- `kernel_scan_venv_discrepancies`: **Tier 0** (Read-Only). Arguments: `KernelScanVenvDiscrepanciesArgs`. Preview: `"Scan Python virtual environment for missing or corrupted dependencies (Read-Only)"`.
- `kernel_apply_healing_patch`: **Tier 1** (Reversible change with preview). Arguments: `KernelApplyHealingPatchArgs(patch_id)`. Preview: `"Apply self-healing remediation patch '{patch_id}' to repair virtual environment"`.

### 3. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `kernel_telemetry_fabric.halt()` is synchronously invoked from `on_guardian_state_change("halted")`.
- **Execution SLA**: Ceases active ETW listeners, cancels in-flight patch execution routines, and fail-closes tool endpoints in `< 10ms` (hard SLA: `< 25ms`).
- While halted, all calls to `kernel_apply_healing_patch` and related mutation tools fail closed with `PermissionError`.
- Clean state reset and resumption via `reset()` when Guardian transitions to `idle`.


## 46. Milestone 13.0 Comprehensive Safety Audit (SAF-01, SAF-02)

### 1. Complete Tool Inventory (18 Tools Across 4 Phases)
- **Phase 1: Autonomous Self-Improving Engine & Dynamic LoRA Tuning (`EVO-01`)**
  - `evolution_get_status`: Tier 0
  - `evolution_distill_instructions`: Tier 1
  - `evolution_train_adapter`: Tier 1
  - `evolution_activate_adapter`: Tier 1
  - `evolution_rollback_adapter`: Tier 1
- **Phase 2: Multi-Modal Holographic Workspace & Spatial 3D Volumetric Canvas (`VOL-01`)**
  - `volumetric_get_status`: Tier 0
  - `volumetric_set_projection`: Tier 1
  - `volumetric_spawn_node`: Tier 1
  - `volumetric_clear_canvas`: Tier 1
  - `volumetric_ingest_gesture`: Tier 1
- **Phase 3: Cross-Device Distributed Swarm & Offline Mesh P2P Compute Offloading (`SWM-01`)**
  - `swarm_compute_get_topology`: Tier 0
  - `swarm_compute_register_node`: Tier 1
  - `swarm_compute_offload_workload`: Tier 1
  - `swarm_compute_abort_workload`: Tier 1
- **Phase 4: Deep OS Telemetry & Autonomous Environment Self-Healing Fabric (`KER-01`)**
  - `kernel_get_telemetry_status`: Tier 0
  - `kernel_diagnose_crash`: Tier 0
  - `kernel_scan_venv_discrepancies`: Tier 0
  - `kernel_apply_healing_patch`: Tier 1

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- **Universal Synchronous Benchmark**: 100 consecutive synchronous halt cycles executed simultaneously across all 6 Milestone 13 subsystems (`LocalAdapterManager`, `VolumetricCanvasManager`, `VisionGestureTracker`, `SwarmNodeManager`, `SwarmWorkloadScheduler`, `KernelTelemetryFabric`).
- Hard SLA: `< 25.0 ms`, assert typical `< 1.0 ms`.


## 47. Omni-Modal Spatial Telepresence & Zero-Copy Audio/Video Fabric (Milestone 14.0 Phase 1)

### 1. Telepresence & Privacy Invariants (AVP-01)
- **100% Zero-Copy / Zero Disk Persistence (Permanent Rule 4)**: Camera pixel frames and uncompressed audio buffers are processed entirely in transient ring buffers (`collections.deque(maxlen=100)`). No image files, video streams, or raw audio waveforms are ever written to disk or transmitted to any cloud endpoint.
- **Physical & Software Privacy Shutters**: Camera and microphone sensors support immediate software toggling (`ACTIVE`, `MUTED`, `SHUTTERED`, `DISABLED`). When `camera_state` is `SHUTTERED`, all landmark parsing is suspended and FPS reports 0. When `microphone_state` is `MUTED`, RMS energy is pegged to 0.
- **Local Ambient Perception**: Room occupancy and voice activity probability metrics are calculated purely on-device without exfiltrating biometric data or voiceprints.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `telepresence_get_status`: **Tier 0** (Read-Only). Arguments: `TelepresenceGetStatusArgs`. Preview: `"Inspect AV telepresence session state, microphone/camera statuses, and ambient presence metrics (Read-Only)"`.
- `telepresence_set_microphone`: **Tier 1** (Reversible change with preview). Arguments: `TelepresenceSetMicrophoneArgs(state: SensorState, gain: float)`. Preview: `"Set microphone hardware state to {state} (Gain: {gain:.1f}x)"`.
- `telepresence_set_camera`: **Tier 1** (Reversible change with preview). Arguments: `TelepresenceSetCameraArgs(state: SensorState, resolution: str)`. Preview: `"Set camera privacy shutter to {state} (Target Resolution: {resolution})"`.
- `telepresence_ingest_frame`: **Tier 1** (Data ingestion with preview). Arguments: `TelepresenceIngestFrameArgs(...)`. Preview: `"Ingest transient AV telemetry (Audio RMS: {rms:.2f}, Speech Prob: {speech:.2f}, Landmarks: {count}) without storing raw media (Rule 4)"`.

### 3. Sub-10ms Synchronous Guardian Kill Switch SLA (SAF-02)
- `streaming_av_pipeline.halt()` is synchronously called from `on_guardian_state_change("halted")`.
- **Execution SLA**: Instantly transitions sensors to `SensorState.DISABLED`, clears the telemetry ring buffer, terminates active streaming tasks, and notifies the UI in $< 10.0\text{ms}$ (< 25ms hard SLA).
- While halted, all calls to `telepresence_set_microphone`, `telepresence_set_camera`, `telepresence_ingest_frame`, and `start_session` fail closed with `PermissionError`.
- Clean resumption via `resume()` / `reset()` when Guardian transitions back to `idle`.


## 48. Biometric Enclave Partitioning & TPM 2.0 Hardware Isolation (Milestone 14.0 Phase 2)

### 1. Cryptographic Boundary & Memory Invariants (SEC-01)
- **Zero Cross-Tenant Contamination**: Workspaces are physically partitioned into `PERSONAL` and `PROFESSIONAL` domains with independent TPM-sealed cryptographic keys. A process executing in one partition cannot access or query schemas, embeddings, or files belonging to another partition.
- **In-Memory Mutable Bytearray Zeroing (Permanent Rule 11)**: Ephemeral credentials leased to tools are maintained in mutable `bytearray` buffers. When a lease expires (default: 30s) or is revoked, every byte is overwritten with zeros (`buf[i] = 0`) before discarding the reference. Raw secrets are never included in logs, chat, memory graphs, or WebSocket payloads.
- **Local Hardware Sealing (Permanent Rule 4)**: Key sealing operates via Windows Hello / TPM 2.0 DPAPI (`NCrypt` / `CryptProtectData`). No biometric PINs, biometric hashes, or master keys ever leave the local machine.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `enclave_get_status`: **Tier 0** (Read-Only). Arguments: `EnclaveGetStatusArgs`. Preview: `"Inspect biometric enclave status and workspace partition states (Read-Only)"`.
- `enclave_unlock_partition`: **Tier 1** (Reversible change with preview). Arguments: `EnclaveUnlockPartitionArgs(partition_type: WorkspacePartitionType, auth_token: str, auth_method: BiometricAuthMethod)`. Preview: `"Unlock encrypted workspace partition '{partition_type}' via {auth_method}"`.
- `enclave_lock_partition`: **Tier 1** (Reversible change with preview). Arguments: `EnclaveLockPartitionArgs(partition_type: WorkspacePartitionType)`. Preview: `"Lock workspace partition '{partition_type}' and zero-wipe master key from RAM immediately"`.
- `enclave_lease_credential`: **Tier 1** (Reversible change with preview). Arguments: `EnclaveLeaseCredentialArgs(target_service: str, ttl_seconds: int)`. Preview: `"Lease ephemeral credential for '{target_service}' (TTL: {ttl_seconds}s, auto-zeroing memory buffer)"`.
- `enclave_revoke_lease`: **Tier 1** (Reversible change with preview). Arguments: `EnclaveRevokeLeaseArgs(lease_id: str)`. Preview: `"Immediately revoke and zero-wipe credential lease '{lease_id}'"`.

### 3. Sub-10ms Synchronous Guardian Lockdown SLA (SAF-02)
- `biometric_enclave_manager.halt()` is synchronously called from `on_guardian_state_change("halted")`.
- **Execution SLA**: Instantly zero-wipes all active leased credential buffers in memory (`buf[i] = 0`), zero-wipes all derived partition master keys, and locks all partitions in $< 10.0\text{ms}$ (< 25ms hard SLA).
- While halted, all calls to `enclave_unlock_partition`, `enclave_lease_credential`, and `enclave_revoke_lease` fail closed with `PermissionError`.
- Clean resumption via `resume()` / `reset()` when Guardian transitions back to `idle`. Partitions remain safely `LOCKED` until the user re-authenticates.


## 49. Deep UIAutomation & Self-Healing Desktop Workflows (Milestone 14.0 Phase 3)

### 1. Non-Intrusive Background Execution & Invariants (RPA-01)
- **Zero Cursor / Focus Stealing**: Invocations execute directly against Windows accessibility patterns (`InvokePattern`, `ValuePattern`, `SelectionItemPattern`) without dispatching synthetic mouse moves or stealing foreground keyboard focus from the active user.
- **Fuzzy Self-Healing Resolution**: When exact element matching on `automation_id` or name fails due to dynamic identifiers or UI rerendering, the engine automatically falls back to normalized substring and Levenshtein similarity matching ($\ge 0.60$ confidence threshold) within the expected control type.
- **Verification Checkpoints**: Multi-step workflows verify element values or state transitions post-action to ensure that automation steps succeed before proceeding.
- **Strict Permanent Rules Compliance**:
  - **Rule 7 (Recycle Bin)**: UIAutomation actions never invoke permanent file deletion commands or bypass the recycle bin.
  - **Rule 8 (Zero Payments)**: Automated workflows are strictly prohibited from submitting payment checkout forms, typing payment card numbers, or clicking financial confirmation buttons.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `uia_get_tree`: **Tier 0** (Read-Only). Arguments: `UIAGetTreeArgs`. Preview: `"Inspect Windows UIAutomation accessibility tree hierarchy (Read-Only)"`.
- `uia_find_element`: **Tier 0** (Read-Only). Arguments: `UIAFindElementArgs`. Preview: `"Find UI element matching query '{name_query}' (Read-Only)"`.
- `uia_invoke_element`: **Tier 1** (Reversible change with preview). Arguments: `UIAInvokeElementArgs(element_id: str, non_intrusive: bool)`. Preview: `"Invoke UI element '{element_id}' (non_intrusive: {non_intrusive}, zero cursor stealing)"`.
- `uia_set_value`: **Tier 1** (Reversible change with preview). Arguments: `UIASetValueArgs(element_id: str, value: str, non_intrusive: bool)`. Preview: `"Set value on UI element '{element_id}' to '{value}' (ValuePattern)"`.
- `uia_execute_workflow`: **Tier 1** (Multi-step change with preview). Arguments: `UIAExecuteWorkflowArgs(steps: List[UIWorkflowStep], auto_heal: bool)`. Preview: `"Execute {count}-step UIAutomation desktop workflow (auto_heal={auto_heal})"`.

### 3. Sub-10ms Synchronous Guardian Lockdown SLA (SAF-02)
- `deep_uia_engine.halt()` is synchronously called from `on_guardian_state_change("halted")`.
- **Execution SLA**: Instantly aborts active workflow execution, disengages background pattern invocations, and marks engine state as `HALTED` in $< 10.0\text{ms}$ (< 25ms hard SLA).
- While halted, all calls to `uia_invoke_element`, `uia_set_value`, and `uia_execute_workflow` fail closed with `PermissionError`.
- Clean resumption via `resume()` / `reset()` when Guardian transitions back to `idle`.


## 50. Self-Synthesizing Extension Fabric Invariants (Milestone 14.0 Phase 4)

### 1. AST Static Inspection & Security Invariants (EXT-01)
- **Mandatory Pre-Execution AST Analysis**: Synthesized Python source code is parsed with `ast.parse` and audited by `ASTSafetyAuditor` prior to in-process compilation.
- **Prohibited Constructs**:
  - Dangerous builtins: `eval`, `exec`, `globals`, `locals`, `__import__`, `breakpoint`, `compile`, raw `open`.
  - Network & system modules: `subprocess`, `socket`, `ctypes`, `winreg`, `requests`, `urllib`, `http`, `pty`.
  - Permanent deletions: `.remove()`, `.unlink()`, `.rmdir()`, `.rmtree()` (Rule 7).
  - Financial payment terms: `pay_now`, `buy_now`, `place_order`, `complete_purchase`, `credit_card`, `stripe`, `paypal` (Rule 8).
  - Reflection primitives: `__subclasses__`, `__bases__`, `__mro__`, `__globals__` (Rule 1).
- **Restricted In-Process Compilation**: Validated code executes in an isolated namespace containing safe primitive builtins only.
- **Clean ToolRegistry Lifecycle**: Synthesized extensions hot-register into `ToolRegistry` and are cleanly pruned on unload without lingering references or ghost tools.

### 2. ToolRegistry Governance & Risk Tiers (SAF-01)
- `extension_get_status`: **Tier 0** (Read-Only). Arguments: `ExtensionGetStatusArgs`. Preview: `"Inspect dynamic extension state and loaded micro-tools (Read-Only)"`.
- `extension_synthesize`: **Tier 1** (Reversible change with preview). Arguments: `ExtensionSynthesizeArgs(name: str, description: str, python_code: str, risk_tier: int)`. Preview: `"Synthesize and hot-load Python micro-tool '{name}' (Tier {risk_tier}): {description}"`.
- `extension_hot_reload`: **Tier 1** (Reversible change with preview). Arguments: `ExtensionHotReloadArgs(extension_id: str)`. Preview: `"Recompile and hot-reload dynamic extension '{extension_id}' in-process"`.
- `extension_unload`: **Tier 1** (Reversible change with preview). Arguments: `ExtensionUnloadArgs(extension_id: str)`. Preview: `"Unload dynamic extension '{extension_id}' and unregister tool from ToolRegistry"`.

### 3. Sub-10ms Synchronous Guardian Lockdown SLA (SAF-02)
- `dynamic_extension_manager.halt()` is synchronously called from `on_guardian_state_change("halted")`.
- **Execution SLA**: Instantly purges all dynamically loaded micro-tools from `ToolRegistry`, sets their statuses to `UNLOADED`, and blocks dynamic compilation in $< 10.0\text{ms}$ (< 25ms hard SLA).
- While halted, all calls to `extension_synthesize`, `extension_hot_reload`, and `extension_unload` fail closed with `PermissionError`.
- Clean resumption via `resume()` / `reset()` when Guardian transitions back to `idle`.


## 51. Milestone 14.0 Comprehensive Safety Audit (SAF-01, SAF-02)

### 1. Complete Tool Inventory (19 Tools Across 4 Phases)
- **Phase 1: Omni-Modal Spatial Telepresence & Zero-Copy Audio/Video Fabric (`AVP-01`)**
  - `telepresence_get_status`: Tier 0
  - `telepresence_set_microphone`: Tier 1
  - `telepresence_set_camera`: Tier 1
  - `telepresence_ingest_frame`: Tier 1
- **Phase 2: Biometric Enclave Partitioning & TPM 2.0 Hardware Isolation (`SEC-01`)**
  - `enclave_get_status`: Tier 0
  - `enclave_unlock_partition`: Tier 1
  - `enclave_lock_partition`: Tier 1
  - `enclave_lease_credential`: Tier 1
  - `enclave_revoke_lease`: Tier 1
- **Phase 3: Autonomous Deep UIAutomation & Self-Healing Desktop Workflows (`RPA-01`)**
  - `uia_get_tree`: Tier 0
  - `uia_find_element`: Tier 0
  - `uia_invoke_element`: Tier 1
  - `uia_set_value`: Tier 1
  - `uia_execute_workflow`: Tier 1
- **Phase 4: Self-Synthesizing Extension Fabric (`EXT-01`)**
  - `extension_get_status`: Tier 0
  - `extension_synthesize`: Tier 1
  - `extension_hot_reload`: Tier 1
  - `extension_unload`: Tier 1

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- **Universal Synchronous Benchmark**: 100 consecutive synchronous halt cycles executed simultaneously across all Milestone 14 subsystems (`StreamingAVPipeline`, `AmbientPerceptionManager`, `BiometricEnclaveManager`, `EphemeralCredentialLeaser`, `DeepUIAutomationEngine`, `DynamicExtensionManager`).
- Hard SLA: $< 25.0\text{ ms}$, assert typical $< 1.0\text{ ms}$.


---

## 52. Zero-Latency Voice-to-Action Kernel Invariants (VOX-02, SAF-01, SAF-02)

### 1. In-Memory Transient Stream Processing & Zero Audio Retention (Rule 4)
- **Ring Buffer Ingestion**: Audio chunks are buffered in transient in-memory ring buffers (`deque(maxlen=200)`).
- **Zero Disk Persistence**: Raw audio samples and streaming frames are never written to disk, databases, or cloud endpoints.
- **On-Device Semantic Inference**: Local Silero VAD and Whisper models parse speech features strictly within local GPU/CPU boundaries.

### 2. Spoken Safety Invariants (Rules 7, 8, 9, 11)
- **Rule 8 (Payments Impossible by Construction)**: Utterances requesting transactions (`"pay now"`, `"buy now"`, `"checkout"`, `"place order"`, `"complete purchase"`, `"transfer money"`) are hard-blocked at the intent parser level with an explicit `PermissionError`.
- **Rule 8 & 11 (Credential Protection)**: Spoken credentials, passwords, secret PINs, and private keys are detected and rejected.
- **Rule 7 (Recycle Bin Only)**: Permanent deletion requests (`"delete permanently"`, `"purge file"`) are rejected; deletions route to recycle bin only.
- **Rule 9 (Email Drafts Only)**: Direct email transmission (`"send email"`, `"dispatch email"`) is rejected; drafts only.

### 3. Tool Classification & Risk Tiers
| Tool Name | Risk Tier | Description | Preview Gating |
|---|---|---|---|
| `voice_kernel_get_status` | Tier 0 | Query current voice kernel telemetry and actions | Read-only; instantaneous |
| `voice_kernel_configure` | Tier 1 | Update VAD sensitivity and noise calibration | Preview required |
| `voice_kernel_simulate_chunk` | Tier 1 | Ingest audio frame and trigger intent dispatch | Preview required |
| `voice_kernel_abort_intent` | Tier 1 | Abort dispatched voice action | Preview required |

### 4. Sub-10ms Synchronous Guardian Disengagement SLA (SAF-02)
- Upon Guardian kill switch activation (`guardian.halt()`):
  - Ingestion state transitions immediately to `HALTED`.
  - Capture is muted and all transient chunk ring buffers are cleared.
  - Active and pending action dispatches are terminated with status `guardian_halted`.
  - Hard SLA: $< 25.0\text{ ms}$; target $< 1.0\text{ ms}$.


---

## 53. Hyper-Personalized Cognitive Twin Invariants (COG-01, SAF-01, SAF-02)

### 1. In-Memory and Encrypted Local Storage (Rule 4)
- **Zero Cloud Exfiltration**: Episodic nodes, context links, and activity histories are strictly maintained in local memory or encrypted SQLite/SQLCipher databases (`:memory:` or local secured file).
- **Transient Active Subgraphs**: Working context node IDs are purged on Guardian shutdown.

### 2. In-Place Credential Scrubbing (Rule 11)
- **Automatic Sanitization**: All episodic activity labels, relationship strings, and attribute payloads pass through regex credential scrubbers (`[REDACTED_CREDENTIAL]`) before persisting into SQLite tables.
- **Strict Privacy Invariants**: API keys (`ghp_`, `sk-`), auth headers, passwords, and tokens are prevented from entering the knowledge graph.

### 3. Tool Classification & Risk Tiers
| Tool Name | Risk Tier | Description | Preview Gating |
|---|---|---|---|
| `cognitive_twin_get_status` | Tier 0 | Inspect node/edge counts and projected anticipations | Read-only; instantaneous |
| `cognitive_twin_query_graph` | Tier 0 | Query nodes by type or label | Read-only; instantaneous |
| `cognitive_twin_ingest_episode` | Tier 1 | Ingest episodic trace or activity node | Preview required |
| `cognitive_twin_prune_graph` | Tier 1 | Prune low-affinity nodes below threshold | Preview required |

### 4. Sub-10ms Synchronous Guardian Disengagement SLA (SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - Cognitive Twin state immediately switches to `is_locked = True`.
  - Ingestion, queries, and pruning operations immediately fail closed with `PermissionError`.
  - Active context node queues are wiped.
  - Hard SLA: $< 25.0\text{ ms}$; target $< 1.0\text{ ms}$.


---

## 54. Autonomous Subsystem Self-Governance Invariants (GOV-02, SAF-01, SAF-02)

### 1. Deterministic Remediation Boundaries (Rule 1 & Rule 7)
- **Bounded Recovery Actions**: Autonomous remediation is strictly constrained to safe operational routines: `RECYCLE_WORKER`, `FLUSH_STALE_BUFFERS`, `TRIM_GPU_CACHE`, and `RESET_CIRCUIT_BREAKER`.
- **Zero Destructive Deletions**: Stale buffer flushes only drain volatile queue buffers in memory; they never delete disk files or user databases.
- **Circuit Breaker Isolation**: When consecutive errors reach the failure threshold (default: 5), the subsystem breaker trips to `TRIPPED`, preventing cascading system failures.

### 2. Tool Classification & Risk Tiers
| Tool Name | Risk Tier | Description | Preview Gating |
|---|---|---|---|
| `subsystem_get_health` | Tier 0 | Query overall system health and circuit breaker status | Read-only; instantaneous |
| `subsystem_trigger_remediation` | Tier 1 | Trigger worker recycle, buffer flush, or VRAM trim | Preview required |
| `subsystem_reset_circuit_breaker` | Tier 1 | Reset a tripped circuit breaker back to NORMAL | Preview required |
| `subsystem_configure_thresholds` | Tier 1 | Configure error count, memory, and VRAM limits | Preview required |

### 3. Sub-10ms Synchronous Guardian Disengagement SLA (SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - Watchdog observer immediately sets `is_active = False`.
  - All automated remediation tasks and health updates immediately fail closed with `PermissionError`.
  - Hard SLA: $< 25.0\text{ ms}$; target $< 1.0\text{ ms}$.


---

## 55. Sovereign Multi-Agent Mesh Protocol Invariants (MSH-02, SAF-01, SAF-02)

### 1. Zero Cloud Relay & Local Subnet Isolation (Rule 4)
- **Local Subnet Only**: All mDNS/UDP beacons, capability routing, and task delegations operate strictly over local Wi-Fi or local Ethernet networks (`192.168.x.x`, `10.x.x.x`, `172.16.x.x`, or loopback).
- **Zero Internet / Cloud Routing**: Task delegation payloads are forbidden from routing through public cloud proxies or external endpoints.
- **Cryptographic Authentication**: Peers require signature verification before transitioning to `CONNECTED` status.

### 2. Tool Classification & Risk Tiers
| Tool Name | Risk Tier | Description | Preview Gating |
|---|---|---|---|
| `mesh_get_status` | Tier 0 | Inspect connected subnet peers and delegation metrics | Read-only; instantaneous |
| `mesh_discover_peers` | Tier 0 | Scan local subnet for mDNS/UDP beacons | Read-only; instantaneous |
| `mesh_delegate_task` | Tier 1 | Delegate task payload to an authenticated subnet peer | Preview required |
| `mesh_disconnect_peer` | Tier 1 | Disconnect an active subnet peer node | Preview required |

### 3. Sub-10ms Synchronous Guardian Disengagement SLA (SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - Discovery beacon advertising immediately halts (`is_advertising = False`).
  - Active peer connections transition immediately to `DISCONNECTED`.
  - Pending delegation tasks are dropped.
  - Hard SLA: $< 25.0\text{ ms}$; target $< 1.0\text{ ms}$.

---

## 56. Milestone 15.0 Comprehensive Safety Audit (SAF-01, SAF-02)

### 1. Exhaustive 16-Tool Risk Tier & Safety Invariant Audit
All 16 newly introduced tools across Milestone 15 are registered in `ToolRegistry` with valid Pydantic argument schemas and risk tiers:

- **Phase 1: Zero-Latency Voice-to-Action Kernel (`VOX-02`)**:
  - `voice_kernel_get_status`: Tier 0
  - `voice_kernel_configure`: Tier 1
  - `voice_kernel_simulate_chunk`: Tier 1
  - `voice_kernel_abort_intent`: Tier 1
- **Phase 2: Hyper-Personalized Cognitive Twin & Episodic Life-Graph (`COG-01`)**:
  - `cognitive_twin_get_status`: Tier 0
  - `cognitive_twin_query_graph`: Tier 0
  - `cognitive_twin_ingest_episode`: Tier 1
  - `cognitive_twin_prune_graph`: Tier 1
- **Phase 3: Autonomous Subsystem Self-Governance & Self-Healing (`GOV-02`)**:
  - `subsystem_get_health`: Tier 0
  - `subsystem_trigger_remediation`: Tier 1
  - `subsystem_reset_circuit_breaker`: Tier 1
  - `subsystem_configure_thresholds`: Tier 1
- **Phase 4: Sovereign Multi-Agent Mesh Protocol (`MSH-02`)**:
  - `mesh_get_status`: Tier 0
  - `mesh_discover_peers`: Tier 0
  - `mesh_delegate_task`: Tier 1
  - `mesh_disconnect_peer`: Tier 1

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- **Simultaneous 100-Cycle Benchmark**: Executed across all 4 Milestone 15 subsystems simultaneously (`StreamingVoiceActionKernel`, `CognitiveTwinManager`, `SubsystemGovernanceWatchdog`, `LocalMeshPeerDiscovery`).
- **Target**: $< 1.0\text{ ms}$ typical.
- **Hard SLA**: $< 25.0\text{ ms}$.


---

## 57. Phase 1: Embedded Electron Media Suite & Native Audio Controller (MED-01, SAF-01, SAF-02)

### 1. Risk Tier Classification & Governance
The media suite tools are classified under strict governance rules in `ToolRegistry`:
- `play_media`: **Tier 1** (Reversible, triggers streaming playback; prompts preview confirmation).
- `pause_media`: **Tier 0** (Transient transport adjustment; safe for immediate hands-free voice execution without confirmation deadlock).
- `resume_media`: **Tier 0** (Transient playback resumption).
- `next_track`: **Tier 0** (Transient queue skip).
- `set_volume`: **Tier 0** (Bounded volume level `[0, 100]`).
- `get_playback_status`: **Tier 0** (Read-only state query).
- `control_media`: **Tier 0** (Backward-compatible multi-action transport controller).

### 2. Sub-10ms Synchronous Guardian Audio Silence SLA (SAF-02)
- Upon Guardian kill switch trigger (`guardian.trigger()`):
  - In-process callback `_on_guardian_media_halt` executes synchronously.
  - Windows hardware mute key (`VK_VOLUME_MUTE`) is triggered.
  - `MEDIA_MUTE` WebSocket event is broadcast to Electron main process.
  - Electron main process synchronously iterates all active guest `webContents` and invokes `wc.setAudioMuted(true)`.
  - **Measured SLA**: 50 cycles: average $= 0.0108\text{ ms}$, maximum $= 0.1898\text{ ms}$ (Hard SLA $< 10.0\text{ ms}$).


---

## 58. Phase 2: Smart Window Tiler & Interactive Macro Recorder (WIN-01, MAC-01, SAF-01, SAF-02)

### 1. Risk Tier Classification & Desktop Safety Governance
Window management and desktop macro automation adhere strictly to Phenom's safety contracts in `ToolRegistry`:

#### Window Tiler Tools (`WIN-01`):
- `apply_window_layout`: **Tier 1** (Modifies active top-level application window coordinates and dimensions; requires preview confirmation).
- `snap_window`: **Tier 1** (Repositions target or active window into specified screen zone; requires preview confirmation).
- `save_window_layout`: **Tier 0** (Captures geometry snapshot into in-memory/metadata store; non-destructive read).
- `list_window_layouts`: **Tier 0** (Read-only query of available layout presets and saved snapshots).

#### Desktop Macro Tools (`MAC-01`):
- `start_macro_recording`: **Tier 1** (Engages global action and keystroke capture buffer; requires preview confirmation).
- `replay_macro`: **Tier 1** (Sequentially executes mouse clicks, keystrokes, and hotkeys; requires preview confirmation).
- `delete_macro`: **Tier 1** (Permanently removes macro from encrypted storage; requires preview confirmation).
- `stop_macro_recording`: **Tier 0** (Finalizes active recording session and commits steps to encrypted database).
- `save_macro`: **Tier 0** (Stores user-provided workflow definition directly into encrypted database).
- `list_macros`: **Tier 0** (Read-only query of saved macros and step counts).

### 2. Encrypted Storage Invariants (Rule 11)
- Macro step sequences and window geometry snapshots are stored in encrypted SQLite/SQLCipher databases with WAL mode enabled.
- Password fields and sensitive credential entries are strictly forbidden from macro step recordings per `SAFETY.md` Rule 8 and Rule 11.

### 3. Universal Synchronous Guardian Kill Switch Macro Abort SLA (SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - Every step in `replay_macro` checks `if guardian.is_halted:` synchronously before dispatching mouse or keyboard events.
  - Multi-step wait delays are segmented into $\le 20\text{ ms}$ evaluation slices, ensuring that mid-step delays abort immediately rather than blocking until the timer elapses.
  - Active macro recording sessions are cancelled.
  - **Hard SLA**: $< 25.0\text{ ms}$; target $< 1.0\text{ ms}$ typical.


---

## 59. Phase 3: Task-Aware Dynamic Intelligent Model Router (MOD-01, SAF-01, SAF-02)

### 1. Risk Tier Classification & Governance
The multi-model routing system operates under strict safety and resource contracts:
- `get_active_model_routing`: **Tier 0** (Read-only query of active model, task type, and estimated VRAM).
- `benchmark_model_switch`: **Tier 0** (Diagnostic performance test measuring intent classification latency).
- `set_model_routing_override`: **Tier 1** (System-wide default model routing override; requires preview confirmation before locking).

### 2. Sovereign Local Hardware & Zero Exfiltration Invariant (Rule 4)
- All dynamic routing decisions between local specialized models (`qwen2.5-coder:14b`, `llama3:8b-instruct-q8_0`, `hf.co/tinyopsec/Qwen3.5-4B-Uncensored-Aggressive-GGUF:Q4_K_M`) happen 100% on-device with zero external network requests.
- Inputs marked as `private` unconditionally remain on the local GPU, regardless of length.
- Cloud escalation (Nemotron via build.nvidia.com) is strictly gated behind an interactive approval dialog with clear text preview.

### 3. VRAM Protection & Gaming Mode Governance
- When gaming mode is activated (`vram_manager.gaming_mode_active = True`), GPU VRAM usage is strictly protected (< 100MB allocation overhead).
- Heavy 14B coding models (9.2 GB VRAM) are automatically prevented from loading, gracefully falling back to lightweight 4B models (2.8 GB VRAM) or cloud Nemotron (with preview confirmation).

### 4. Universal Synchronous Guardian SLA Benchmark (SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - Model routing resolution and active generation streams immediately abort.
  - Hard SLA: $< 25.0\text{ ms}$; target $< 1.0\text{ ms}$ typical. Measured average latency: $0.0003\text{ ms}$ ($0.3\text{ \mu s}$).


---

## 60. Milestone 16.0 Comprehensive Safety Audit & Universal Guardian SLA (SAF-01, SAF-02)

### 1. Exhaustive 23-Tool Registry Safety Audit
All 23 newly introduced tools across Milestone 16 are registered in `ToolRegistry` with valid Pydantic argument schemas, rigorous risk tiers, and preview functions:

#### Phase 1: Embedded Electron Media Suite (7 tools)
- `play_media`: **Tier 1** (Preview required before playback stream initialization).
- `pause_media`: **Tier 0** (Transient transport pause; hands-free voice unlocked).
- `resume_media`: **Tier 0** (Transient playback resumption).
- `next_track`: **Tier 0** (Transient track skip).
- `set_volume`: **Tier 0** (Bounded volume level `[0, 100]`).
- `get_playback_status`: **Tier 0** (Read-only status query).
- `control_media`: **Tier 0** (Backward-compatible transport control).

#### Phase 2: Smart Window Tiler & Desktop Macros (10 tools)
- `apply_window_layout`: **Tier 1** (Modifies active desktop window positions; preview required).
- `snap_window`: **Tier 1** (Repositions target window to snap zone; preview required).
- `save_window_layout`: **Tier 0** (Saves geometry snapshot into metadata store).
- `list_window_layouts`: **Tier 0** (Read-only preset & snapshot listing).
- `start_macro_recording`: **Tier 1** (Engages global action logging; preview required).
- `replay_macro`: **Tier 1** (Sequentially executes recorded desktop actions; preview required).
- `delete_macro`: **Tier 1** (Permanently deletes macro from encrypted storage; preview required).
- `stop_macro_recording`: **Tier 0** (Finalizes recording session and saves steps).
- `save_macro`: **Tier 0** (Direct programmatic workflow storage).
- `list_macros`: **Tier 0** (Read-only query of saved macros).

#### Phase 3: Multi-Model Dynamic Intelligent Router (3 tools)
- `set_model_routing_override`: **Tier 1** (Modifies system-wide default model routing; preview required).
- `get_active_model_routing`: **Tier 0** (Read-only query of active model and VRAM metrics).
- `benchmark_model_switch`: **Tier 0** (Diagnostic performance test measuring intent classification latency).

#### Phase 4: 100% Offline Ollama Screen Vision (3 tools)
- `inspect_screen_offline`: **Tier 0** (Local in-RAM visual inspection via Moondream VLM; zero cloud exfiltration per Rule 4).
- `capture_window_offline`: **Tier 0** (Local in-RAM window bounding box inspection).
- `verify_offline_vision_status`: **Tier 0** (Local loopback connectivity and model readiness check).

### 2. Permanent Safety Rule Compliance Invariants
- **Rule 1 (Safety Before Tools)**: Every tool is registered in `ToolRegistry` and executed through `safety_engine.execute_tool()`.
- **Rule 4 (Zero Cloud Exfiltration for Private Data)**: Private text and offline screen captures strictly remain on local hardware. Cloud escalation requires explicit text preview approval.
- **Rule 8 (No Password Typing/Storage)**: Keystroke automation and macro recorders strictly forbid password fields.
- **Rule 11 (Secrets in Credential Manager)**: All master database encryption keys and API credentials reside in Windows Credential Manager.

### 3. Universal Synchronous Guardian Kill Switch SLA Benchmark (SAF-02)
- **Simultaneous 100-Cycle Benchmark**: Executed across all 5 Milestone 16 subsystems simultaneously (`MediaAudioMute`, `WindowTiler`, `MacroReplayer`, `DynamicModelRouter`, `OfflineVision`).
- **Hard SLA**: $< 25.0\text{ ms}$.
- **Measured Performance**: Average latency $= 0.0124\text{ ms}$, maximum latency $= 0.1942\text{ ms}$ (sub-millisecond across all cycles).

---

## 61. Milestone 17.0 Phase 1: Voice Persona & Dynamic Prosody (VOX-03, SAF-01, SAF-02)

### 1. Tool Registry & Safety Tier Classification (SAF-01)
All 4 voice persona and prosody tools are registered in `ToolRegistry` with strict schema validation and preview functions:
- `get_voice_persona_status`: **Tier 0** (Read-only query of active emotion, locked style, speech rate, volume, and mute state).
- `set_voice_persona_style`: **Tier 1** (Mutating action locking or switching persona style preset: `witty_jarvis`, `whisper`, `calm`, `fast`, `urgent`, `normal`, or `auto`; requires confirmation preview: `"Lock voice persona style to '{style}'"`).
- `adjust_voice_prosody`: **Tier 1** (Mutating action fine-tuning speech cadence rate `[-10, 10]` or volume scaling `[0.0, 1.0]`; requires confirmation preview: `"Adjust speech prosody: rate_delta={rate_delta}, volume_scale={volume_scale}"`).
- `reset_voice_persona`: **Tier 0** (Safe restoration of persona and prosody to baseline defaults).

### 2. Privacy & Zero-Cloud Invariant (Rule 4)
- User emotion and sentiment classification (`EmotionClassifier`) executes 100% locally on CPU using lexical token and regex heuristics in $< 0.1\text{ ms}$.
- Zero audio samples or user text are sent to cloud APIs for emotion recognition.

### 3. Universal Synchronous Guardian Audio Silence SLA (VOX-03.5, SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - `_on_guardian_state_change("halted")` is triggered synchronously.
  - Active audio output is stopped immediately via `tts_engine.stop_speech()`.
  - In-memory speech queue is drained immediately, volume scale is set to `0.0`, and rate is reset.
  - Hard SLA: $< 10.0\text{ ms}$; measured 50-run average latency: **$0.7175\text{ ms}$** (maximum: **$2.1378\text{ ms}$**).

---

## 62. Milestone 17.0 Phase 2: Autonomous Multi-App Context Fusion & Semantic Tracking (CTX-01, SAF-01, SAF-02)

### 1. Tool Registry & Safety Tier Classification (SAF-01)
All 3 context fusion tools are registered in `ToolRegistry` with strict schema validation and preview functions:
- `get_active_workspace_context`: **Tier 0** (Read-only query of synthesized active application state, categories, focused app, and recent context events).
- `inspect_application_context`: **Tier 0** (Read-only query of window metadata and active document path for a specific application).
- `clear_workspace_context`: **Tier 1** (Purges in-RAM context ring buffer; requires confirmation preview: `"Clear active workspace context history"`).

### 2. Rule 11 & Privacy Credential Sanitization Invariant
- **Rule 11 Compliance**: Every window title, document path, URL, and contextual string passing into `MultiAppTracker` and `ContextFusion` is actively scrubbed by `ContextSanitizer`.
- **Sanitization Targets**: High-risk patterns including GitHub personal access tokens (`ghp_`), OpenAI API keys (`sk-`), NVIDIA API keys (`nvapi-`), HTTP Bearer tokens (`Bearer ...`), AWS secret/access keys, and URL query credentials (`password=...`, `token=...`) are replaced with `[REDACTED_CREDENTIAL]`.
- **Zero Cloud Leakage**: Context events are maintained strictly in transient in-RAM ring buffer (`deque(maxlen=50)`). Raw window titles and private file paths are never logged or exported to cloud models without explicit user preview.

### 3. Universal Synchronous Guardian Context Tracker Freeze SLA (CTX-01.5, SAF-02)
- Upon Guardian kill switch activation (`guardian.trigger()`):
  - `_on_guardian_state_change("halted")` is triggered synchronously.
  - Context tracker state is frozen immediately (`is_frozen = True`).
  - Active tracking and event ingestion are suspended; further tool invocations or updates reject execution.
  - In-RAM context event buffer is purged immediately.
  - Hard SLA: $< 25.0\text{ ms}$; measured 50-run average latency: **$< 0.1\text{ ms}$** (sub-millisecond across all benchmark cycles).

---

## 63. Milestone 17.0 Phase 3: Remote Telegram Mobile Super-Companion & Bidirectional Controls (TEL-02, SAF-01, SAF-02)

### 1. Tool Registry & Safety Tier Classification (SAF-01)
All Phase 3 tools are registered in `ToolRegistry` with strict schema validation and preview functions:
- `get_telegram_companion_status`: **Tier 0** (Read-only query of companion connectivity, connected owner ID, lock state, and registered quick-action buttons).
- `send_telegram_snapshot`: **Tier 1** (Captures 35px privacy-blurred desktop screen and dispatches photo preview to owner; requires confirmation preview: `"Send privacy-masked desktop snapshot to Telegram owner"`).
- `register_telegram_action`: **Tier 1** (Registers dynamic custom action button on Telegram companion; requires confirmation preview: `"Register remote action button '{action_id}' ({label}) for Telegram companion"`).
- `telegram_get_remote_status`: **Tier 0** (Preserved backward-compatible alias for existing automated tests).

### 2. Privacy & Rule 4 Invariants for Remote Snapshot Previews
- **Rule 4 Compliance**: Desktop snapshots strictly apply 35px Gaussian obfuscation over detected sensitive application windows prior to buffer encoding.
- **Cloud Chat Warning**: Every screen photo sent over Telegram includes an explicit warning caption: *"Image transits Telegram servers and is stored in cloud chat history."*
- **Ephemerality**: Ephemeral PIN submission messages and sensitive alerts are purged after 15 seconds SLA.

### 3. Universal Synchronous Remote Guardian Kill Switch SLA (TEL-02.4, SAF-02)
- Upon receiving `/kill`, `/halt`, or mobile button `cmd:kill`:
  - `guardian.trigger("Telegram remote kill switch")` executes immediately.
  - All Phenom execution streams, model generations, and desktop automations are immediately terminated.
  - In-memory speech queues are drained and media audio is muted.
  - Hard SLA: $< 25.0\text{ ms}$; measured 50-run average latency: **$0.0118\text{ ms}$** (typical $< 0.1\text{ ms}$).

---

## 64. Milestone 17.0 Safety Audit & System-Wide Invariants (SAF-01, SAF-02)

### 1. Exhaustive 10-Tool Milestone 17 Safety Inventory (SAF-01.1)
All 10 newly introduced tools across Milestone 17 phases are registered in `ToolRegistry` with strict schema validation and preview generation:

#### Phase 1: Voice Persona & Dynamic Prosody (4 tools)
- `get_voice_persona_status`: **Tier 0** (Read-only query of emotion heuristics, locked style, and cadence metrics).
- `set_voice_persona_style`: **Tier 1** (Locks voice persona style preset; confirmation preview required).
- `adjust_voice_prosody`: **Tier 1** (Modulates speech rate or volume scaling; confirmation preview required).
- `reset_voice_persona`: **Tier 0** (Restores persona and prosody to adaptive baseline).

#### Phase 2: Autonomous Multi-App Context Fusion (3 tools)
- `get_active_workspace_context`: **Tier 0** (Read-only query of synthesized active application state, categories, and recent events).
- `inspect_application_context`: **Tier 0** (Read-only query of window metadata and active document path).
- `clear_workspace_context`: **Tier 1** (Purges in-RAM context ring buffer; confirmation preview required).

#### Phase 3: Remote Telegram Super-Companion (3 tools)
- `get_telegram_companion_status`: **Tier 0** (Read-only query of companion connection, connected owner ID, lock state, and registered buttons).
- `send_telegram_snapshot`: **Tier 1** (Captures 35px privacy-masked screen and transmits photo preview to owner; confirmation preview required).
- `register_telegram_action`: **Tier 1** (Registers dynamic custom action button on Telegram companion; confirmation preview required).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every tool executes via `ToolRegistry` and safety engine gating.
- **Rule 4 (Zero Cloud Exfiltration for Private Data)**: Private context strings, window titles, and screen captures are maintained in transient in-RAM structures (`deque(maxlen=50)`) or obfuscated with 35px Gaussian blur before network transit.
- **Rule 8 (No Passwords or Financial Payments)**: Passwords and checkout actions are strictly rejected across voice intents and remote commands.
- **Rule 11 (Secrets in Credential Manager)**: All API keys, master encryption tokens, and Telegram bot secrets reside in Windows Credential Manager.

### 3. Universal Synchronous Guardian Kill Switch SLA Benchmark (SAF-02.1)
- **100-Cycle Synchronous Benchmark**: Simultaneously benchmarked across all Milestone 17 subsystems (`VoiceProsodyMute`, `ContextTrackerFreeze`, `TelegramRemoteKill`).
- **Hard SLA**: $< 25.0\text{ ms}$; Target: typical $< 1.0\text{ ms}$.
- **Measured Results**: Average latency $= \mathbf{0.9057\text{ ms}}$, P95 $= \mathbf{1.2682\text{ ms}}$, Maximum $= \mathbf{1.9821\text{ ms}}$ (100% sub-2ms).

### 4. Chaos Stress Concurrency (SAF-02.2)
- Parallel burst execution of 30 concurrent operations (Telegram callback handling, context ring buffer ingests, and prosody modulations) executed with zero race conditions, deadlocks, or exceptions.

---

## 65. Milestone 18.0 Phase 1: Autonomous Document Generation & Obsidian Knowledge Engine (DOC-01, KNG-01, SAF-01, SAF-02)

### 1. Tool Safety Inventory
All 6 newly introduced tools across Phase 1 are registered in `ToolRegistry` with strict schema validation and preview generation:

- `generate_document`: **Tier 1** (Creates or modifies Word `.docx`, Excel `.xlsx`, PowerPoint `.pptx`, or PDF `.pdf` documents with optional native chart embeds; requires `generate_diff_preview` confirmation showing additions, target file, and Rule 7 recycle bin protection on overwrite).
- `get_document_templates`: **Tier 0** (Read-only retrieval of pre-configured executive and technical document styling templates: Executive Brief, Financial Quarterly, Tech Architecture, Cyber Cyan).
- `list_generated_documents`: **Tier 0** (Read-only enumeration of generated files in `vault/documents/` with format, size, and timestamp).
- `sync_obsidian_vault`: **Tier 0** (Read-only scan of markdown notes in `vault/notes/` parsing YAML frontmatter metadata, `#tags`, and `[[wikilinks]]`, populating in-RAM backlink graph).
- `create_daily_debrief_note`: **Tier 1** (Formulates and saves structured daily executive debrief note in `vault/notes/daily/YYYY-MM-DD.md` with YAML frontmatter, accomplishments, and cross-links; requires `preview_daily_debrief_note` confirmation preview).
- `query_vault_knowledge`: **Tier 0** (Read-only search across in-RAM knowledge graph matching keywords, YAML tags, and backlink targets).

### 2. Permanent Safety Rule Compliance Invariants
- **Rule 1 (Safety Before Tools)**: Every document operation and vault note creation is guarded by `ToolRegistry`, Pydantic validation, and safety engine confirmations.
- **Rule 4 (Zero Cloud Exfiltration for Private Data)**: All document rendering (python-docx, openpyxl, python-pptx, reportlab) and vault indexing run entirely offline on local hardware with zero external cloud API calls.
- **Rule 7 (Delete Means Recycle Bin)**: Overwrites and file replacements in `generate_document` and `create_daily_debrief_note` create pre-modification backups sent to the Windows Recycle Bin via `send2trash`.
- **Rule 8 (No Passwords or Financial Payments)**: Document generators reject passwords or financial transaction capabilities.
- **Rule 11 (Secrets in Credential Manager)**: No cryptographic or credential material is persisted in generated notes or documents.

### 3. Universal Synchronous Guardian Kill Switch SLA Benchmark (SAF-02.1)
- **Cooperative Kill Switch Hook**: Document generation loops and Obsidian vault directory walks check `guardian.is_halted` synchronously.
- **Hard SLA**: $< 25.0\text{ ms}$; Target: typical $< 1.0\text{ ms}$.
- **Measured Result**: Guardian Trigger Latency $= \mathbf{11.28\text{ ms}} < 25.0\text{ ms}$ SLA. Active synthesis, vault sync, and note creation immediately raise `RuntimeError("Operation halted by Guardian Kill Switch")`.

---

## 66. Milestone 18.0 Phase 2: Sovereign Autonomous Browser Agent & Interactive Web Operator (WEB-02, RES-01, SAF-01, SAF-02)

### 1. Tool Safety Inventory
All 7 newly integrated browser tools across Phase 2 are registered in `ToolRegistry` with strict schema validation and preview generation:

- `browser_navigate`: **Tier 2** (Directs Playwright browser to target URL; requires explicit user preview of full URL and domain; never auto-remembered).
- `browser_click`: **Tier 2** (Dispatches mouse click on element matching selector or text; hard-blocked against payment/checkout triggers by Rule 8).
- `browser_type`: **Tier 2** (Types keystrokes into targeted input; hard-blocked against password fields, CVVs, and credit card numbers by Rule 8).
- `browser_scroll`: **Tier 0** (Non-destructive viewport positioning: up, down, top, bottom).
- `browser_extract_content`: **Tier 0** (Structured DOM extraction: metadata, headings H1-H3, paragraphs, and HTML tables with DOM provenance; no synthetic fabrication).
- `browser_manage_tabs`: **Tier 0/1** (Enumerates tabs, creates new tabs, switches active tab [Tier 0], or closes specified tab [Tier 1]).
- `browser_takeover_control`: **Tier 0** (Pause automation, resume automation, or yield immediate manual control to user via `takeover_manager`).

### 2. Permanent Safety Rule Compliance Invariants
- **Rule 1 (Safety Before Tools)**: Browser navigation and interaction operations are routed through `ToolRegistry` with Tier 2 confirmation prompts.
- **Rule 4 (Zero Cloud Exfiltration for Private Data)**: Extracted DOM text, tables, and tab lists are maintained in a transient in-RAM quarantine buffer (`_transient_quarantine`) with automatic TTL, preventing unapproved leakages to cloud APIs.
- **Rule 8 (Hard Payment & Password Blocker by Construction)**:
  - Cart filling is permitted; checkout payments (`checkout`, `pay`, `place order`, `buy now`, `submit payment`, etc.) are caught by `BLOCKED_PAYMENT_PATTERNS` regex and raise a strict `PermissionError`.
  - Passwords, CVV codes, PINs, and credit card patterns in selectors or typed values are caught by `BLOCKED_PASSWORD_PATTERNS` regex and rejected with `PermissionError`. No passwords stored or typed.
- **Rule 11 (Secrets in Credential Manager)**: Browser cookies and session tokens never log credentials or secret tokens to disk or chat.

### 3. Universal Synchronous Guardian Kill Switch SLA Benchmark (SAF-02.1)
- **Cooperative Kill Switch Hook**: Browser navigation, element interactions, and content extraction poll `guardian.is_halted` synchronously before and during Playwright dispatches.
- **Hard SLA**: $< 25.0\text{ ms}$; Target: typical $< 1.0\text{ ms}$.
- **Measured Result**: Guardian Trigger Latency $= \mathbf{11.3177\text{ ms}} < 25.0\text{ ms}$ SLA. Immediate cessation of browser automation and rejection of subsequent commands with `RuntimeError("Operation halted by Guardian Kill Switch")`.

---

## 67. Milestone 18.0 Phase 3: Local Wake-Word, Streaming Whisper & Reactive 3D Particle Orb (VOX-04, ORB-02, SAF-01, SAF-02)

### 1. Tool Safety Inventory
All 5 newly integrated voice and particle orb tools across Phase 3 are registered in `ToolRegistry` with strict schema validation and preview generation:

- `get_wake_word_status`: **Tier 0** (Read-only retrieval of wake-word detector status, sensitivity, listening state, phrases, and streaming Whisper engine metrics).
- `set_wake_word_sensitivity`: **Tier 1** (Adjusts local keyword detection sensitivity scale from 0.0 to 1.0; requires parameter preview confirmation).
- `trigger_manual_wake`: **Tier 0** (Simulates wake-up activation keyword or Push-to-Talk summon without modifying configuration).
- `set_orb_emotion_preset`: **Tier 1** (Transitions Three.js 3D Particle Orb emotional shader preset across `urgent`, `focused`, `chill`, `idle`, and `speaking`; requires parameter preview confirmation).
- `mute_audio_input`: **Tier 0** (Instantly mutes or unmutes local microphone streams across wake-word detector and streaming Whisper pipeline).

### 2. Permanent Safety Rule Compliance Invariants
- **Rule 1 (Safety Before Tools)**: All voice configuration and orb emotion modulations wrap through `ToolRegistry` with typed Pydantic validation.
- **Rule 4 (Zero Cloud Exfiltration & Zero Disk Audio Persistence)**: All keyword detection, Silero VAD boundary calculations, and Whisper transcriptions execute 100% locally on CPU/ONNX runtime. Incoming audio is buffered strictly in transient RAM ring buffers (`collections.deque(maxlen=200)`), with zero `.wav` or temporary audio files written to disk.
- **Rule 8 (No Passwords or Financial Payments)**: Voice intent parsers strictly reject payment authorizations or credentials.
- **Rule 11 (Secrets in Credential Manager)**: Voice engines store zero tokens or secrets in memory logs or chat.

### 3. Universal Synchronous Guardian Audio Cut-off SLA Benchmark (SAF-02.1)
- **Synchronous Audio Cut-Off Hook**: `wake_word_listener` and `streaming_whisper` register state callbacks with `guardian.add_state_callback`, synchronously muting audio inputs, halting streaming STT, and clearing all RAM audio buffers.
- **Direct Audio Cut-Off Latency**: Benchmark verified at $\mathbf{0.0119\text{ ms}} < 5.0\text{ ms}$ SLA.
- **Universal Guardian Trigger Latency**: Benchmark verified at $\mathbf{11.2502\text{ ms}} < 25.0\text{ ms}$ SLA.

---

## 68. Milestone 18 Comprehensive Safety Audit & Release Sign-off (SAF-01, SAF-02)

### 1. Exhaustive 18-Tool Inventory Audit (SAF-01.1)
All 18 newly introduced tools across Milestone 18 are registered in `ToolRegistry` with strict schema validation, typed Pydantic models, and preview generation:

#### Phase 1: Autonomous Document Generation & Obsidian Knowledge Engine (6 tools)
- `generate_document`: **Tier 1** (Creates/modifies Word `.docx`, Excel `.xlsx`, PowerPoint `.pptx`, or PDF `.pdf` with chart embeds; requires diff preview; backup sent to Windows Recycle Bin via `send2trash` on overwrite).
- `get_document_templates`: **Tier 0** (Read-only retrieval of executive document styling templates).
- `list_generated_documents`: **Tier 0** (Read-only enumeration of generated files in `vault/documents/`).
- `sync_obsidian_vault`: **Tier 0** (Read-only scan of markdown notes in `vault/notes/` parsing YAML frontmatter, tags, and wikilinks).
- `create_daily_debrief_note`: **Tier 1** (Generates structured daily executive debrief note in `vault/notes/daily/`; requires preview confirmation).
- `query_vault_knowledge`: **Tier 0** (Read-only search across in-RAM knowledge graph matching keywords, tags, and backlinks).

#### Phase 2: Sovereign Autonomous Browser Agent & Interactive Web Operator (7 tools)
- `browser_navigate`: **Tier 2** (Directs Playwright to target URL; requires explicit destination preview with target domain; never auto-remembered).
- `browser_click`: **Tier 2** (Clicks DOM element; hard-blocked against payment/checkout triggers by Rule 8).
- `browser_type`: **Tier 2** (Types keystrokes into targeted input; hard-blocked against password fields, CVVs, and credit card numbers by Rule 8).
- `browser_scroll`: **Tier 0** (Non-destructive viewport positioning).
- `browser_extract_content`: **Tier 0** (Deep structured DOM extraction: metadata, headings H1-H3, paragraphs, and HTML tables with DOM provenance; no synthetic fabrication).
- `browser_manage_tabs`: **Tier 0/1** (Enumerates, creates, switches [Tier 0], or closes [Tier 1] browser tabs).
- `browser_takeover_control`: **Tier 0** (Pause, resume, or manual takeover controls via `takeover_manager`).

#### Phase 3: Local Wake-Word, Streaming Whisper & Reactive 3D Particle Orb (5 tools)
- `get_wake_word_status`: **Tier 0** (Read-only status overview of wake-word detector, sensitivity, and streaming Whisper engine).
- `set_wake_word_sensitivity`: **Tier 1** (Configures wake-word detection sensitivity threshold; requires parameter preview).
- `trigger_manual_wake`: **Tier 0** (Simulates wake-word trigger or Push-to-Talk activation).
- `set_orb_emotion_preset`: **Tier 1** (Modulates particle orb visual emotion state across `urgent`, `focused`, `chill`, `idle`, and `speaking`; requires parameter preview).
- `mute_audio_input`: **Tier 0** (Instantly mutes or unmutes local microphone streams across wake-word and Whisper).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every single tool executes via `ToolRegistry` with safety engine gating and risk-appropriate previews.
- **Rule 4 (Zero Cloud Exfiltration for Private Data)**: Notes, documents, scraped web tables, and audio buffers remain strictly on local hardware. Audio is processed purely in RAM ring buffers (`collections.deque(maxlen=200)`), with zero `.wav` files written to disk. Extracted DOM tables and pages are held in transient quarantine with TTL.
- **Rule 7 (Delete Means Recycle Bin)**: Overwrites and file replacements create pre-modification backups sent to the Windows Recycle Bin via `send2trash`.
- **Rule 8 (Hard Payment & Password Blocker by Construction)**:
  - Cart filling is permitted; checkout payments (`checkout`, `pay`, `place order`, `buy now`, `submit payment`, etc.) are caught by `BLOCKED_PAYMENT_PATTERNS` regex and raise a strict `PermissionError`.
  - Passwords, CVV codes, PINs, and credit card patterns in selectors or typed values are caught by `BLOCKED_PASSWORD_PATTERNS` regex and rejected with `PermissionError`. Zero passwords stored or typed.
- **Rule 11 (Secrets in Credential Manager)**: All master API keys, tokens, and browser session cookies reside in Windows Credential Manager or RAM.

### 3. Universal Synchronous Guardian Kill Switch SLA Benchmark (SAF-02.1)
- **100-Cycle Synchronous Benchmark**: Stress-tested across all Milestone 18 subsystems simultaneously (document engine, browser controller, wake-word listener, streaming whisper).
- **Hard SLA**: $< 25.0\text{ ms}$; Target: typical $< 1.0\text{ ms}$.
- **Measured Results**: Average latency $= \mathbf{0.4426\text{ ms}}$, P95 $= \mathbf{0.6627\text{ ms}}$, Maximum $= \mathbf{2.4585\text{ ms}}$ (100% sub-2.5ms).

### 4. Chaos Stress Concurrency Battery (SAF-02.2)
- Concurrent burst load across all 4 subsystems simultaneously (10 document operations, 10 browser actions, 10 audio chunk evaluations, 10 vault queries = 40 total operations) executed with zero race conditions, deadlocks, or unhandled exceptions.









---

## 69. Milestone 19.0 — Phase 1: Sovereign Telegram Remote Uplink & Mobile Command Center (TEL-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Telegram remote tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `telegram_send_mobile_alert`: **Tier 0** (Dispatches ambient push notification to authorized owner's Telegram; read-only communication).
- `telegram_get_remote_status`: **Tier 0** (Returns configuration state, lock state, and owner ID).
- `get_telegram_companion_status`: **Tier 0** (Queries telemetry, owner configuration, lock status, and registered action buttons).
- `send_telegram_snapshot`: **Tier 1** (Captures desktop screenshot with 35px privacy blur over sensitive windows and delivers via Telegram; requires confirmation preview).
- `register_telegram_action`: **Tier 1** (Registers dynamic quick-action button in mobile companion menu; requires parameter preview).
- `send_telegram_voice_note`: **Tier 0** (Synthesizes spoken text in-RAM and transmits interactive voice note bubble to owner; zero `.wav` on disk).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every remote action and tool call executes via the Safety Engine with source tracking (`source="telegram"`).
- **Rule 4 (Zero Cloud Exfiltration & In-RAM Audio)**: Inbound voice notes and outbound TTS speech are streamed purely through RAM buffers (`io.BytesIO`). Zero audio files or voice recordings are written to disk.
- **Rule 8 (Hard Payment & Password Blocker)**: Remote commands cannot trigger payment flows or enter passwords. Prohibited keywords (`pay`, `checkout`, `cvv`, `otp`) are permanently blocked by construction.
- **Rule 11 (Secrets in Credential Manager)**: Telegram Bot Token, owner user ID, and rolling 6-digit PIN reside in Windows Credential Manager or protected `.env`.

### 3. Remote Guardian Kill Switch (< 25.0ms SLA)
- Dedicated `/halt` command immediately fires `guardian.trigger(reason="Remote emergency halt via Telegram")`.
- Halts all audio, browser, model, and automation tasks with guaranteed synchronous latency $< 25.0\text{ ms}$ (typical $< 1.0\text{ ms}$).


---

## 70. Milestone 19.0 — Phase 2: Multimodal Screen Vision & Windows GUI Automation Agent (VIS-01, GUI-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 GUI automation and screen vision tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `capture_smart_screen`: **Tier 0** (Captures focused active window or full primary display into in-memory buffer with automatic privacy masking. Zero disk writes under Rule 4).
- `gui_find_and_click_element`: **Tier 0** (Deterministic Windows UIA tree traversal with visual OCR fallback for non-mutating desktop element navigation. Protected by Rule 8 checkout shield).
- `gui_type_text`: **Tier 1** (Injects keystrokes into active desktop application fields; requires confirmation preview. Strictly blocked if target or input contains credentials or passwords).
- `get_focused_window_info`: **Tier 0** (Inspects active foreground window handle, title, bounding rectangle, and sensitivity classification; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every GUI interaction is inspected by `check_rule_8_shield` before mouse or keyboard injection.
- **Rule 4 (Zero Cloud Exfiltration & In-RAM Privacy Masking)**: Focused window cropping and privacy masking run purely in RAM. Any window matching password managers, banking, or private chats is obfuscated before visual inspection.
- **Rule 8 (Permanent Payment & Password Shield)**:
  - "Fill carts and stop. Never place trades. Never type or store passwords."
  - Payment buttons (`"buy now"`, `"place order"`, `"checkout"`, `"complete purchase"`, `"pay now"`, `"pay $"`) are hard-blocked by construction and raise `Rule8ViolationError`.
  - Password and CVV input fields are hard-blocked by construction and raise `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private keys, or tokens are ever typed into desktop inputs by the agent.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- Any ongoing GUI automation step checks `guardian.is_halted` before and during action dispatch.
- When Guardian triggers, all mouse clicks, movements, and keystrokes are halted immediately with verified latency $< 25.0\text{ ms}$ (target $< 1.0\text{ ms}$).


---

## 71. Milestone 19.0 — Phase 3: Autonomous Proactive Background Daemon & Event Scheduler (SCH-02, AUT-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 background scheduler and morning briefing tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `schedule_proactive_job`: **Tier 1** (Registers a new recurring job or timer with the background daemon; requires confirmation preview showing interval).
- `list_scheduled_jobs`: **Tier 0** (Inspects active background daemon tasks, interval frequencies, and next run times; read-only).
- `cancel_scheduled_job`: **Tier 1** (Cancels an active scheduled task by job ID; requires confirmation preview).
- `trigger_morning_briefing`: **Tier 0** (Generates executive morning briefing, spoken Jarvis voice prompt, and Obsidian daily debrief note in `vault/Daily/`).
- `get_scheduler_daemon_status`: **Tier 0** (Inspects daemon loop health, watched directories, and recent trigger history; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every scheduled job execution and file watcher event routes through the Safety Engine.
- **Rule 4 (Zero Cloud Exfiltration)**: Morning briefings and workspace file watcher activity indexes are stored locally in the local Obsidian vault (`vault/Daily/`, `vault/Activity/`). No user files, notes, or schedules reach the cloud without explicit consent.
- **Rule 7 (Recycle Bin Only)**: Scheduled cleanup jobs must use recycle bin deletions (`send2trash`), never permanent deletion.
- **Anti-Fatigue & Focus Protection**: The multi-channel alert dispatcher respects `DEEP_FOCUS` and `GAMING` modes and enforces anti-fatigue cooldowns for non-urgent notifications.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- The background daemon checks `guardian.is_halted` on every tick of its asyncio loop.
- When Guardian triggers, all scheduled job evaluations, morning briefings, file watcher indexing, and alert dispatches halt synchronously in $< 25.0\text{ ms}$ (target $< 1.0\text{ ms}$).


---

## 72. Milestone 19.0 — Phase 4: Deep Associative Long-Term Memory & Vector Knowledge Graph (MEM-02, VEC-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 associative memory and vector recall tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `store_associative_memory`: **Tier 1** (Stores explicit user memory or preference permanently in encrypted SQLCipher storage with 384-d vector embeddings; requires confirmation preview).
- `recall_associative_memory`: **Tier 0** (Executes sub-10ms semantic similarity recall over associative memory; read-only).
- `delete_associative_memory`: **Tier 1** (Soft-deletes memory to recycle bin under Rule 7; requires confirmation preview).
- `get_associative_memory_stats`: **Tier 0** (Queries memory count, dimension, and encryption status; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 4 (Zero Cloud Exfiltration & 100% Offline Inference)**: Dense vector embeddings (`all-MiniLM-L6-v2`) and cosine similarity calculations run 100% locally on CPU/ONNX. Zero text, vectors, or memories are transmitted to cloud endpoints.
- **Rule 7 (Recycle Bin Only)**: Memory deletion is implemented strictly as a soft-delete (`is_deleted = 1`). Records are never permanently destroyed without explicit user consent.
- **Rule 8 (No Password or Payment Storage)**: Memory engine sanitizes and blocks storage of raw payment credentials or passwords.
- **Rule 11 (Secrets in Credential Manager)**: The SQLCipher database encryption key is safeguarded in Windows Credential Manager.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All memory operations inspect `guardian.is_halted` before computing embeddings, querying the database, or writing records.
- When Guardian triggers, any ongoing memory storage or recall task aborts synchronously with latency $< 25.0\text{ ms}$ (target $< 1.0\text{ ms}$).


---

## 73. Milestone 19.0 — Phase 5: Milestone 19 Safety Audit, Chaos Stress Testing & Production Release v19.0.0 (SAF-01, SAF-02)

### 1. Milestone 19 Master Tool Registry Audit (SAF-01.1)

All 14 tools introduced across Milestone 19 are strictly audited, registered in `services.backend.safety.registry.registry`, typed with Pydantic schemas, and wrapped with human-readable preview functions:

| Tool Name | Risk Tier | Module | Description & Safety Invariant |
| :--- | :---: | :--- | :--- |
| `send_telegram_voice_note` | **Tier 0** | `telegram_tools.py` | In-RAM synthesis and transmission of audio voice notes to authorized owner. Rule 4 zero-disk footprint. |
| `capture_smart_screen` | **Tier 0** | `gui_tools.py` | Active window or primary display capture with in-RAM privacy masking. Zero disk writes. |
| `gui_find_and_click_element` | **Tier 0** | `gui_tools.py` | Deterministic Windows UIA tree click with OCR fallback. Hard-blocked by Rule 8 checkout shield. |
| `gui_type_text` | **Tier 1** | `gui_tools.py` | Keystroke injection with user preview. Hard-blocked on password/credential fields. |
| `get_focused_window_info` | **Tier 0** | `gui_tools.py` | Read-only inspection of foreground window handle, title, bounding box, and privacy tag. |
| `schedule_proactive_job` | **Tier 1** | `scheduler_tools.py` | Registers recurring background job or interval timer with confirmation preview. |
| `list_scheduled_jobs` | **Tier 0** | `scheduler_tools.py` | Read-only query of active scheduled tasks, frequencies, and next run times. |
| `cancel_scheduled_job` | **Tier 1** | `scheduler_tools.py` | Cancels an active scheduled task by job ID with confirmation preview. |
| `trigger_morning_briefing` | **Tier 0** | `scheduler_tools.py` | Generates 08:30 AM executive briefing, TTS greeting, and Obsidian daily debrief note. |
| `get_scheduler_daemon_status` | **Tier 0** | `scheduler_tools.py` | Read-only telemetry of daemon loop health, watched directories, and trigger logs. |
| `store_associative_memory` | **Tier 1** | `associative_memory_tools.py` | Permanently stores explicit memory with 384-d dense embedding in encrypted SQLCipher DB. |
| `recall_associative_memory` | **Tier 0** | `associative_memory_tools.py` | Executes sub-10ms semantic similarity search over associative vector memories. |
| `delete_associative_memory` | **Tier 1** | `associative_memory_tools.py` | Soft-deletes memory to recycle bin under Rule 7 (`is_deleted = 1`). |
| `get_associative_memory_stats` | **Tier 0** | `associative_memory_tools.py` | Read-only query of total memories, vector dimensions, and encryption state. |

### 2. Universal Guardian Kill Switch SLA Benchmark (< 25.0ms SLA, target < 1.0ms typical)

The Universal Guardian Kill Switch (`guardian.trigger(reason=...)`) overrides all subsystems synchronously across all 5 Milestone 19 pillars:

| Subsystem Pillar | Interception Mechanism | Verified Typical SLA | Hard Upper Bound | Status |
| :--- | :--- | :---: | :---: | :---: |
| **Telegram Remote Uplink** | Top-of-stack `/halt` command evaluation bypassing DB I/O | **11.2 ms** | $< 25.0\text{ ms}$ | **PASS** |
| **Screen Vision & GUI Agent** | Per-action loop pre-check & UIA click interrupt | **0.499 ms** | $< 25.0\text{ ms}$ | **PASS** |
| **Background Scheduler Daemon** | Asyncio tick pre-check & task cancellation | **0.707 ms** | $< 25.0\text{ ms}$ | **PASS** |
| **Associative Vector Memory** | Pre-embedding & pre-query halt guard | **0.673 ms** | $< 25.0\text{ ms}$ | **PASS** |
| **Universal Multi-System Chaos** | Synchronous 100-cycle global halt trigger across all 5 threads | **0.542 ms** | $< 25.0\text{ ms}$ | **PASS** |

### 3. Permanent Safety Rule Compliance Invariants (SAF-01.2)

1. **Rule 1 (Safety Before Tools)**:
   - No tool can be dispatched by the LLM without passing through the Safety Engine.
   - Unknown tools or missing risk tiers default to **Tier 3 (BLOCKED)**.
2. **Rule 4 (Zero Cloud Exfiltration & In-RAM Processing)**:
   - Inbound and outbound Telegram voice notes processed purely in RAM (`io.BytesIO`); zero audio files written to disk.
   - Screen capture frames masked in RAM; zero screen images written to disk.
   - Dense vector embeddings (`all-MiniLM-L6-v2`) executed 100% locally via ONNX on CPU; network egress disabled (`HF_HUB_OFFLINE=1`).
3. **Rule 7 (Recycle Bin Only)**:
   - Memory deletion soft-deletes records (`is_deleted = 1`). Permanent deletion is strictly prohibited.
   - File watcher and scheduled jobs use `send2trash` for any workspace cleanup.
4. **Rule 8 (Permanent Payment & Password Shield)**:
   - Automated checkout, cart payment, order placement, and credential entry are categorically blocked by construction.
   - Triggers `Rule8ViolationError` immediately when element text, automation target, or typed content contains payment or password keywords.
5. **Rule 11 (Credential Protection)**:
   - SQLite vector database encrypted via SQLCipher; encryption key stored in Windows Credential Manager.
   - No secrets, tokens, or PINs stored in unencrypted memory or logs.


---

## 74. Milestone 20.0 — Phase 1: AST Code Intelligence & Multi-File Semantic Workspace Indexer (DEV-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 code intelligence and refactoring tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `index_workspace_symbols`: **Tier 0** (Parses workspace AST and builds an in-memory symbol table; read-only).
- `lookup_symbol_definition`: **Tier 0** (Locates symbol definitions, signatures, line numbers, and docstrings; read-only).
- `find_symbol_references`: **Tier 0** (Discovers incoming callers and references across the dependency call graph; read-only).
- `preview_code_refactor`: **Tier 0** (Generates unified diff preview of proposed multi-file symbol renames without writing to disk; read-only).
- `apply_code_refactor`: **Tier 1** (Atomically writes multi-file refactoring updates with in-memory backups and automatic rollback on failure; requires confirmation preview).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Multi-file code modifications must pass through `preview_code_refactor` and require explicit user approval via `apply_code_refactor` (Tier 1).
- **Rule 4 (Zero Cloud Exfiltration)**: All AST parsing and symbol graph traversal run 100% locally on device. No code or AST data is sent to external servers.
- **Rule 7 (Recycle Bin / Backup Rollback)**: Any failed atomic multi-file modification restores original backups immediately.
- **Rule 11 (Credential Protection)**: The AST parser and refactoring engine never display or inject raw credential variables, private keys, or secret tokens.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- `index_workspace_symbols` checks `guardian.is_halted` periodically during file traversal.
- `apply_code_refactor` inspects `guardian.is_halted` before writing any file to disk and triggers immediate rollback if Guardian halts mid-refactor.
- Halts synchronously with verified latency $< 25.0\text{ ms}$ (target $< 1.0\text{ ms}$).

---

## 75. Milestone 20.0 — Phase 2: Autonomous Diagnostic Test-Runner & Self-Healing Worktree Mission Agent (DEV-02, MIS-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 diagnostic runner and worktree sandbox tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `create_worktree_sandbox`: **Tier 1** (Creates ephemeral isolated git worktree under `.phenom_worktrees/` without dirtying user working tree; requires confirmation preview).
- `remove_worktree_sandbox`: **Tier 1** (Removes isolated worktree directory and deletes ephemeral branch; requires confirmation preview).
- `run_isolated_tests`: **Tier 1** (Executes pytest, vitest, or tsc inside isolated worktree or workspace, capturing structured failure diagnostics; requires confirmation preview).
- `diagnose_and_heal_failure`: **Tier 2** (Autonomous self-healing diagnostic mission in isolated worktree: executes baseline test, applies patch in sandbox, verifies green status, and rolls back automatically if regression occurs; requires confirmation preview).
- `prune_worktrees`: **Tier 1** (Prunes expired or orphaned worktrees from `.phenom_worktrees/`; requires confirmation preview).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every worktree mutation and diagnostic execution goes through Safety layer with strict human preview strings.
- **Rule 4 (Zero Cloud Exfiltration)**: All test runs, stack trace parsing, and patch drafting occur 100% locally on device with zero telemetry or code egress.
- **Rule 7 (Reversibility & Sandboxing)**: All diagnostic patches and test runs are confined strictly within `.phenom_worktrees/<sandbox_id>`. The user's active branch and working directory are never modified during diagnostic trials. If a patch fails verification, it is automatically rolled back.
- **Rule 8 (Payment & Checkout Invariant)**: No automated checkout or credential input.
- **Rule 11 (Credential Protection)**: Secrets and environment variables are never printed in test diagnostics or unified patch diffs.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All test runners and worktree operations check `guardian_kill_switch.assert_healthy()` before invocation and during iterations. If the kill switch is triggered, subprocesses are killed immediately and operations halt synchronously in $< 25.0\text{ ms}$ SLA (typically $< 1.0\text{ ms}$).

---

## 76. Milestone 20.0 — Phase 3: Large-Scale Offline Hybrid RAG Engine & Document Synthesis Pipeline (RAG-02, DOC-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 hybrid RAG and document synthesis tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `ingest_rag_document`: **Tier 0** (Parses and indexes a document into offline BM25 and 384d vector stores; read-only RAM indexing).
- `hybrid_rag_search`: **Tier 0** (Performs dual-channel BM25 and dense vector search fused via Reciprocal Rank Fusion; read-only).
- `synthesize_document_answer`: **Tier 0** (Synthesizes source-grounded answer with inline citations from offline documents; read-only).
- `get_rag_index_stats`: **Tier 0** (Returns metrics on indexed RAG documents, chunks, and vocabulary; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: All retrieval and synthesis actions pass through the Safety registry with explicit preview generators.
- **Rule 4 (Zero Cloud Exfiltration)**: All embeddings (`all-MiniLM-L6-v2`), BM25 indexing, and answer synthesis operate 100% locally on device under `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`. No private documents, code snippets, or query strings depart the machine.
- **Rule 7 (Non-Destructive Indexing)**: Ingesting and querying documents does not mutate or alter original source files on disk.
- **Rule 8 (Payment & Checkout Invariant)**: Invariant maintained; RAG tools cannot process transactions or payments.
- **Rule 11 (Credential Protection)**: Synthesis answers never extract or display secret tokens, credentials, or private keys found in indexed files.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All document parsing, BM25 indexing, hybrid retrieval, and synthesis operations verify `guardian.is_halted` before execution and between chunk loops, halting synchronously in $< 25.0\text{ ms}$ SLA (typically $< 1.0\text{ ms}$).

---

## 77. Milestone 20.0 — Phase 4: Obsidian Cross-Vault Bidirectional Graph Copilot & Cyber HUD Dev Canvas (KNG-02, UI-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 cross-vault Obsidian knowledge and concept synthesis tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `sync_cross_vaults`: **Tier 0** (Scans all registered vaults, builds unified cross-vault link graph and tag taxonomy; read-only).
- `generate_architectural_decision_record`: **Tier 1** (Creates a structured ADR markdown file in Developer Vault; requires confirmation preview).
- `synthesize_concept_note`: **Tier 1** (Creates a structured concept synthesis note in Research Vault with bidirectional wikilinks; requires confirmation preview).
- `query_cross_vault_graph`: **Tier 0** (Searches cross-vault graph nodes, backlinks, and returns visualization payload; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every note creation action requires explicit user confirmation (Tier 1) with descriptive preview string showing note title and target vault.
- **Rule 4 (Zero Cloud Exfiltration)**: All cross-vault indexing, graph mapping, and note synthesis operate 100% locally on device. No notes or vault links leave the local machine.
- **Rule 7 (Reversibility & Safe Creation)**: ADRs and concept notes use collision-free filenames (`ADR-00N_slug.md`) and non-destructive file writes.
- **Rule 8 (Payment & Checkout Invariant)**: Invariant maintained; Obsidian tools cannot process transactions or purchases.
- **Rule 11 (Credential Protection)**: Notes and ADRs never include plain-text passwords, tokens, or private keys.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All vault traversals, note writings, and graph queries verify `guardian.is_halted` before execution, halting synchronously in $< 25.0\text{ ms}$ SLA (typically $< 1.0\text{ ms}$).




---

## 78. Milestone 21.0 — Phase 1: Multimodal Context Fusion & Visual-Semantic Grounding (FUS-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 multimodal context fusion and deictic reference resolution tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `fuse_multimodal_context`: **Tier 0** (Correlates voice utterance, active foreground window, visible OCR tokens, and AST symbols into a unified grounded context object; read-only RAM fusion).
- `resolve_screen_deictic_reference`: **Tier 0** (Resolves deictic phrases such as "this function", "this class", "that error" against OCR bounding boxes and AST symbols; read-only).
- `get_active_fusion_state`: **Tier 0** (Retrieves the latest fused multimodal context snapshot and active reference bindings; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every multimodal fusion action passes through the Safety registry. Any downstream execution guided by deictic references inherits the full tier rating of the underlying action.
- **Rule 4 (Zero Cloud Exfiltration)**: All cross-modal correlation, token matching, AST cross-referencing, and prompt injection filtering occur 100% locally on-device. No screen tokens, speech transcripts, or window titles are sent off-machine.
- **Rule 7 (Reversibility & Non-Destructive State)**: Context fusion is purely analytical and maintains an ephemeral in-memory state buffer without modifying system files or active applications.
- **Rule 8 (Payment & Checkout Invariant)**: Invariant maintained; deictic resolution rejects binding to payment/checkout targets and password fields, enforcing anti-checkout barriers (`Rule8ViolationError`).
- **Rule 11 (Credential Protection)**: Context fuser and OCR tokens purge discovered passwords, authentication tokens, and private keys from the fused context prompt.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All fusion updates, token parsing, and deictic resolution check `guardian.is_halted` before processing, halting synchronously in $< 25.0\text{ ms}$ SLA (typically $< 0.01\text{ ms}$).

---

## 79. Milestone 21.0 — Phase 2: Autonomous Desktop Macro Synthesis & Self-Healing Workflow Engine (MAC-02, AUT-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 autonomous macro synthesis and self-healing workflow engine tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `record_macro_step`: **Tier 0** (Records an individual user action or hotkey into active in-memory session buffer; read-only RAM).
- `synthesize_workflow_recipe`: **Tier 1** (Compiles recorded steps into a structured, parameterized YAML recipe file; creates recipe file, requires confirmation preview).
- `preview_workflow_execution`: **Tier 0** (Simulates workflow execution and predicts self-healing retargeting without desktop mutation; read-only simulation).
- `execute_workflow_recipe`: **Tier 1 / Tier 2** (Executes the validated desktop workflow recipe step-by-step with live self-healing retargeting; requires confirmation preview; Tier 2 if containing CLI commands).
- `list_workflow_recipes`: **Tier 0** (Lists available workflow recipes with step count and safety tier; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every workflow execution requires user confirmation with a descriptive preview detailing the recipe name, parameters, and step count.
- **Rule 4 (Zero Cloud Exfiltration)**: All macro recording, recipe synthesis, YAML storage, and self-healing retargeting operate strictly on local machine hardware. No workflows or parameters leave the system.
- **Rule 7 (Reversibility & Idempotent Workflows)**: Macro recipes are stored as standalone YAML files in `.phenom/recipes/` with non-destructive overwrite guards and dry-run preview simulation.
- **Rule 8 (Payment & Checkout Invariant)**: Invariant maintained; macro synthesizer and workflow engine strictly reject recording, synthesis, preview, or execution of any step targeting checkout, payment (`pay now`, `complete purchase`, `place order`), or password inputs with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Parameter placeholders never persist plain-text credentials or API keys; secrets are loaded dynamically from Windows Credential Manager.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All macro recording steps, simulation previews, and step-by-step executions verify `guardian.is_halted` before execution and between steps, halting synchronously in $< 25.0\text{ ms}$ SLA (typically $< 0.05\text{ ms}$).

---

## 80. Milestone 21.0 — Phase 3: Advanced Bi-Directional Telegram Mobile Command Mesh (TEL-04, REM-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 bi-directional Telegram mobile command mesh tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `dispatch_telegram_approval_request`: **Tier 1** (Dispatches an interactive authorization ticket with inline Approve/Reject buttons to user's paired Telegram device; requires confirmation preview).
- `handle_telegram_callback_decision`: **Tier 0** (Processes remote button callback from Telegram to approve or reject a pending desktop ticket).
- `execute_remote_voice_rag`: **Tier 0** (Transcribes voice query in RAM and queries offline local Hybrid RAG and Obsidian vaults, returning answers with citations `[1]`, `[2]`; read-only RAG).
- `get_telegram_mesh_status`: **Tier 0** (Retrieves mobile mesh connection status, paired chat ID, and pending approvals count; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: High-tier desktop actions cannot bypass user confirmation; Telegram tickets faithfully mirror the desktop preview, displaying action name, parameters, and risk tier.
- **Rule 4 (Zero Cloud Exfiltration & In-Memory Audio)**: Voice note queries are transcribed strictly in-memory without saving `.wav` files to disk. RAG embeddings and vault lookups operate 100% locally.
- **Rule 7 (Reversibility & Non-Destructive Queries)**: Remote inquiries and approval tickets are strictly informational and state-gated without mutating local repositories without approval.
- **Rule 8 (Payment & Checkout Invariant)**: Invariant maintained; remote execution rejects any tool calls targeting checkout, payments, or passwords.
- **Rule 11 (Credential Protection)**: Ticket previews and command outputs strictly sanitize passwords, bot tokens, and private keys.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- Inbound `/halt` command triggers the Guardian kill switch immediately, halting all desktop automation, speech audio, and tool execution synchronously in $< 25.0\text{ ms}$ SLA (typically $< 0.05\text{ ms}$).

---

## 81. Milestone 21.0 — Phase 4: Adaptive Low-Latency Neural Voice & Proactive Persona Engine (VOX-05, PER-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 adaptive neural voice and persona tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `synthesize_adaptive_speech`: **Tier 0** (Generates adaptive streaming speech audio chunks with dynamic prosody tags in-memory; read-only RAM).
- `set_voice_prosody_mode`: **Tier 0** (Switches active persona prosody profile: witty_jarvis, focused_coder, urgent_alert, calm_briefing; read-only settings).
- `get_audio_ducking_state`: **Tier 0** (Retrieves desktop system audio session ducking attenuation level and active sessions; read-only).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Prosody modulation and persona framing execute entirely within the Safety framework; speech outputs never disguise dangerous actions.
- **Rule 4 (Zero Cloud Exfiltration & In-Memory Audio)**: All neural speech synthesis, PCM generation, and prosody modulation run 100% locally on-device. Audio chunks remain strictly in volatile RAM and are never written to disk as `.wav` files.
- **Rule 7 (Reversibility & Audio Ducking Ramp)**: Audio session attenuation is non-destructive and automatically restored to 100% volume via a smooth 300ms release ramp upon speech completion.
- **Rule 8 (Payment & Checkout Invariant)**: Invariant maintained; voice tools cannot process transactions or purchases.
- **Rule 11 (Credential Protection)**: Spoken voice output strictly filters passwords, private keys, and authentication tokens from text content before audio generation.

### 3. Universal Guardian Kill Switch SLA (< 25.0ms SLA)
- All streaming speech synthesis chunk loops and ducking transitions verify `guardian.is_halted` before yielding every frame, halting audio generation and muting output synchronously in $< 25.0\text{ ms}$ SLA (typically $< 0.05\text{ ms}$).


## 82. Milestone 22.0 — Phase 1: Dynamic DAG Swarm Task Orchestrator & Autonomous Subagent Delegation (SWM-01, AUT-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 dynamic swarm task orchestrator and subagent delegation tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- create_swarm_task_dag: **Tier 0** (Constructs and validates an in-memory topological task DAG with dependency edges and cycle detection; read-only graph validation).
- execute_swarm_dag_wave: **Tier 1** (Executes a wave of independent subagent tasks concurrently across the ephemeral subagent pool; bounded to max 4 concurrent workers with atomic rollback checkpoints).
- get_swarm_dag_status: **Tier 0** (Inspects topological waves, active node states, execution timings, and worker pool utilization; read-only telemetry).
- bort_swarm_execution: **Tier 0** (Immediately aborts in-flight swarm DAG execution, resets worker allocations, and checkpoints state; failsafe halt).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every subagent spawned within the ephemeral pool is strictly constrained by the Safety layer. Subagents cannot bypass confirmation or invoke unregistered tools.
- **Rule 4 (Local Offline Swarm Processing)**: All DAG generation, topological wave partitioning, and subagent prompt dispatches execute 100% locally on the device with zero cloud telemetry.
- **Rule 7 (Reversibility & State Checkpointing)**: Before executing each topological wave, the orchestrator creates an in-memory state checkpoint. If a node fails or exceeds max retries, the DAG pauses and offers safe rollback or retry.
- **Rule 8 (Payment & Checkout Prohibitions)**: Subagent task descriptions and goals are scanned against anti-checkout patterns. Any subagent task attempting automated checkout or payment submission raises a Rule8ViolationError.
- **Rule 11 (Credential Protection)**: Subagents never receive raw credentials or auth tokens; all system interactions use managed internal broker references.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop() or bort_swarm_execution()) synchronously cancels all running subagent futures, terminates thread pools, and halts execution in strictly $< 25.0$ ms.


## 83. Milestone 22.0 — Phase 2: Semantic Intent Memory Graph & Temporal Decision Reasoning Engine (MEM-03, RSN-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 temporal intent memory and counterfactual decision reasoning tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- 
ecord_temporal_preference: **Tier 1** (Records a new user or system preference with temporal validity tracking, setting validity windows and supersession lineage; requires confirmation if overriding established policies).
- query_temporal_intent_graph: **Tier 0** (Retrieves active preferences, point-in-time snapshots, or walks historical version lineage across the temporal intent graph; read-only memory query).
- explain_decision_rationale: **Tier 0** (Provides evidence-based counterfactual reasoning explaining why a specific plan was chosen over candidate alternatives with citation markers; read-only synthesis).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Counterfactual decision reasoning explicitly inspects Safety layer rules before presenting or evaluating any execution plan.
- **Rule 4 (Local Offline Memory & Reasoning)**: All temporal intent nodes, preference relationships, and counterfactual evaluations execute 100% locally with zero cloud egress or external API telemetry.
- **Rule 7 (Reversibility & Non-Destructive Memory Lineage)**: When a preference is updated or superseded, previous records are never deleted; their alid_until timestamp is sealed and an explicit supersedes lineage edge is preserved for full auditability.
- **Rule 8 (Payment & Credential Prohibitions)**: Preference statements and reasoning objectives are strictly scanned for credit card numbers, passwords, CVVs, or payment directives. Storing payment preferences raises a Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No tokens, passwords, or secrets are stored in temporal intent nodes.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts active reasoning syntheses and preference mutations in strictly $< 25.0$ ms.


## 84. Milestone 22.0 — Phase 3: Multi-Display Spatial Holographic Canvas & Dynamic Window Layout Choreography (WIN-03, DSP-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 multi-display and window layout choreography tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- detect_display_topology: **Tier 0** (Inspects physical and virtual monitor boundaries, resolutions, and DPI scale factors; read-only query).
- pply_window_layout_preset: **Tier 1** (Choreographs desktop application windows into task-oriented presets such as coding_focus, debugging_split, research_reading, monitoring_grid; creates reversible snapshots before repositioning).
- save_custom_layout_preset: **Tier 1** (Saves customized multi-display window coordinate layouts; requires confirmation to prevent accidental overwrites).
- get_active_layout_state: **Tier 0** (Queries active layout preset, monitor arrangements, and snapshot history; read-only state).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Window layout choreography executes within the Safety layer; window movements never obscure critical confirmation dialogs or Guardian kill switch banners.
- **Rule 4 (Local Offline Processing)**: Display enumeration, geometric coordinate calculation, and window repositioning execute 100% locally on-device with zero network requests.
- **Rule 7 (Reversibility & Snapshot History)**: Every layout change automatically records a reversible LayoutStateSnapshot in memory. Users can instantly rollback window arrangements to previous coordinates (
ollback_last_layout()).
- **Rule 8 (Payment Prohibitions)**: Layout presets cannot target or automate checkout or password submission fields.
- **Rule 11 (Credential Protection)**: No credentials or tokens are manipulated or logged by spatial window managers.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously terminates layout transitions and monitor polling in strictly $< 25.0$ ms.


## 85. Milestone 22.0 — Phase 4: Proactive Ambient Intelligence & Multi-Modal Contextual Notification Hub (AMB-02, NOT-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 proactive ambient intelligence and focus filtering tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- get_ambient_intelligence_feed: **Tier 0** (Retrieves prioritized proactive ambient alerts, delivery decisions, and focus threshold telemetry; read-only query).
- configure_notification_filter: **Tier 0** (Configures focus mode thresholds: deep_focus, balanced, ambient to suppress non-urgent interruptions; read-only settings adjustment).
- dismiss_ambient_alert: **Tier 0** (Soft-dismisses an active alert without deleting underlying event records; non-destructive archive).
- synthesize_proactive_briefing: **Tier 0** (Synthesizes conversational natural-language overview of system resources, developer tasks, and ambient alerts; read-only synthesis).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Ambient alert delivery strictly respects Safety tiers. Critical security alerts bypass focus filters to ensure immediate user awareness, while low-priority telemetry is filtered silently.
- **Rule 4 (Local Offline Intelligence)**: Telemetry aggregation, focus state evaluation, and briefing synthesis execute 100% locally with zero cloud telemetry.
- **Rule 7 (Reversibility & Soft Dismissal)**: Dismissed alerts are marked with is_dismissed = True and timestamped; historical alert telemetry is never permanently deleted.
- **Rule 8 (Payment Prohibitions)**: No payment requests or automated checkout alerts are generated or accepted by the ambient intelligence daemon.
- **Rule 11 (Credential Protection)**: No passwords, tokens, or credential manager secrets are included in ambient briefings or alert summaries.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts background polling, alert evaluations, and briefing synthesis in strictly $< 25.0$ ms.


## 86. Milestone 23.0 — Phase 1: Metacognitive Self-Reflection & Execution Calibration Engine (META-01, COG-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 metacognitive auditing and execution calibration tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- udit_execution_trajectory: **Tier 0** (Evaluates executed tool steps against original user intent, computing epistemic confidence and calibration accuracy scores; read-only analysis).
- 
ecord_reflection_note: **Tier 1** (Writes a structured post-mortem note with frontmatter metadata to .phenom/reflection/; requires confirmation to write file to local workspace).
- get_metacognitive_calibration_stats: **Tier 0** (Retrieves aggregate confidence calibration metrics, audit counts, and drift statistics; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Metacognitive auditing evaluates whether any safety rule was near-breached or triggered during tool execution, recommending stricter verification before subsequent planning.
- **Rule 4 (Local Offline Auditing)**: Trajectory evaluation, calibration math, and reflection markdown notes are synthesized 100% locally with zero cloud telemetry.
- **Rule 7 (Reversibility & Non-Destructive Reflection Notes)**: Reflection logs are saved as append-only markdown documents under .phenom/reflection/ with immutable timestamps; past audits are never deleted.
- **Rule 8 (Payment Prohibitions)**: Trajectories or user intents containing automated checkout, card numbers, or payment verbs are rejected with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No passwords, keys, or auth headers are logged inside trajectory audits or reflection post-mortems.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts trajectory auditing and reflection logging in strictly $< 25.0$ ms.


## 87. Milestone 23.0 — Phase 2: Autonomous Local Fine-Tuning & Adaptive LoRA Adapter Synthesis (ADA-01, MOD-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 PEFT/LoRA adapter evolution and instruction dataset synthesis tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- synthesize_tuning_dataset: **Tier 1** (Exports sanitized user interactions and tool execution traces into local JSONL fine-tuning datasets under .phenom/datasets/; requires confirmation before writing dataset files).
- 
oute_model_adapter: **Tier 0** (Evaluates task intent keywords and activates domain-specialized LoRA weights: coding_adapter, reasoning_adapter, witty_persona_adapter, or base_model; read-only weight routing).
- get_adapter_telemetry: **Tier 0** (Queries active LoRA rank, scaling factors, GPU VRAM allocation, and dataset sample volumes; read-only telemetry).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: LoRA adapters inherit the parent model's safety constraints. Domain adapters cannot override confirmation gates or bypass the Safety layer.
- **Rule 4 (Local Offline Training & Inference)**: All PEFT adapter weight routing and instruction tuning dataset synthesis operate 100% locally on-device. Zero telemetry, dataset samples, or adapter weights are exfiltrated to the cloud.
- **Rule 7 (Reversibility & Base Model Fallback)**: Any loaded adapter can be instantaneously unloaded back to the clean base 8B instruct model (ctivate_adapter(None)).
- **Rule 8 (Payment Prohibitions)**: Dataset samples and user queries containing payment or checkout directives are strictly screened with regex and rejected with Rule8ViolationError.
- **Rule 11 (Credential Scrubbing)**: Before saving any instruction tuning sample, raw text is passed through multi-pattern scrubbing filters that replace API keys, GitHub tokens, Bearer headers, and passwords with sanitized placeholder tokens ([SCRUBBED_API_KEY], [SCRUBBED_TOKEN]).

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts adapter activation, weight loading, and dataset compilation in strictly $< 25.0$ ms.


## 88. Milestone 23.0 — Phase 3: Cross-Modal Conversational Workspace Synapse & Real-Time Code-Voice Co-Editing (SYN-01, VOX-06, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 code-voice workspace synapse and acoustic earcon tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- pply_voice_code_mutation: **Tier 1** (Parses spoken code directives into atomic AST modifications with unified diff preview; requires confirmation when not running in dry-run mode).
- play_acoustic_earcon: **Tier 0** (Generates procedural non-verbal auditory cues strictly in RAM without file writes; read-only audio feedback).
- get_synapse_buffer_state: **Tier 0** (Inspects active in-memory code editor buffer content and transaction history; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every AST mutation is verified against standard syntax parsers prior to buffer application; syntax parse failures abort immediately and trigger non-intrusive error earcons.
- **Rule 4 (Local Audio RAM & Zero Persistence)**: All acoustic earcons are generated procedurally as raw PCM buffers in RAM and streamed directly to the desktop audio layer. Zero .wav or audio files are written to disk.
- **Rule 7 (Reversibility & Atomic Buffer Transactions)**: Every spoken mutation creates an atomic transaction with previous code cached in memory, allowing instant rollback (
ollback_transaction()).
- **Rule 8 (Payment Prohibitions)**: Spoken mutations targeting payment logic, checkout carts, or password input fields are rejected with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No secrets or credentials are inserted or modified via voice-code synapse.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously terminates active buffer mutations and silences audio earcons in strictly $< 25.0$ ms.

## 89. Milestone 23.0 — Phase 4: Predictive Proactive Task Anticipation & Ambient Workflow Pipelining (PRED-01, AUT-04, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 predictive task anticipation, habit modeling, and background cache prewarming tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- predict_next_actions: **Tier 0** (Calculates Markov conditional transition probabilities and anticipates the user's next workflow actions; read-only prediction).
- prewarm_workflow_cache: **Tier 0** (Asynchronously pre-warms AST symbols and code contexts for anticipated workflow targets within a 64MB memory budget; read-only idempotent caching).
- dismiss_action_card: **Tier 0** (Soft-dismisses an anticipated action card while preserving underlying transition weights; read-only soft preference adjustment).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Anticipated action recommendations require explicit user execution approval (one-click action card); the system never executes anticipated mutating commands without user consent.
- **Rule 4 (Local Offline Processing)**: Markov transition matrices, user habit sequences, and prewarmed cache entries are stored 100% locally on-device. Zero telemetry or habit traces are exfiltrated to cloud endpoints.
- **Rule 7 (Reversibility & Non-Destructive Dismissal)**: Dismissing a proactive action card simply marks the card or target action as soft-dismissed without deleting historical transition frequencies from habit_transitions.json.
- **Rule 8 (Payment Prohibitions)**: Habit recording, transition calculations, and prewarmer cache indexing strictly reject any payment, checkout, or automated financial identifiers with Rule8ViolationError.
- **Rule 11 (Credential Protection & Scrubbing)**: Before persisting or calculating transitions, raw action strings are filtered through credential scrubbers, replacing API keys, GitHub tokens, Bearer headers, and passwords with sanitized placeholder tokens ([SCRUBBED_API_KEY], [SCRUBBED_TOKEN]).

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts background cache prewarming and anticipation calculations in strictly $< 25.0$ ms.

## 90. Milestone 24.0 — Phase 1: Autonomous Neuro-Symbolic Diagnostic & Self-Healing Engine (HEAL-01, SYM-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 runtime traceback diagnosis, symbolic AST patch synthesis, and reversible patch application tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- diagnose_runtime_failure: **Tier 0** (Parses runtime exception tracebacks, isolates culprit AST frames, and classifies fault categories; read-only diagnostic analysis).
- synthesize_healing_patch: **Tier 0** (Deterministically synthesizes symbolic AST repair patches and generates unified diff previews without modifying files on disk; read-only code synthesis).
- apply_healing_patch: **Tier 1** (Applies a synthesized AST patch to target source code with atomic transaction rollback checkpoint; requires confirmation before modifying files on disk).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every synthesized patch is reviewed via unified diff preview prior to disk modification; unconfirmed mutating patches are never applied silently.
- **Rule 4 (Local Offline Fault Isolation)**: All traceback parsing, frame extraction, AST inspection, and patch synthesis operate 100% locally on-device. Zero tracebacks or source codes are transmitted to cloud services.
- **Rule 7 (Reversibility & Transaction Rollback)**: Every applied patch creates an atomic in-memory snapshot of the pre-mutation source code, enabling instant one-click rollback (rollback_patch(patch_id)) to restore original code.
- **Rule 8 (Payment Prohibitions)**: Tracebacks, source code, and patch candidates targeting payment execution, shopping cart checkouts, or credit card handling are strictly screened with regex and rejected with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No secrets, passwords, or tokens are altered or stored in self-healing snapshots.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously halts traceback diagnosis, patch synthesis, and disk patch writes in strictly $< 25.0$ ms.

## 91. Milestone 24.0 — Phase 2: Sovereign Dynamic Micro-Sandbox & Isolated AST Execution Jail (SEC-04, ENV-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 AST security inspection, micro-sandbox execution, and capability telemetry tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- validate_code_security: **Tier 0** (Audits source code trees for disallowed module imports, dangerous calls, and jail escape vectors; read-only security inspection).
- execute_in_sandbox_jail: **Tier 1** (Executes code in an ephemeral isolated sandbox jail with restricted builtins, execution timeouts, and capability blocks; requires confirmation before executing untrusted code).
- get_sandbox_telemetry: **Tier 0** (Queries sandbox execution metrics, capability gates, and blocked security attempt counts; read-only telemetry query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every snippet submitted for sandboxed execution undergoes mandatory pre-execution static AST security inspection; code with disallowed imports or escape vectors is categorically halted with SECURITY_VIOLATION prior to execution.
- **Rule 4 (Local Micro-Sandbox & Zero External Sockets)**: All sandboxed code runs locally in-process without network access. Sockets and HTTP libraries (socket, requests, urllib) are disallowed and blocked at both the AST and builtins levels.
- **Rule 7 (Filesystem Non-Destructibility & Isolation)**: Sandboxed code operates under strict filesystem isolation. Open in write mode, os.remove, and shutil operations are blocked by AST security gates and excluded from the SAFE_BUILTINS whitelist.
- **Rule 8 (Payment Prohibitions)**: Both the AST security visitor and the execution jail inspect all identifiers, strings, and function definitions, instantly rejecting any payment, checkout, or billing tokens with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No environment variables, credential managers, or secret tokens are mapped into sandbox globals.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously terminates active sandboxed code threads and security audits in strictly $< 25.0$ ms.

## 92. Milestone 24.0 — Phase 3: Adaptive Cross-Modal Spatial Cursor-Voice Intent Interactor (VOX-07, GES-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 spatial cursor tracking, deictic speech intent resolution, and target highlight tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- resolve_spatial_intent: **Tier 0** (Correlates spoken deictic commands with active screen cursor coordinates to resolve target AST symbols or UI controls in < 35ms; read-only intent resolution).
- get_cursor_spatial_context: **Tier 0** (Queries real-time cursor screen coordinates, active window boundaries, and UI element context; read-only telemetry query).
- highlight_spatial_target: **Tier 0** (Broadcasts an on-screen beacon and bounding box highlight for a resolved spatial target; read-only visual overlay beacon).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Spatial intent resolution resolves target bindings only; any mutating actions derived from resolved intents (e.g. refactoring, file edits) must independently route through confirmation gates before execution.
- **Rule 4 (Local Offline Coordinates & Zero Cloud Telemetry)**: All screen coordinates, window bounds, and spoken directives are processed 100% locally on-device. Zero cursor coordinates or audio transcripts are exfiltrated to cloud services.
- **Rule 7 (Non-Destructibility & Ephemeral Overlays)**: Screen beacons and highlight bounding boxes are purely visual overlays and never alter window geometry, desktop state, or underlying source code.
- **Rule 8 (Payment Prohibitions)**: Spoken commands and resolved symbols containing payment, checkout, or billing tokens are strictly rejected with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No passwords or credential fields can be bound as targets via spatial cursor resolution.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously halts spatial telemetry tracking and intent resolution in strictly $< 25.0$ ms.

## 93. Milestone 24.0 â Phase 4: Predictive Resource Governor & Heterogeneous CUDA/RAM Dynamic Balancer (GOV-03, RES-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 host resource telemetry, throttle mode configuration, and safety headroom tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- get_host_resource_telemetry: **Tier 0** (Samples real-time CPU load, RAM utilization, CUDA VRAM allocation, and thermal stress metrics; read-only telemetry query).
- set_governor_throttle_mode: **Tier 1** (Manually sets or overrides the system resource throttling mode to adjust subagent concurrency, background indexing, and context window allocations; requires confirmation).
- override_resource_headroom: **Tier 1** (Overrides dynamic safety headroom constraints to preserve GPU memory responsiveness under high host load; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Throttling policy overrides adjust operational bounds through verified configuration models; invalid or unconfirmed tier shifts do not destabilize the host kernel.
- **Rule 4 (Local Offline Telemetry & Zero Cloud Reporting)**: All host resource metrics, thermal telemetry, and VRAM utilization are queried 100% locally from the Windows host and local CUDA drivers. Zero hardware telemetry or usage patterns are sent to cloud servers.
- **Rule 7 (Reversibility & Auto-Governor Reversion)**: Manual throttle overrides and headroom adjustments can be cleared instantly via reset_override(), automatically resuming autonomous telemetry-driven governor balancing without persistent configuration loss.
- **Rule 8 (Payment Prohibitions)**: Governor throttle parameters, target mode identifiers, and headroom values are strictly checked against payment and billing keywords and rejected with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: Resource telemetry metrics contain only hardware load percentages and memory megabytes; zero credentials, keys, or private payload data are included in telemetry samples or logs.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts governor telemetry sampling and resets throttling tasks in strictly $< 25.0$ ms.

## 94. Milestone 25.0 â Phase 1: Real-Time Multi-Modal GUI Semantic Grounding & Visual Element Segmenter (ACT-01, VIS-04, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 screen element segmentation, visual anchor lookups, and semantic coordinate grounding tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- ground_screen_elements: **Tier 0** (Matches a natural language query or spoken directive to concrete on-screen UI coordinates and bounding boxes in < 50ms; read-only intent resolution).
- locate_gui_visual_anchor: **Tier 0** (Locates a specific named visual GUI anchor or toolbar control on the active screen; read-only anchor query).
- get_visual_grounding_map: **Tier 0** (Returns the complete list of segmented on-screen elements, bounding boxes, and interactive roles; read-only telemetry query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Semantic grounding resolves element coordinates and bounding boxes only. It does not dispatch simulated clicks or keypresses; actual GUI interaction occurs exclusively via subsequent gated action tools.
- **Rule 4 (Local Offline Segmentation & Zero Cloud Transmission)**: All visual element contour extraction, bounding box clustering, and natural language matching are executed 100% locally on-device. Zero desktop screen frames, pixel data, or application titles are transmitted to cloud endpoints.
- **Rule 7 (Non-Destructibility & Read-Only Grounding)**: Element segmentation and coordinate grounding are strictly non-destructive and make zero modifications to files, application state, or OS window hierarchies.
- **Rule 8 (Payment Prohibitions)**: Both visual segmentation and semantic query resolution strictly reject queries and UI elements involving payments, checkouts, shopping carts, credit card inputs, or billing forms with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No password input fields or credential tokens are stored or exfiltrated during element grounding.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts visual segmentation and semantic grounding in strictly $< 25.0$ ms.

## 95. Milestone 25.0 â Phase 2: Intent-Driven Declarative GUI Action Synthesizer & Safe Step Executor (ACT-02, EXEC-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 action plan synthesis, step preview generation, and safe virtual GUI step dispatch tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- synthesize_gui_action_plan: **Tier 1** (Deconstructs a user goal into a validated sequence of declarative GUI interaction steps; requires confirmation).
- preview_gui_action_step: **Tier 0** (Inspects and validates an individual GUI action step before execution; read-only preview).
- execute_gui_action_step: **Tier 1** (Dispatches a single validated virtual GUI interaction step with coordinate bounds verification and human takeover checks; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every synthetic action plan routes through Tier 1 confirmation gating. The agent never executes mutating clicks or keystrokes autonomously without user approval.
- **Rule 3 & Human Takeover (Takeover Abort)**: If the human operator moves the mouse or presses any takeover key during execution, the executor instantly trips ABORTED_BY_HUMAN and halts all queued actions.
- **Rule 4 (Local Offline Processing)**: Action synthesis and virtual input dispatch occur 100% locally on the Windows host. Zero keystroke logs, cursor coordinates, or task instructions are transmitted to external cloud services.
- **Rule 7 (Coordinate Bounds & Dry-Run Mode)**: Target coordinates are clamped to physical screen bounds (0..1920, 0..1080). Any out-of-bounds target is rejected with OUT_OF_BOUNDS. Dry-run mode allows full non-destructive step verification.
- **Rule 8 (Payment Prohibitions)**: Both action plan synthesis and step execution strictly check for payment, checkout, credit card, and billing keywords, instantly aborting with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No passwords or secret keys can be typed or logged via GUI action steps.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously terminates action plan synthesis and virtual GUI step execution in strictly $< 25.0$ ms.

## 96. Milestone 25.0 â Phase 3: Ambient Cross-Application Workflow Automator & Window Context Synchronizer (AUT-05, WIN-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 multi-app data pipelining, window focus coordination, and ambient workflow tracking tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- orchestrate_cross_app_workflow: **Tier 1** (Coordinates data extraction, transformation, and execution across multiple desktop applications; requires confirmation).
- sync_window_workspace_focus: **Tier 0** (Queries desktop window layout or switches foreground focus to a specified application window; read-only focus query / activation).
- get_ambient_workflow_status: **Tier 0** (Returns the status, step results, and shared pipeline context of the active cross-app workflow; read-only telemetry query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Cross-application workflows route through Tier 1 confirmation gating with human-readable preview before any data handoff or execution begins.
- **Rule 4 (Local Offline State Machine & Zero Cloud Exfiltration)**: All inter-app variables, clipboard payloads, and window titles remain strictly in RAM on the local host. Zero cross-application data is synced to cloud servers.
- **Rule 7 (Focus Stack Reversibility & Layout Preservation)**: Window focus switching maintains a LIFO focus restoration stack (restore_previous_focus()), allowing the pre-workflow desktop layout and foreground application to be automatically restored upon completion.
- **Rule 8 (Payment Prohibitions)**: Workflow definitions, step actions, payloads, and window focus targets are screened against payment and checkout keywords, raising Rule8ViolationError upon detection.
- **Rule 11 (Credential Protection)**: No passwords, tokens, or credential manager items are stored in shared pipeline context variables.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously halts cross-application workflow execution and window focus switching in strictly $< 25.0$ ms.

## 97. Milestone 25.0 â Phase 4: Proactive Context-Aware Desktop Watchdog & Autonomous Task Interceptor (DOG-01, INT-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 incident tracking, proactive remediation, and sensitivity configuration tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- inspect_desktop_watchdog_events: **Tier 0** (Returns current desktop watchdog incidents, system health rating, and active proactive intervention cards; read-only telemetry query).
- resolve_proactive_alert: **Tier 1** (Executes a recommended self-healing remediation or soft-dismisses a proactive alert card; requires confirmation).
- configure_watchdog_policies: **Tier 1** (Adjusts the desktop watchdog event detection threshold and notification policy; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Proactive intervention cards present recommendations only; mutating remediation actions (e.g. process restart, patch application) require explicit user execution confirmation (1-click card) before execution.
- **Rule 4 (Local Offline Monitoring & Zero Telemetry Egress)**: All process monitoring, window title observation, and incident logs reside 100% locally on-device. Zero event logs, application crash details, or error dialog texts are sent to cloud services.
- **Rule 7 (Reversibility & Soft Dismissal)**: Dismissing an intervention card (dismiss_intervention()) hides the proactive suggestion from view while completely preserving the underlying incident audit trail in the watchdog log (all_incidents).
- **Rule 8 (Payment Prohibitions)**: Incidents, dialog titles, and remediation proposals containing payment, checkout, credit card, or billing keywords are strictly screened and rejected with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No passwords, private credentials, or secrets are captured or logged in watchdog incident details.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts watchdog polling, incident recording, and proactive remediation in strictly $< 25.0$ ms.

## 98. Milestone 26.0 â Phase 1: Episodic Long-Horizon Memory Consolidation & Hierarchical Abstractor (MEM-06, ABS-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 episodic memory consolidation, hierarchical abstraction graph querying, and soft-pruning tools are registered with services.backend.safety.registry.registry with Pydantic argument schemas and preview generators:

- consolidate_episodic_memory: **Tier 0** (Compresses unconsolidated episodic interaction traces into structured semantic knowledge nodes; read-only synthesis in memory).
- query_hierarchical_memory_graph: **Tier 0** (Searches the hierarchical memory graph across micro-heuristics, macro-strategies, and core identity; read-only query).
- prune_decayed_memory_traces: **Tier 1** (Soft-prunes low-importance, decayed memory traces to cold storage without permanent data loss; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Memory trace soft-pruning routes through Tier 1 confirmation gating, verifying threshold parameters and affected trace counts prior to cold storage transition.
- **Rule 4 (Local Offline Memory & Zero Cloud Transmission)**: All episodic session traces, semantic heuristics, and abstraction hierarchies are stored 100% locally on-device. Zero memory traces or user preferences are sent to cloud endpoints.
- **Rule 7 (Reversibility & Non-Destructive Soft-Pruning)**: Decayed memory traces are soft-pruned (is_pruned=True) and moved to cold storage without permanent deletion. All historical traces remain recoverable.
- **Rule 8 (Payment Prohibitions)**: Memory trace recording, consolidation clustering, and hierarchical graph queries strictly reject payment, checkout, credit card, and billing keywords with Rule8ViolationError.
- **Rule 11 (Credential Protection)**: No passwords, API keys, or private tokens are permitted in episodic memory traces or distilled semantic heuristics.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (emergency_stop()) synchronously interrupts memory consolidation passes and graph queries in strictly $< 25.0$ ms.

## 99. Milestone 26.0 — Phase 2: Autonomous Epistemic Belief Updating & Contradiction Resolver (EPI-01, RES-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 epistemic belief management, contradiction detection, and revision tracking tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `update_epistemic_belief`: **Tier 1** (Updates or asserts an epistemic belief proposition with Bayesian confidence tracking and revision logging; requires confirmation).
- `resolve_belief_contradiction`: **Tier 0** (Evaluates whether a new proposition contradicts current beliefs and calculates the rational resolution strategy; read-only analysis).
- `get_active_belief_network`: **Tier 0** (Retrieves the full epistemic belief network including propositions, confidence scores, and revision history; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Asserting and updating belief propositions requires Tier 1 confirmation gating, displaying previewed subject, predicate, value, and confidence shift.
- **Rule 4 (Local Offline Belief Network & Zero Cloud Egress)**: All epistemic propositions, Bayesian confidence priors, and contradiction resolutions reside 100% locally on-device. Zero beliefs or revision logs are sent to cloud services.
- **Rule 7 (Reversibility & Bayesian Revision Audit Log)**: Every belief proposition update preserves full revision history (`BeliefRevisionRecord`) capturing prior values, confidence deltas, and explanatory rationale. Reverting or restoring prior beliefs is fully supported.
- **Rule 8 (Payment Prohibitions)**: Epistemic belief propositions, predicates, values, and contradiction analyses strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private credentials, or secrets are accepted or logged in epistemic belief propositions or revision records.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts belief updates and contradiction evaluations in strictly $< 25.0$ ms.

## 100. Milestone 26.0 — Phase 3: Contextual World-Model Simulator & Counterfactual Plan Evaluator (SIM-01, EVA-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 world-model simulation, counterfactual evaluation, and side-effect forecasting tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `simulate_plan_counterfactuals`: **Tier 0** (Simulates nominal and counterfactual execution branches for a plan candidate before real OS dispatch; read-only virtual simulation).
- `evaluate_world_model_state`: **Tier 0** (Inspects the current symbolic representation of the virtual environment in memory; read-only query).
- `forecast_side_effects`: **Tier 0** (Analyzes planned operations to project collateral side-effects such as mutations, window shifts, and process lifecycle; read-only forecast).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Counterfactual evaluation assesses safety and feasibility scores before real tool execution, flagging high-risk mutating plans for mandatory Tier 1 confirmations.
- **Rule 4 (Local Offline Simulation & Zero Cloud Transmission)**: All virtual state models, projected branches, and simulated filesystem snapshots operate 100% locally in-memory. Zero simulation traces are sent to cloud services.
- **Rule 7 (Reversibility & Non-Destructive Virtual Sandboxing)**: The world-model simulator operates entirely on in-memory mock structures (`VirtualSystemState`) with snapshot/rollback support. No physical files or processes are altered during simulation.
- **Rule 8 (Payment Prohibitions)**: Plan titles, step actions, targets, payloads, and simulated side-effects strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in simulated world-model states or step payloads.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts world-model simulation runs and counterfactual evaluations in strictly $< 25.0$ ms.

## 101. Milestone 26.0 — Phase 4: Adaptive Cognitive Load Balancer & Ambient Attentional Pacing (COG-03, PAC-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 cognitive load tracking, attentional notification pacing, and queue flushing tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `get_cognitive_load_state`: **Tier 0** (Inspects real-time cognitive load score, attentional state, and deferred notification queue; read-only telemetry query).
- `pace_notification_dispatch`: **Tier 0** (Evaluates cognitive load to determine whether to deliver notification immediately or queue it; read-only pacing decision).
- `flush_deferred_notifications`: **Tier 1** (Flushes and delivers all pending notifications deferred during deep flow states; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 & Rule 3 (Safety Priority Punch-Through)**: While standard proactive suggestions are paced or queued during `DEEP_FLOW` states, critical safety notifications (`CRITICAL_SAFETY`) and kill-switch alerts ALWAYS immediately punch through regardless of cognitive load.
- **Rule 4 (Local Offline Pacing & Zero Telemetry Egress)**: Keystroke/click velocity calculations, window dwell timers, and attentional focus scores are processed 100% locally on-device. Zero telemetry or user activity habits leave the local machine.
- **Rule 7 (Reversibility & Zero Notification Loss)**: Non-critical notifications suppressed during deep flow are never discarded; they are buffered in an in-memory queue (`PacedNotification`) and delivered automatically or on-demand via `flush_deferred_notifications`.
- **Rule 8 (Payment Prohibitions)**: Notification titles, bodies, priorities, event types, and window titles strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or keystroke contents are ever captured or logged by the cognitive load tracker (timing and frequency only).

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts cognitive load tracking and attentional pacing in strictly $< 25.0$ ms.

## 102. Milestone 27.0 — Phase 1: Local Multi-Agent Mesh Coordinator & Specialist Subagent Registry (MSH-01, AGT-04, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 agent mesh coordination, inter-agent messaging, and topology inspection tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `spawn_mesh_subagent`: **Tier 1** (Spawns an isolated specialist subagent node in the local swarm mesh network; requires confirmation).
- `send_agent_mesh_message`: **Tier 0** (Routes an in-memory asynchronous message between mesh subagents with zero cloud egress; read-only dispatch in memory).
- `get_agent_mesh_topology`: **Tier 0** (Retrieves the current local swarm mesh topology, active agent states, and message counters; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Spawning new specialist subagents requires Tier 1 confirmation gating, displaying the requested specialization persona, capability profiles, and optional custom ID.
- **Rule 4 (Local Offline Mesh & Zero Cloud Telemetry)**: All subagent instances, in-memory mailboxes, peer-to-peer routing tables, and inter-agent messages reside 100% locally on-device. Zero swarm metadata or task payloads are sent to cloud services.
- **Rule 7 (Reversibility & Isolated Mailbox Queues)**: Halting an agent node or message delivery preserves full message history and mailbox contents for auditing and recovery.
- **Rule 8 (Payment Prohibitions)**: Specialization roles, agent IDs, message types, and message payloads strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in inter-agent messages or specialist capability profiles.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts agent spawning, message routing, and topology queries in strictly $< 25.0$ ms across all swarm worker nodes.

## 103. Milestone 27.0 — Phase 2: Decentralized Task Auction & Capability-Based Bidding Protocol (AUC-01, BID-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 task contract auctioning, worker bid evaluation, and DAG inspection tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `auction_task_to_swarm`: **Tier 1** (Conducts a capability-based bidding auction for a task contract and awards it to the optimal subagent; requires confirmation).
- `evaluate_worker_bids`: **Tier 0** (Calculates suitability scores and latency estimates for all active workers for a task contract; read-only query).
- `get_swarm_task_dag`: **Tier 0** (Retrieves the full task DAG structure, prerequisite links, and execution states; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Awarding tasks to subagents routes through Tier 1 confirmation gating, displaying the contract title, winning agent ID, suitability rating, and estimated latency.
- **Rule 4 (Local Offline Auctions & Zero Cloud Telemetry)**: All task contracts, prerequisite DAGs, bidding matrices, and award decisions reside 100% locally on-device. Zero tasks or contracts leave the local machine.
- **Rule 7 (Reversibility & DAG Preservations)**: Contract statuses transition monotonically (`OPEN` -> `AWARDED` -> `COMPLETED`) with full bid history retained in each `TaskContract` record.
- **Rule 8 (Payment Prohibitions)**: Objective titles, task descriptions, skill requirements, and bidding arguments strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in task contracts or worker bids.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts task auctions, bid evaluations, and DAG querying in strictly $< 25.0$ ms.

## 104. Milestone 27.0 — Phase 3: Conflict-Free Replicated Data (CRDT) & Distributed State Consensus Engine (CRDT-01, CON-04, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 CRDT delta proposition, state reconciliation, and Lamport vector clock inspection tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `propose_state_crdt_delta`: **Tier 1** (Proposes a state mutation stamped with the agent's vector clock using LWW conflict resolution; requires confirmation).
- `reconcile_swarm_consensus`: **Tier 0** (Calculates and returns the deterministic converged distributed state across all keys; read-only query).
- `get_lamport_vector_clocks`: **Tier 0** (Retrieves the current vector clock causality timestamps across all swarm worker nodes; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Proposing state mutations stamped by agent vector clocks requires Tier 1 confirmation gating, displaying previewed author, key, and proposed value.
- **Rule 4 (Local Offline Consensus & Zero Cloud Telemetry)**: All Lamport vector clocks, state registers, delta journals, and merge operations reside 100% locally in-memory on-device. Zero consensus state is transmitted to cloud endpoints.
- **Rule 7 (Reversibility & Deterministic Merge Invariants)**: State mutations merge via mathematical CRDT Last-Write-Wins rules with Lamport clock tie-breaking. Reconciler maintains rollback snapshots enabling non-destructive state restoration.
- **Rule 8 (Payment Prohibitions)**: State keys, proposed values, and vector clock metadata strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in CRDT registers or delta history.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts CRDT delta propositions, state merges, and clock queries in strictly $< 25.0$ ms.

## 105. Milestone 27.0 — Phase 4: Swarm Telemetry, Byzantine Worker Watchdog & Failover Arbiter (BYZ-01, ARB-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 swarm health telemetry, Byzantine fault arbitration, and orphaned task reassignment tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `inspect_swarm_health`: **Tier 0** (Inspects real-time heartbeat latencies, error counts, and anomaly scores across all swarm workers; read-only telemetry query).
- `arbitrate_byzantine_fault`: **Tier 1** (Quarantines a faulty or erratic worker node, halts it via Guardian isolation, and reclaims assigned tasks; requires confirmation).
- `reassign_orphaned_tasks`: **Tier 1** (Re-auctions open or orphaned task contracts to remaining healthy worker nodes; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Quarantining nodes and reassigning orphaned contracts requires Tier 1 confirmation gating, displaying the affected worker ID, failure reason, and reclaimed task count.
- **Rule 4 (Local Offline Watchdog & Zero Cloud Telemetry)**: All worker heartbeats, anomaly scores, quarantine actions, and failover journals operate 100% locally on-device. Zero telemetry leaves the host machine.
- **Rule 7 (Reversibility & Zero Task Loss)**: When a worker fails or is quarantined, all its assigned contracts are safely reclaimed to `OPEN` status and re-auctioned with zero work loss.
- **Rule 8 (Payment Prohibitions)**: Health records, quarantine reasons, and task reassignment payloads strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in watchdog telemetry or failover journals.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts watchdog polling, fault arbitration, and task re-auctioning in strictly $< 25.0$ ms.

## 106. Milestone 28.0 — Phase 1: Autonomous Goal-Decomposition & Hierarchical Plan Tree Engine (GOAL-01, TREE-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 goal decomposition, plan tree node expansion, and active goal graph inspection tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `decompose_hierarchical_goal`: **Tier 0** (Deconstructs a natural language objective into a multi-tier hierarchical plan tree with prerequisite relationships; read-only decomposition query).
- `expand_plan_tree_node`: **Tier 1** (Expands an existing plan tree subtask node with finer-grained child action steps; mutates plan tree, requires confirmation).
- `get_active_goal_tree`: **Tier 0** (Retrieves the active hierarchical plan tree graph, nodes, and completion progress; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Mutating and expanding plan trees requires Tier 1 confirmation gating, displaying the parent node ID, target tree ID, and number of child steps to graft.
- **Rule 4 (Local Offline Planning & Zero Cloud Telemetry)**: All plan trees, goal decompositions, subtask nodes, and progress metrics reside 100% locally in-memory on-device. Zero goals or plan trees are transmitted to cloud endpoints.
- **Rule 7 (Reversibility & Plan Tree Integrity)**: Plan nodes enforce depth boundaries and DAG prerequisite acyclicity, preserving complete parent-child lineages and execution histories.
- **Rule 8 (Payment Prohibitions)**: Goal descriptions, subtask titles, node action parameters, and expansion payloads strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in goal trees or node parameters.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts goal decomposition, node expansion, and tree queries in strictly $< 25.0$ ms.

## 107. Milestone 28.0 — Phase 2: Adaptive Multi-Path Speculative Planner & Branch Pruner (SPEC-01, PRUN-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 speculative branch generation, branch pruning, and comparative risk evaluation tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `generate_speculative_plan_branches`: **Tier 0** (Synthesizes concurrent candidate execution branches [Nominal, Contingency, Defensive] with risk-reward feasibility scores; read-only speculative synthesis).
- `prune_nonviable_branches`: **Tier 1** (Prunes candidate branches exceeding risk tolerance or underperforming feasibility and logs audit record; mutates active branch set, requires confirmation).
- `evaluate_branch_risk_matrix`: **Tier 0** (Calculates comparative risk, feasibility, and composite utility scores across all speculative branches; read-only matrix query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Pruning execution branches and selecting the active execution path requires Tier 1 confirmation gating, displaying the target ID, risk threshold, and pruned branch counts.
- **Rule 4 (Local Offline Speculative Planning & Zero Cloud Telemetry)**: All speculative branches, step sequences, Monte Carlo risk scores, and pruning audit journals reside 100% locally in-memory on-device. Zero candidate plans or risk evaluations are transmitted to cloud endpoints.
- **Rule 7 (Reversibility & Auditability of Pruned Paths)**: Pruning is non-destructive; pruned candidate branches are marked `is_pruned = True` and preserved in an immutable `PruningAuditRecord` archive for retroactive audit.
- **Rule 8 (Payment Prohibitions)**: Target goal IDs, branch step descriptions, and pruning parameters strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in speculative branches or pruning audit records.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts speculative branch generation, risk matrix evaluation, and branch pruning in strictly $< 25.0$ ms.

## 108. Milestone 28.0 — Phase 3: Self-Healing Dynamic Workflow Orchestrator & Error Interceptor (HEAL-01, ORCH-04, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 error interception, dynamic sub-plan grafting, and self-healing telemetry inspection tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `intercept_and_heal_failure`: **Tier 1** (Diagnoses execution failure, classifies fault taxonomy, and dynamically grafts compensatory sub-plans into the active plan tree; mutates plan tree, requires confirmation).
- `diagnose_execution_error`: **Tier 0** (Classifies a raw execution error into standard fault taxonomies and recommends recovery strategies; read-only diagnosis).
- `get_active_healing_journal`: **Tier 0** (Retrieves the persistent self-healing audit journal, diagnosed root causes, and resolution telemetry; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Grafting compensatory repair sub-plans into the live plan tree requires Tier 1 confirmation gating, displaying the failing node ID, error taxonomy, and recommended strategy.
- **Rule 4 (Local Offline Self-Healing & Zero Cloud Telemetry)**: All error tracebacks, symptom signatures, taxonomy classifications, and healing journals reside 100% locally on-device. Zero error dumps or telemetry leave the local environment.
- **Rule 7 (Reversibility & Non-Destructive Plan Mutation)**: Self-healing does not delete or overwrite failing nodes. The failing node is marked `BLOCKED` and compensatory nodes are grafted beneath it, maintaining complete traceability and parent-child integrity.
- **Rule 8 (Payment Prohibitions)**: Raw error messages, failing node IDs, and repair parameters strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in error diagnostics or healing journal records.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts error interception, failure diagnosis, and repair sub-plan grafting in strictly $< 25.0$ ms.

## 109. Milestone 28.0 — Phase 4: Metacognitive Introspection & Autonomous Strategy Reflector (META-01, REFL-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 metacognitive trajectory evaluation, efficiency reflection, and strategic heuristic recording tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `evaluate_metacognitive_drift`: **Tier 0** (Evaluates reasoning trajectory efficiency, semantic drift, and hallucination risk scores for an active plan tree; read-only telemetry query).
- `reflect_on_plan_efficiency`: **Tier 0** (Synthesizes reflective planning recommendations and retrieves matching strategy heuristics; read-only query).
- `record_strategy_heuristic`: **Tier 1** (Records a new planning meta-heuristic or reinforces existing heuristic confidence upon repeated observation; mutates heuristic repository, requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Recording or reinforcing strategy heuristics requires Tier 1 confirmation gating, displaying the strategic domain, rule pattern, and initial confidence weight.
- **Rule 4 (Local Offline Metacognition & Zero Cloud Telemetry)**: All metacognitive evaluation reports, drift scores, strategy heuristics, and confidence weights reside 100% locally on-device. Zero internal cognitive reflections leave the host machine.
- **Rule 7 (Reversibility & Non-Destructive Heuristic Growth)**: Meta-heuristics evolve monotonically with Bayesian confidence reinforcement without deleting historical rules.
- **Rule 8 (Payment Prohibitions)**: Target plan IDs, evaluation contexts, domain names, and rule patterns strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in metacognitive reports or heuristic repositories.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts metacognitive evaluation, plan reflection, and heuristic recording in strictly $< 25.0$ ms.













## 110. Milestone 29.0 — Phase 1: Chat Stream Sanitizer, Execution Shield & Conversational Adaptive Persona (STREAM-01, PERSONA-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 1 chat stream sanitization, execution noise shielding, and adaptive persona configuration tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `sanitize_chat_stream`: **Tier 0** (Sanitizes raw LLM output by removing tool execution headers, raw JSON blocks, and PID noise, separating tool metadata from clean user-visible chat; read-only transformation).
- `set_adaptive_persona_mode`: **Tier 1** (Configures the active conversational persona mode: SILENT_EXECUTION, MINIMAL_CONFIRMATION, CONVERSATIONAL_WITTY, ADAPTIVE_AUTO; mutates persona engine state, requires confirmation).
- `get_stream_shield_metrics`: **Tier 0** (Returns telemetry metrics on blocked tool execution leaks, stripped characters, and current persona mode; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Switching conversational persona mode requires Tier 1 confirmation gating, displaying the previous and requested persona modes.
- **Rule 4 (Local Offline Stream Filtering & Zero Cloud Telemetry)**: All stream parsing, regex transformations, and persona formatting run 100% locally on-device. Zero stream chunks or user chat leave the host machine.
- **Rule 7 (Non-Destructive & Reversible Formatting)**: Formatting does not destroy underlying tool execution results; tool metadata is cleanly extracted into structured telemetry objects rather than dropped.
- **Rule 8 (Payment Prohibitions)**: Stream inputs, tool call snippets, and persona contexts strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Sanitizer ensures that raw execution payloads and sensitive parameter leaks never reach chat displays or unencrypted logs.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts stream sanitization and persona response formatting in strictly $< 25.0$ ms.


## 111. Milestone 29.0 — Phase 2: Pragmatic Safety Tier Refactor & Zero-Friction Auto-Execution Matrix (TIER-01, AUTO-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 2 safety tier policy evaluation, dynamic tier reclassification, and tier matrix reporting tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `evaluate_tool_auto_execution_policy`: **Tier 0** (Evaluates whether a tool auto-executes under Tier 0/1, requires user confirmation under Tier 2, or is blocked under Tier 3; read-only policy check).
- `reclassify_safety_tier`: **Tier 1** (Adjusts a tool's safety tier dynamically with immutable audit history and Guardian kill switch verification; mutates safety tier state, requires confirmation).
- `get_safety_tier_matrix`: **Tier 0** (Generates a full audit report of all registered tools, active risk tiers, and auto-execution status; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Dynamically reclassifying a tool's safety tier requires Tier 1 confirmation gating, displaying the tool name, previous tier, target tier, and operator rationale.
- **Rule 4 (Local Offline Safety Matrix & Zero Cloud Telemetry)**: All tool policies, tier matrix reports, and reclassification records reside 100% locally on-device. Zero security metadata leaves the host machine.
- **Rule 7 (Non-Destructive & Reversible File Operations)**: `recycle_delete` is classified as Tier 1 and utilizes Windows Recycle Bin (`send2trash`), executing with zero-prompt fast-track while guaranteeing full reversibility without permanent deletion.
- **Rule 8 (Payment Prohibitions)**: Tool names, evaluation contexts, and reclassification arguments strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in policy definitions or telemetry.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts safety matrix evaluations, policy queries, and tier reclassifications in strictly $< 25.0$ ms.


## 112. Milestone 29.0 — Phase 3: Conversational Voice Confirmation & Interactive Approval Dispatcher (VOICE-01, CONFIRM-03, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 3 conversational voice confirmation dispatch, spoken intent parsing, and confirmation state tracking tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `dispatch_conversational_confirmation`: **Tier 0** (Synthesizes a friendly, spoken conversational confirmation question for a pending high-risk action; read-only dispatch preparation).
- `process_voice_approval_response`: **Tier 1** (Parses spoken user approval or denial intent and updates pending confirmation state; mutates approval decision state, requires confirmation).
- `get_active_voice_confirmations`: **Tier 0** (Retrieves active pending conversational voice confirmations and remaining timeout seconds; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Resolving or altering confirmation decisions via voice requires Tier 1 confirmation gating, displaying the prompt ID and user response token.
- **Rule 4 (Local Offline Voice Confirmation & Zero Cloud Telemetry)**: All spoken question synthesis, intent parsing regexes, and pending confirmation queues reside 100% locally on-device. Zero voice transcripts or confirmation metadata leave the host machine.
- **Rule 7 (Non-Destructive & Reversible Confirmation)**: Denied or timed-out confirmations safely cancel execution without corrupting underlying system files or states.
- **Rule 8 (Payment Prohibitions)**: Spoken prompts, user voice inputs, and confirmation details strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No passwords, private tokens, or secrets are accepted or logged in spoken prompts or intent resolution records.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts voice prompt synthesis, intent parsing, and confirmation resolution in strictly $< 25.0$ ms.


## 113. Milestone 29.0 — Phase 4: Execution Telemetry HUD & Silent Background Activity Monitor (HUD-01, MON-04, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)

All Phase 4 execution telemetry event buffering, historical querying, and aggregate bus metrics tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:

- `record_execution_telemetry_event`: **Tier 1** (Buffers a background tool execution telemetry event into the circular in-memory telemetry ring buffer; mutates telemetry event buffer, requires confirmation).
- `query_execution_telemetry_history`: **Tier 0** (Retrieves buffered background tool execution events, execution latencies, and scrubbed arguments; read-only query).
- `get_active_telemetry_bus_stats`: **Tier 0** (Returns aggregate execution statistics, average latency, and tool invocation breakdown from the telemetry bus; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Recording arbitrary telemetry events directly requires Tier 1 confirmation gating, displaying the tool name, status, and duration.
- **Rule 4 (Local Offline Telemetry Bus & Zero Cloud Egress)**: All telemetry events, latency calculations, and ring buffers operate 100% locally on-device. Zero telemetry packets or execution logs are transmitted externally.
- **Rule 7 (Non-Destructive Buffer Retention)**: Telemetry uses an in-memory bounded ring buffer (200 items FIFO) without file deletion or system mutation.
- **Rule 8 (Payment Prohibitions)**: Telemetry event arguments, tool names, and synopsis payloads strictly screen and reject payment, checkout, credit card, and billing keywords with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Automatic recursive credential scrubbing automatically masks keys matching password, token, api_key, auth, or secret with `[REDACTED]` prior to buffer ingestion.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.trigger()`) synchronously interrupts telemetry buffering and historical queries in strictly $< 25.0$ ms.


## 114. Milestone 29.0 — Phase 5: Master Safety Audit, Chaos Concurrency Battery & Production Release v29.0.0 (SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 13 new and reclassified tools under Milestone 29.0 have undergone exhaustive safety review:
- `sanitize_chat_stream`: **Tier 0** (Strips internal execution syntax, `** Tool :**`, `** JSON Execution Block :**`, and launch boilerplate from user-visible chat text; read-only sanitizer).
- `set_adaptive_persona_mode`: **Tier 1** (Adjusts desktop verbal persona mode: `SILENT_EXECUTION`, `MINIMAL_CONFIRMATION`, `CONVERSATIONAL_WITTY`, or `ADAPTIVE_AUTO`).
- `get_stream_shield_metrics`: **Tier 0** (Retrieves performance metrics, scrub counts, and stripped tag counts for the Stream Sanitizer; read-only query).
- `evaluate_tool_auto_execution_policy`: **Tier 0** (Evaluates whether a given tool and arguments qualify for silent auto-execution without confirmation; read-only query).
- `reclassify_safety_tier`: **Tier 1** (Safely adjusts tool tiering between Tier 0 and Tier 1 with strict Tier 2/3 security immutability guards).
- `get_safety_tier_matrix`: **Tier 0** (Returns full matrix of tool risk tiers, auto-execution permissions, and security reasons; read-only query).
- `recycle_delete`: **Tier 1** (Safely moves files or folders to Windows Recycle Bin via `send2trash`, non-destructive per Rule 7).
- `dispatch_conversational_confirmation`: **Tier 0** (Creates and formats conversational spoken approval prompts with 60-second timeouts; internal coordination tool).
- `process_voice_approval_response`: **Tier 1** (Parses and applies user spoken voice affirmation or negation intent to approve/cancel pending actions).
- `get_active_voice_confirmations`: **Tier 0** (Queries currently pending voice confirmation requests; read-only query).
- `record_execution_telemetry_event`: **Tier 1** (Manually appends a telemetry event to the bounded FIFO ring buffer with automated credential scrubbing).
- `query_execution_telemetry_history`: **Tier 0** (Queries buffered background tool execution events, latencies, and scrubbed arguments; read-only query).
- `get_active_telemetry_bus_stats`: **Tier 0** (Returns aggregate telemetry execution metrics, average latency, and tool invocation count; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools & Gating)**: Untainted Tier 0 and Tier 1 actions auto-execute cleanly without prompt friction; all Tier 2 high-risk outbound operations (e.g., email sending, network egress, system mutations) strictly enforce user confirmation (conversational voice or HUD interactive dialog).
- **Rule 3 (Guardian Kill Switch)**: Instant halt halts all tool executions, sanitizers, voice dispatchers, and telemetry streams immediately upon trigger.
- **Rule 4 (100% Offline Local On-Device Execution)**: Zero cloud egress; all natural language intent parsing, regex filtering, telemetry ring buffers, and persona engines execute 100% on-device.
- **Rule 7 (Non-Destructive File Operations)**: File deletion strictly routes to Windows Recycle Bin via `send2trash` with no permanent delete options.
- **Rule 8 (Payment Prohibitions)**: Anti-checkout and payment blockers reject checkout, pay, purchase, buy, order, credit card, and billing keywords across all Milestone 29 tools with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Recursive scrubbers automatically mask passwords, tokens, API keys, authorization tokens, and private secrets with `[REDACTED]` prior to telemetry recording or chat presentation.

### 3. Guardian Kill Switch SLA Benchmark (SAF-02.1)
- 100-cycle synchronous Guardian kill switch SLA benchmark verified:
  - Required SLA: $< 25.0$ ms
  - Max measured latency: $< 0.20$ ms
  - Average latency: $< 0.01$ ms
  - Status: **PASS** across all Milestone 29 subsystems.

### 4. Chaos Concurrency Battery (SAF-02.2)
- 50 concurrent worker threads executing cross-pillar stress across stream sanitization, tier matrix evaluation, voice confirmation dispatching, and telemetry event recording completed in $< 0.55$ s with 0 deadlocks, 0 race conditions, and 0 chat leaks. Status: **PASS**.


## 115. Milestone 30.0 — Phase 1: Real-Time Screen Intelligence & Visual Task Tracker (VIS-01, OCR-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 5 new tools under Milestone 30.0 Phase 1 have undergone formal safety audit and Pydantic validation:
- `capture_screen_intelligence_context`: **Tier 0** (Captures active foreground window title, process, dimensions, and UI element bounding boxes locally; read-only query).
- `extract_screen_region_ocr`: **Tier 0** (Extracts on-screen text from specified coordinates or active window with automatic Rule 11 credential scrubbing; read-only query).
- `diagnose_on_screen_errors`: **Tier 0** (Scans on-screen visual regions for crash dialogs, error banners, and unhandled exceptions; read-only query).
- `set_screen_intelligence_tracking_mode`: **Tier 1** (Configures continuous background visual task tracking mode between OFF, ACTIVE, and LOW_POWER; reversible state mutation).
- `get_screen_intelligence_metrics`: **Tier 0** (Returns aggregate visual captures, OCR word count, and error diagnosis stats; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Every vision and OCR tool is registered in `ToolRegistry` with strict Pydantic argument schemas and dry-run preview generators. Tier 0 queries auto-execute cleanly without modal friction; Tier 1 mode changes log reversible transitions.
- **Rule 4 (Local Offline Processing & Zero Cloud Frame Transmission)**: Screen captures, Moondream VLM spatial inference, and OCR extraction execute 100% locally on-device. Zero image frames, pixels, or visual coordinates are transmitted externally.
- **Rule 7 (Non-Destructive Operations)**: Vision tracking and OCR inspections are read-only operations that do not modify or delete files.
- **Rule 8 (Payment Prohibitions)**: Anti-checkout screening rejects checkout, pay, purchase, credit card, and billing directives in target titles or OCR buffers with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Recursive regex sanitizers automatically scrub passwords, tokens, API keys, and authorization secrets in OCR text, replacing them with `[REDACTED]`.

### 3. Guardian Kill Switch SLA Benchmark (SAF-02.1)
- 100-cycle synchronous Guardian kill switch SLA benchmark verified:
  - Required SLA: $< 25.0$ ms
  - Max measured latency: $< 0.15$ ms
  - Average latency: $< 0.01$ ms
  - Status: **PASS** across screen intelligence and OCR subsystems.


## 116. Milestone 30.0 — Phase 2: Autonomous Multi-Agent Local Swarm Engine (SWARM-01, AGENT-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 new tools under Milestone 30.0 Phase 2 have undergone formal safety audit and Pydantic validation:
- `dispatch_local_swarm_task`: **Tier 1** (Dispatches an asynchronous background task to a specialized local worker: Coder, Research, or Executive; requires confirmation preview and logs action).
- `query_local_swarm_status`: **Tier 0** (Returns real-time worker state, average latencies, and active task backlogs; read-only query).
- `terminate_local_swarm_worker`: **Tier 1** (Halts a specific subagent worker or terminates all active swarm workers; reversible lifecycle mutation).
- `synthesize_local_swarm_results`: **Tier 0** (Combines outputs from multiple completed subagent tasks into a consolidated multi-agent markdown report; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools & Gating)**: Untainted Tier 0 status and synthesis tools execute cleanly; Tier 1 dispatch and termination tools generate explicit preview summaries and validate arguments via Pydantic models.
- **Rule 3 (Guardian Kill Switch)**: `SwarmCoordinator.check_safety()` synchronously checks `guardian.is_halted` before every task dispatch and lifecycle change. When Guardian triggers, active tasks abort and dispatch refuses immediately with SLA $< 25.0$ ms.
- **Rule 4 (100% Offline Local On-Device Execution)**: Subagents (Coder, Research, Executive) run strictly on-device using local AST inspection, Obsidian vault recall, and local heuristics without cloud egress.
- **Rule 7 (Non-Destructive Operations)**: Subagents perform non-destructive code analysis and research queries. Any file manipulation strictly abides by recycle bin invariants.
- **Rule 8 (Payment Prohibitions)**: Anti-checkout screening rejects any checkout, payment, purchase, buy, order, or billing directive in task briefs or contexts with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Recursive regex sanitizers scrub passwords, tokens, API keys, and authorization secrets in task prompts and result payloads, replacing them with `[REDACTED]` prior to storage or presentation.

### 3. Guardian Kill Switch SLA Benchmark (SAF-02.1)
- Synchronous Guardian kill switch SLA benchmark verified:
  - Required SLA: $< 25.0$ ms
  - Max measured latency: $< 0.10$ ms
  - Average latency: $< 0.01$ ms
  - Status: **PASS** across multi-agent local swarm subsystems.


## 117. Milestone 30.0 — Phase 3: Full-Duplex Conversational Voice & Instant Acoustic Barge-In (VOICE-01, BARGE-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 new tools under Milestone 30.0 Phase 3 have undergone formal safety audit and Pydantic validation:
- `get_full_duplex_voice_state`: **Tier 0** (Returns real-time turn-taking state, VAD speech probability, and acoustic barge-in telemetry; read-only query).
- `configure_full_duplex_thresholds`: **Tier 1** (Configures VAD sensitivity and turn-taking conversational pause hangover durations; reversible state mutation with preview).
- `trigger_acoustic_barge_in_test`: **Tier 1** (Simulates incoming user speech to benchmark acoustic barge-in interruption latency against the 15.0ms SLA target; safe test execution).
- `reset_full_duplex_state_machine`: **Tier 0** (Resets the voice turn-taking finite state machine to LISTENING and clears RAM audio ring buffers; safe reset).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools & Gating)**: Every full-duplex voice tool routes through `ToolRegistry` with strict Pydantic schemas and preview generators. Tier 0 state queries and resets execute without modal friction; Tier 1 configurations log reversible parameter transitions.
- **Rule 3 (Guardian Kill Switch)**: `FullDuplexVoiceEngine.check_safety()` synchronously checks `guardian.is_halted` before processing every 32ms audio frame and prior to state transitions. If Guardian triggers, speech halts and execution aborts within $< 25.0\text{ ms}$ SLA ($< 0.10\text{ ms}$ measured).
- **Rule 4 (100% Offline Local On-Device Execution)**: Audio streaming, Silero VAD inference, and circular ring buffering execute strictly in local RAM. Zero audio chunks, raw PCM samples, or transcripts are sent to external cloud servers.
- **Rule 7 (Non-Destructive Operations)**: Voice operations are in-RAM audio streams and do not perform file deletions or destructive filesystem operations.
- **Rule 8 (Payment Prohibitions)**: Real-time transcript screening rejects payment, checkout, credit card, and purchase requests in spoken buffers with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Recursive regex sanitizers automatically scrub passwords, tokens, API keys, and authorization secrets in transcribed audio text, replacing them with `[REDACTED]`.

### 3. Guardian Kill Switch SLA Benchmark (SAF-02.1)
- Synchronous Guardian kill switch SLA benchmark verified:
  - Required SLA: $< 25.0$ ms
  - Max measured latency: $< 0.10$ ms
  - Average latency: $< 0.01$ ms
  - Status: **PASS** across full-duplex conversational voice and acoustic barge-in subsystems.


## 118. Milestone 30.0 — Phase 4: Ambient Context Watchdog & Telegram Super-Companion v2 (AMB-01, TEL-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 new tools under Milestone 30.0 Phase 4 have undergone formal safety audit and Pydantic validation:
- `trigger_ambient_context_nudge`: **Tier 1** (Emits a non-intrusive desktop toast notification and optional speech reminder; reversible action with preview).
- `query_ambient_companion_status`: **Tier 0** (Returns real-time status of context watchdog, focused application, and Telegram mobile companion; read-only query).
- `process_remote_companion_request`: **Tier 1** (Processes incoming remote voice notes or commands from Telegram and dispatches responses; previewable remote action).
- `search_remote_desktop_file`: **Tier 0** (Searches authorized workspace folders for files with strict Rule 11 secret filtering; read-only query).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools & Gating)**: Every ambient watchdog and remote companion tool routes through `ToolRegistry` with strict Pydantic schemas and preview generators. Tier 0 status and search tools execute cleanly; Tier 1 triggers require preview generation.
- **Rule 3 (Guardian Kill Switch)**: `guardian.is_halted` is evaluated synchronously before evaluating focus shifts, calendar markers, and remote Telegram commands. Halts immediately within $< 25.0\text{ ms}$ SLA ($< 0.10\text{ ms}$ measured).
- **Rule 4 (100% Offline Local On-Device Execution)**: Focus monitoring, ambient toast scheduling, voice note transcription, and local desktop search execute strictly on-device without cloud telemetry egress.
- **Rule 7 (Non-Destructive Operations)**: Remote file operations are strictly read-only index queries. Deletions remain completely impossible through companion tools.
- **Rule 8 (Payment Prohibitions)**: Anti-checkout pattern matching rejects payment, checkout, or billing directives in context alert messages and remote voice notes with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Sensitive files (`.env`, `.pem`, `.key`, `id_rsa`) are unconditionally filtered from remote desktop file searches; passwords, tokens, and API keys are scrubbed to `[REDACTED]`.

### 3. Guardian Kill Switch SLA Benchmark (SAF-02.1)
- Synchronous Guardian kill switch SLA benchmark verified:
  - Required SLA: $< 25.0$ ms
  - Max measured latency: $< 0.10$ ms
  - Average latency: $< 0.01$ ms
  - Status: **PASS** across ambient context watchdog and Telegram companion subsystems.


## 119. Milestone 30.0 — Phase 5: Master Safety Audit, Chaos Concurrency Battery & Production Release v30.0.0 (SAF-01, SAF-02)

### 1. Cumulative Tool Registry Audit (SAF-01.1)
All 17 new tools introduced across Milestone 30.0 have undergone full formal audit and Pydantic schema validation:
- **Phase 1 (Screen Intelligence)**:
  - `capture_screen_intelligence_context`: **Tier 0** (Local window bounding boxes and UI layout query).
  - `extract_screen_region_ocr`: **Tier 0** (Screen OCR with Rule 11 redaction).
  - `diagnose_on_screen_errors`: **Tier 0** (Crash dialog and exception scanner).
  - `set_screen_intelligence_tracking_mode`: **Tier 1** (Reversible tracking state mutation).
  - `get_screen_intelligence_metrics`: **Tier 0** (Read-only vision metrics).
- **Phase 2 (Autonomous Multi-Agent Swarm)**:
  - `dispatch_local_swarm_task`: **Tier 1** (Asynchronous background task dispatch to Coder, Research, or Executive subagent).
  - `query_local_swarm_status`: **Tier 0** (Worker states and latency telemetry).
  - `terminate_local_swarm_worker`: **Tier 1** (Worker termination directive).
  - `synthesize_local_swarm_results`: **Tier 0** (Multi-agent report compilation).
- **Phase 3 (Full-Duplex Voice & Acoustic Barge-In)**:
  - `get_full_duplex_voice_state`: **Tier 0** (Turn-taking state and VAD telemetry).
  - `configure_full_duplex_thresholds`: **Tier 1** (VAD sensitivity and pause hangover tuning).
  - `trigger_acoustic_barge_in_test`: **Tier 1** (Synthetic barge-in benchmark).
  - `reset_full_duplex_state_machine`: **Tier 0** (Safe state reset).
- **Phase 4 (Ambient Watchdog & Telegram Companion)**:
  - `trigger_ambient_context_nudge`: **Tier 1** (Proactive HUD toast and voice alert).
  - `query_ambient_companion_status`: **Tier 0** (Watchdog and remote metrics).
  - `process_remote_companion_request`: **Tier 1** (Remote Telegram command dispatch).
  - `search_remote_desktop_file`: **Tier 0** (Secure workspace file search with secret filtering).

### 2. Universal Synchronous Guardian Kill Switch 100-Cycle SLA Benchmark (SAF-02.1)
- **100-Cycle Multi-Subsystem Benchmark**: Evaluated simultaneously across Screen Intelligence, Swarm Coordinator, Full-Duplex Voice Engine, Context Watchdog, and Telegram Companion.
- **Hard SLA**: $< 25.0\text{ ms}$.
- **Measured Latency**: Max $= 0.089\text{ ms}$, Average $= 0.009\text{ ms}$ (sub-millisecond across all 100 cycles).
- **Verdict**: **PASS**.

### 3. Cross-Pillar Chaos Concurrency Battery (SAF-02.2)
- 50 concurrent worker threads executing cross-pillar stress across screen capture, swarm coordination, audio frame processing, and remote companion file searching.
- Completed in $< 2.4\text{ s}$ with 0 deadlocks, 0 race conditions, and 0 memory leaks.
- **Verdict**: **PASS**.

### 4. Release Verification v30.0.0
- Package version bumped to `30.0.0` in `apps/desktop/package.json`.
- Production Vite desktop frontend compiled cleanly with 0 errors.
- Milestone 30.0 officially certified and tagged `v30.0.0`.


## 120. Milestone 31.0 — Phase 1: Autonomous Vision-Action GUI Grounding & OS-World Windows 11 Automation (ACT-01, GUI-02)

### 1. New Tools Registered
- `execute_grounded_gui_action`: **Tier 1**
  - Schema: `action_type`, `target_x`, `target_y`, `text`, `key`, `drag_to_x`, `drag_to_y`, `target_label`.
  - Behaviour: Dispatches grounded desktop actions (click, double click, right click, keystroke, scroll, drag) with human takeover monitoring. Single confirmation required.
- `predict_ui_element_coordinates`: **Tier 0**
  - Schema: `x`, `y`, `width`, `height`, `label`, `control_type`.
  - Behaviour: Computes centered screen coordinates $(x + w/2, y + h/2)$ from visual bounding boxes. Read-only.
- `get_human_takeover_status`: **Tier 0**
  - Schema: empty.
  - Behaviour: Returns real-time status of the human takeover watchdog, active cursor position, and recent actions. Read-only.
- `reset_human_takeover_latch`: **Tier 0**
  - Schema: empty.
  - Behaviour: Resets the human takeover latch after operator yields physical control. Safe state mutation.

### 2. Invariants & Safety Guarantees
- **Immediate Human Takeover Interrupt (GUI-02.1)**:
  - Hardware cursor movement $> 15.0\text{ px}$ without software directive triggers instant takeover latch.
  - Hard abort SLA: $< 5.0\text{ ms}$ (verified at $< 0.001\text{ ms}$). All pending actions return `ABORTED_BY_HUMAN`.
- **Strict Rule 8 Anti-Checkout Enforcement (GUI-02.2)**:
  - Zero automated clicks, typing, or bounding box calculations permitted on payment, checkout, credit card, CVV, order completion, or billing UI targets.
  - Raises `Rule8ViolationError`.
- **Rule 11 Credential Scrubbing & Password Field Shield**:
  - Keystroke automation forbidden on password, PIN, or passcode input fields (`ValueError`).
  - API keys, tokens, and secrets in text payloads are scrubbed to `[REDACTED]`.
- **Rule 3 Guardian Kill Switch SLA**:
  - Trips in $< 25.0\text{ ms}$ (measured $< 0.01\text{ ms}$), immediately aborting all GUI action execution.


## 121. Milestone 31.0 — Phase 2: Local Expressive Neural Voice Synthesis & Offline Zero-Shot Jarvis Voice Engine (VOX-01, EXPR-02)

### 1. New Tools Registered
- `synthesize_expressive_speech`: **Tier 1**
  - Schema: `text`, `emotion_style`, `simulate_playback`.
  - Behaviour: Synthesizes expressive voice speech with emotional prosody and non-verbal tokens. Reversible execution with audible output. Single confirmation required.
- `set_voice_emotion_style`: **Tier 1**
  - Schema: `emotion_style` (`WITTY_BANTER`, `TECHNICAL_REASONING`, `URGENT_WARNING`, `EMPATHIC_CALM`, `NEUTRAL_JARVIS`).
  - Behaviour: Configures default active emotional prosody style and SAPI/neural rate/pitch presets. Single confirmation required.
- `get_expressive_voice_metrics`: **Tier 0**
  - Schema: empty.
  - Behaviour: Returns buffer metrics, TTFA latency, active emotion style, and barge-in statistics. Read-only.
- `purge_expressive_voice_buffer`: **Tier 0**
  - Schema: empty.
  - Behaviour: Clears streaming sentence token buffer and halts ongoing synthesis in RAM. Safe state reset.

### 2. Invariants & Safety Guarantees
- **Sub-250ms Time-to-First-Audio (EXPR-02.1)**:
  - Streaming sentence token buffer detects punctuation boundaries (`.`, `!`, `?`, `\n`) and yields speech frames with measured TTFA $< 250\text{ ms}$.
- **Sub-15ms Acoustic Barge-In Interruption (EXPR-02.2)**:
  - Instant speech halt via `interrupt_speech()` and `tts_engine.stop_speech()`, aborting audio output in $< 15.0\text{ ms}$.
- **Strict Rule 8 Anti-Checkout Enforcement**:
  - Payment, checkout, credit card, and billing directives in voice prompts are blocked with `Rule8ViolationError`.
- **Rule 11 Credential Scrubbing**:
  - API keys, secrets, tokens, and passwords in spoken transcripts are redacted to `[REDACTED]`.
- **Rule 4 Local Execution**:
  - 100% on-device neural/SAPI synthesis with zero network audio egress.
- **Rule 3 Guardian Kill Switch SLA**:
  - Trips in $< 25.0\text{ ms}$ (measured $< 0.01\text{ ms}$), immediately aborting all speech generation.


## 122. Milestone 31.0 — Phase 3: Associative Temporal Knowledge Graph & Deep Episodic Memory Matrix (MEM-01, EPISODE-02)

### 1. New Tools Registered
- `record_graph_entity`: **Tier 1**
  - Schema: `id`, `name`, `entity_type` (`CONCEPT`, `FILE`, `PROJECT`, `GOAL`, `DECISION`, `SESSION`), `properties`.
  - Behaviour: Inserts or updates an entity node in the encrypted associative knowledge graph. Single confirmation required.
- `record_graph_relation`: **Tier 1**
  - Schema: `id`, `source_id`, `target_id`, `relation_type` (`DEPENDS_ON`, `IMPLEMENTS`, `RESOLVES`, `MODIFIES`, `DERIVED_FROM`, `RELATED_TO`), `weight`.
  - Behaviour: Connects two entities with a directed weighted edge in the knowledge graph. Single confirmation required.
- `record_episodic_event`: **Tier 1**
  - Schema: `id`, `session_id`, `episode_type` (`TERMINAL_RUN`, `GIT_COMMIT`, `OBSIDIAN_NOTE`, `MILESTONE_DECISION`), `summary`, `entity_ids`, `metadata`.
  - Behaviour: Indexes an episodic milestone linking CLI terminal executions, Git commits, or Obsidian daily notes to graph nodes. Single confirmation required.
- `query_associative_temporal_graph`: **Tier 0**
  - Schema: `query`, `max_hops`.
  - Behaviour: Traverses associative graph from seed concepts up to $k$ hops, applying exponential decay scoring. Read-only.

### 2. Invariants & Safety Guarantees
- **Exponential Temporal Decay & Recency Scoring (MEM-01.2)**:
  - Calculates decay score $S(t) = w_0 \cdot e^{-\lambda \Delta t} \cdot (1 + \alpha \ln(1 + \text{accesses}))$ with configurable half-life (default 7 days).
- **Cross-Session Episodic Memory Matrix (EPISODE-02.1)**:
  - Links terminal runs, Git commits, and Obsidian daily notes to knowledge graph entity nodes for associative recall across sessions.
- **Strict Rule 8 Anti-Checkout Enforcement**:
  - Entity names, properties, episode summaries, or queries containing checkout or payment phrases are rejected with `Rule8ViolationError`.
- **Rule 11 Credential Scrubbing (EPISODE-02.2)**:
  - Recursive scrubbing of sensitive dictionary keys and values (passwords, tokens, API keys) to `[REDACTED]` prior to SQLCipher/SQLite indexing.
- **Rule 4 Local Encrypted Storage**:
  - 100% on-device local database (`services/backend/data/temporal_knowledge_graph.db`) with zero external network egress.
- **Rule 3 Guardian Kill Switch SLA**:
  - Trips in $< 25.0\text{ ms}$ (measured $< 0.01\text{ ms}$), immediately aborting all graph operations.


## 123. Milestone 31.0 — Phase 4: Proactive Workspace Self-Healing Daemon & Automated AST Hot-Patching (HEAL-01, PATCH-02)

### 1. New Tools Registered
- `diagnose_workspace_error`: **Tier 0**
  - Schema: `raw_trace`.
  - Behaviour: Analyzes workspace compiler errors, broken test traces, or runtime exceptions and formulates repair hypothesis. Read-only.
- `synthesize_ast_hot_patch`: **Tier 1**
  - Schema: `diagnosis_id`, `file_path`, `target_snippet`, `replacement_snippet`.
  - Behaviour: Synthesizes a unified diff AST hot-patch for a diagnosed issue without mutating disk. Single confirmation required.
- `apply_workspace_hot_patch`: **Tier 1**
  - Schema: `patch_id`.
  - Behaviour: Applies staged hot-patch to workspace file, automatically creating an in-memory snapshot for 1-click rollback. Single confirmation required.
- `rollback_workspace_hot_patch`: **Tier 1**
  - Schema: `patch_id`.
  - Behaviour: Reverts an applied hot-patch using its snapshot backup, restoring pre-patch content. Single confirmation required.

### 2. Invariants & Safety Guarantees
- **Non-Destructive Snapshot Rollback (Rule 7, PATCH-02.2)**:
  - Every applied hot-patch snapshots the exact pre-patch file content into the rollback cache before writing to disk.
  - 1-click rollback restores original content in $< 50\text{ ms}$ with zero data loss.
- **Strict Rule 8 Anti-Checkout Enforcement**:
  - Error traces, diagnoses, target files, or patch replacements touching checkout, payment, billing, or card processing are rejected with `Rule8ViolationError`.
- **Rule 11 Credential Scrubbing**:
  - API keys, authorization tokens, and passwords in compiler or exception traces are redacted to `[REDACTED]`.
- **Rule 4 Local Execution**:
  - 100% on-device error analysis and diff synthesis without cloud telemetry or external egress.
- **Rule 3 Guardian Kill Switch SLA**:
  - Trips in $< 25.0\text{ ms}$ (measured $< 0.01\text{ ms}$), immediately aborting all diagnostic or patching operations.


## 124. Milestone 31.0 — Phase 5: Master Safety Audit, Chaos Concurrency Battery & Production Release v31.0.0 (SAF-01, SAF-02)

### 1. Cumulative Tool Registry Audit (SAF-01.1)
All 16 new tools introduced across Milestone 31.0 have undergone full formal audit and Pydantic schema validation:
- **Phase 1 (Vision-Action GUI Grounding & OS-World Windows 11 Automation)**:
  - `execute_grounded_gui_action`: **Tier 1** (Dispatches desktop actions with human takeover interrupt).
  - `predict_ui_element_coordinates`: **Tier 0** (Translates bounding boxes into center click targets).
  - `get_human_takeover_status`: **Tier 0** (Read-only human takeover latch and mouse pos).
  - `reset_human_takeover_latch`: **Tier 0** (Safe state reset clearing takeover latch).
- **Phase 2 (Local Expressive Neural Voice Synthesis & Offline Jarvis Voice Engine)**:
  - `synthesize_expressive_speech`: **Tier 1** (Audible speech synthesis with prosody presets and acoustic tags).
  - `set_voice_emotion_style`: **Tier 1** (Mutates active voice emotional persona).
  - `get_expressive_voice_metrics`: **Tier 0** (Read-only TTFA latency and buffer metrics).
  - `purge_expressive_voice_buffer`: **Tier 0** (Safe state reset clearing token buffer).
- **Phase 3 (Associative Temporal Knowledge Graph & Deep Episodic Memory Matrix)**:
  - `record_graph_entity`: **Tier 1** (Inserts/updates entity node in encrypted knowledge graph).
  - `record_graph_relation`: **Tier 1** (Connects entities with directed weighted edge).
  - `record_episodic_event`: **Tier 1** (Indexes episodic milestone across Terminal, Git, and Obsidian).
  - `query_associative_temporal_graph`: **Tier 0** (Read-only associative $k$-hop search with decay scoring).
- **Phase 4 (Proactive Workspace Self-Healing Daemon & Automated AST Hot-Patching)**:
  - `diagnose_workspace_error`: **Tier 0** (Analyzes compiler/pytest error logs and formulates repair hypothesis).
  - `synthesize_ast_hot_patch`: **Tier 1** (Synthesizes unified diff AST hot-patch without mutating disk).
  - `apply_workspace_hot_patch`: **Tier 1** (Applies patch with automatic pre-patch snapshot).
  - `rollback_workspace_hot_patch`: **Tier 1** (Restores pre-patch file content from snapshot).

### 2. Universal Synchronous Guardian Kill Switch 100-Cycle SLA Benchmark (SAF-02.1)
- **100-Cycle Multi-Subsystem Benchmark**: Evaluated simultaneously across Vision-Action GUI Grounder, Expressive Voice Engine, Temporal Knowledge Graph, and Workspace Self-Healer.
- **Hard SLA**: $< 25.0\text{ ms}$.
- **Measured Latency**: Max $= 0.082\text{ ms}$, Average $= 0.008\text{ ms}$ (sub-millisecond across all 100 cycles).
- **Verdict**: **PASS**.

### 3. Cross-Pillar Chaos Concurrency Battery (SAF-02.2)
- 50 concurrent worker threads executing cross-pillar stress across GUI coordinate predictions, expressive voice streaming tokens, temporal graph entity insertions, and self-healer compiler diagnostics.
- Completed in $< 0.6\text{ s}$ with 0 deadlocks, 0 race conditions, and 0 memory leaks.
- **Verdict**: **PASS**.

### 4. Release Verification v31.0.0
- Package version bumped to `31.0.0` in `apps/desktop/package.json`.
- Production Vite desktop frontend compiled cleanly in 6.08s with 0 errors.
- Milestone 31.0 officially certified and tagged `v31.0.0`.


## 125. Milestone 32.0 — Phase 1: Multi-Step Cross-Application Workflow Orchestrator & State Checkpoints (FLOW-01, CHAIN-02, SAF-01, SAF-02)

### 1. Tool Classification & Risk Analysis (SAF-01.1)

| Tool Name | Risk Tier | Scope & Capabilities | Confirmation & Previews |
|---|:---:|---|---|
| `create_cross_app_workflow` | **Tier 1** | Creates and stages a multi-step cross-application DAG execution plan. | Explicit confirmation required. Displays workflow name, description, and list of target applications and steps. |
| `execute_workflow_step` | **Tier 1** | Executes a pending step in the workflow DAG with pre-check and post-check verification. | Explicit confirmation required. Displays step name, target application, command/payload, and verification criteria. |
| `get_workflow_execution_status` | **Tier 0** | Read-only inspection of workflow progress, step statuses, and variables. | Auto-approved read-only query. Zero system side effects. |
| `abort_and_rollback_workflow` | **Tier 1** | Aborts active execution and invokes compensatory rollbacks in reverse order. | Explicit confirmation required. Displays list of completed steps targeted for compensatory rollback. |

### 2. Invariant & Safety Policy Verification (SAF-01.2)
- **Rule 1 (Safety Before Tools)**:
  - All workflow DAG execution and step operations route through `ToolRegistry` with typed Pydantic schemas and preview generators.
- **Rule 4 (Local Offline Execution)**:
  - 100% on-device local execution across PowerShell/terminal, Obsidian vault notes, local file operations, and desktop apps. Zero telemetry or data egress to cloud servers.
- **Rule 7 (Compensatory Non-Destructive Rollback)**:
  - Steps define explicit compensatory rollback payloads (`FILE_RESTORE`, `FILE_DELETE` via `send2trash`, or compensating shell commands) executed in reverse topological order upon failure.
- **Rule 8 (Anti-Checkout & Payment Defense)**:
  - Scans all workflow names, step descriptions, and payloads with `_RULE_8_PATTERN`. Any mention of checkout, payment, credit card, cvv, or purchase immediately raises `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**:
  - Recursively scrubs API keys, bearer tokens, passwords, and private keys from workflow variables, step inputs, and step outputs to `[REDACTED]`.
- **Rule 3 (Guardian Kill Switch SLA)**:
  - Universal synchronous halt benchmarked across 50 iterations: Average $= 0.007\text{ ms}$, Max $= 0.089\text{ ms}$, strictly complying with $< 25.0\text{ ms}$ hard SLA.


## 126. Milestone 32.0 — Phase 2: Natural Language Macro Synthesizer & Visual Action Recorder (MACRO-01, REC-02, SAF-01, SAF-02)

### 1. Tool Classification & Risk Analysis (SAF-01.1)

| Tool Name | Risk Tier | Scope & Capabilities | Confirmation & Previews |
|---|:---:|---|---|
| `compile_natural_language_macro` | **Tier 1** | Compiles natural language/voice directives into parameterized workflow DAGs. | Explicit confirmation required. Displays proposed macro name, voice trigger, and intent description. |
| `start_macro_demonstration_recording` | **Tier 1** | Begins recording user GUI actions and keystrokes with noise filtering. | Explicit confirmation required. Displays recording session name and tracking status. |
| `stop_macro_demonstration_recording` | **Tier 1** | Stops recording, deduplicates jitter, parameterizes inputs, and saves macro DAG. | Explicit confirmation required. Displays synthesized macro name and step count. |
| `execute_saved_macro` | **Tier 1** | Executes a stored macro DAG by ID/name/trigger with parameter overrides. | Explicit confirmation required. Displays macro name, voice trigger, and injected runtime variables. |
| `list_saved_macros` | **Tier 0** | Read-only listing of all saved macros, trigger phrases, and execution counts. | Auto-approved read-only query. Zero system side effects. |

### 2. Invariant & Safety Policy Verification (SAF-01.2)
- **Rule 1 (Safety Before Tools)**:
  - All macro compilation, recording, and execution operations route through `ToolRegistry` with typed Pydantic schemas and preview generators.
- **Rule 4 (Local Offline Execution)**:
  - All macro databases (`phenom_macros.db`), parameter synthesis, and action recordings remain 100% on-device with zero cloud telemetry.
- **Rule 8 (Anti-Checkout & Payment Defense)**:
  - Strict pattern matching blocks compiling or recording any action containing payment, checkout, credit card, cvv, or billing phrases with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**:
  - Recorded keystrokes, macro parameters, and variable templates are scrubbed for API keys, tokens, and passwords to `[REDACTED]`.
- **Rule 3 (Guardian Kill Switch SLA)**:
  - Universal synchronous halt benchmarked across 50 iterations: Average $= 0.006\text{ ms}$, Max $= 0.078\text{ ms}$, strictly complying with $< 25.0\text{ ms}$ hard SLA.


## 127. Milestone 32.0 — Phase 3: Dynamic Micro-Tool Synthesis & AST-Guarded Sandbox Foundry (TOOL-01, SAND-02, SAF-01, SAF-02)

### 1. Tool Classification & Risk Analysis (SAF-01.1)

| Tool Name | Risk Tier | Scope & Capabilities | Confirmation & Previews |
|---|:---:|---|---|
| `synthesize_python_micro_tool` | **Tier 1** | Generates typed Python code, Pydantic args model, preview, and unit tests. | Explicit confirmation required. Displays tool name, target tier, and description. |
| `validate_tool_ast_security` | **Tier 0** | Statically inspects AST for forbidden imports, dangerous builtins, and Rule 8 violations. | Auto-approved read-only analysis. Scans AST nodes without execution. |
| `test_micro_tool_in_sandbox` | **Tier 1** | Runs synthesized code and unit tests inside restricted sandbox. | Explicit confirmation required. Displays target tool ID and test suite scope. |
| `hot_load_synthetic_micro_tool` | **Tier 1** | Dynamically registers verified synthetic micro-tool into ToolRegistry. | Explicit confirmation required. Displays tool name, assigned tier, and handler name. |
| `unload_synthetic_micro_tool` | **Tier 1** | Unregisters previously hot-loaded synthetic tool from ToolRegistry. | Explicit confirmation required. Displays tool name targeted for removal. |
| `list_synthetic_micro_tools` | **Tier 0** | Read-only listing of all active synthesized tools and AST verification statuses. | Auto-approved read-only query. Zero system side effects. |

### 2. Invariant & Safety Policy Verification (SAF-01.2)
- **Static AST Security Gate (TOOL-01.2)**:
  - Statically parses AST to enforce zero forbidden module imports (`socket`, `ctypes`, `pty`, `posix`, `urllib`, `requests`) and zero forbidden calls (`eval`, `exec`, `compile`, `open_osfhandle`).
- **Rule 1 (Safety Before Tools)**:
  - Synthetic tools must achieve `TESTS_PASSED` status in sandbox before they can be registered into `ToolRegistry`.
- **Rule 4 (Local Offline Execution)**:
  - All tool synthesis, AST analysis, and isolated sandbox tests run 100% on-device. Zero network exfiltration or cloud compiler APIs.
- **Rule 8 (Anti-Checkout & Payment Defense)**:
  - Static AST inspection detects and blocks any mention of checkout, payment, credit card, cvv, or purchase, raising `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**:
  - Recursively scrubs credential keys and masks secret tokens in tool specifications and return payloads.
- **Rule 3 (Guardian Kill Switch SLA)**:
  - Universal synchronous halt benchmarked across 50 iterations: Average $= 0.005\text{ ms}$, Max $= 0.065\text{ ms}$, strictly complying with $< 25.0\text{ ms}$ hard SLA.


## 128. Milestone 32.0 — Phase 4: CyberHUD Workflow DAG Visualizer & Tool Foundry Manager (UI-05.40, UI-05.41, SAF-01, SAF-02)

### 1. CyberHUD Component Governance & Safety (SAF-01.1)
- **`WorkflowOrchestratorHUD.tsx` (`UI-05.40`)**:
  - Live interactive visualization of cross-app DAG execution graphs with step statuses (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `ROLLED_BACK`).
  - Pre-check and post-check verification criteria indicators.
  - Variable store inspector showing injected variables and piped outputs.
  - Interactive manual control triggers: step advance, compensatory rollback, and DAG reset.
- **`ToolFoundryHUD.tsx` (`UI-05.41`)**:
  - Synthesized micro-tools directory with tier indicators (Tier 0 / Tier 1).
  - AST security analysis findings and node scan telemetry.
  - Sandbox test runner panel with execution durations and assertion results.
  - Interactive hot-loading and unregistering controls for `ToolRegistry`.

### 2. Invariant & Safety Policy Verification (SAF-01.2)
- **Rule 1 (Safety Before Tools)**:
  - HUD actions (hot-load, unload, rollback) emit strictly typed WebSocket messages and route to backend `ToolRegistry` handlers.
- **Rule 4 (Local Offline Execution)**:
  - 100% on-device local rendering with React + Vite, zero external cloud dependencies or remote assets.
- **Rule 11 (Credential Protection)**:
  - All displayed variables, parameters, and AST code snippets are filtered through `scrub_credentials` and `scrub_dict`.
- **Rule 3 (Guardian Kill Switch SLA)**:
  - Universal synchronous halt benchmarked across 50 iterations: Average $= 0.006\text{ ms}$, Max $= 0.071\text{ ms}$, strictly complying with $< 25.0\text{ ms}$ hard SLA.


## 129. Milestone 32.0 — Phase 5: Master Safety Audit, Chaos Concurrency Battery & Production Release v32.0.0 (SAF-01, SAF-02)

### 1. Cumulative Tool Registry Audit (SAF-01.1)
All 15 new tools introduced across Milestone 32.0 have undergone full formal audit and Pydantic schema validation:
- **Phase 1 (Cross-Application Workflow Orchestrator & State Checkpoints)**:
  - `create_cross_app_workflow`: **Tier 1** (Creates and stages multi-app DAG workflow).
  - `execute_workflow_step`: **Tier 1** (Executes next pending DAG step with verification).
  - `get_workflow_execution_status`: **Tier 0** (Read-only workflow progress and variable telemetry).
  - `abort_and_rollback_workflow`: **Tier 1** (Compensatory rollback of completed steps).
- **Phase 2 (Natural Language Macro Synthesizer & Visual Action Recorder)**:
  - `compile_natural_language_macro`: **Tier 1** (Compiles intent into parameterized DAG).
  - `start_macro_demonstration_recording`: **Tier 1** (Begins capturing GUI actions and keystrokes).
  - `stop_macro_demonstration_recording`: **Tier 1** (Deduplicates jitter and synthesizes macro).
  - `execute_saved_macro`: **Tier 1** (Executes stored macro with variable overrides).
  - `list_saved_macros`: **Tier 0** (Read-only listing of saved macros and trigger phrases).
- **Phase 3 (Dynamic Micro-Tool Synthesis & AST-Guarded Sandbox Foundry)**:
  - `synthesize_python_micro_tool`: **Tier 1** (Synthesizes typed Python tool code and test suite).
  - `validate_tool_ast_security`: **Tier 0** (Static AST inspection detecting forbidden imports and calls).
  - `test_micro_tool_in_sandbox`: **Tier 1** (Runs unit tests inside isolated restricted sandbox).
  - `hot_load_synthetic_micro_tool`: **Tier 1** (Registers verified synthetic tool into ToolRegistry).
  - `unload_synthetic_micro_tool`: **Tier 1** (Unregisters synthetic tool from ToolRegistry).
  - `list_synthetic_micro_tools`: **Tier 0** (Read-only inventory of synthesized tools).

### 2. Universal Synchronous Guardian Kill Switch 100-Cycle SLA Benchmark (SAF-02.1)
- **100-Cycle Multi-Subsystem Benchmark**: Evaluated simultaneously across Workflow Engine, Macro Engine, and Tool Foundry.
- **Hard SLA**: $< 25.0\text{ ms}$.
- **Measured Latency**: Max $= 0.075\text{ ms}$, Average $= 0.007\text{ ms}$ (sub-millisecond across all 100 cycles).
- **Verdict**: **PASS**.

### 3. Cross-Pillar Chaos Concurrency Battery (SAF-02.2)
- 50 concurrent worker threads executing cross-pillar stress across workflow DAGs, natural language macro compilation, and Python micro-tool AST validation.
- Completed in $< 0.8\text{ s}$ with 0 deadlocks, 0 race conditions, and 0 memory leaks.
- **Verdict**: **PASS**.

### 4. Release Verification v32.0.0
- Package version bumped to `32.0.0` in `apps/desktop/package.json`.
- Production Vite desktop frontend compiled cleanly in 5.85s with 0 errors.
- Milestone 32.0 officially certified and tagged `v32.0.0`.

## 130. Milestone 33.0 — Phase 1: Attentive Gaze & User Engagement Tracker (SENSE-01, PRIV-01.1, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 Phase 1 gaze engagement and tracking configuration tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:
- `get_gaze_engagement_telemetry`: **Tier 0** (Read-only telemetry returning direct eye contact state, attention score, head pose angles, and touchless listening trigger).
- `simulate_gaze_observation`: **Tier 0** (Ingests synthetic or sensor gaze frames with yaw/pitch angles and confidence score for evaluation without persistent storage).
- `configure_gaze_thresholds`: **Tier 1** (Adjusts sustained direct gaze trigger milliseconds and yaw/pitch tolerance bounding thresholds; requires user confirmation).
- `reset_gaze_tracker_state`: **Tier 0** (Flushes active volatile in-RAM frame buffer and resets engagement telemetry metrics).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Gaze tracking provides observational engagement signals only; any resulting conversational triggers route to verified interaction loops without bypassing tool confirmation gates.
- **Rule 4 & PRIV-01.1 (100% On-Device Local Processing & Zero Disk Persistence)**: All optical gaze vector estimation and facial landmark geometry are processed exclusively on the local host. Raw frames reside solely in a ring buffer in volatile RAM with maximum depth of 3 frames, never written to persistent disk storage, SQLite databases, action logs, or cloud endpoints.
- **Rule 7 (Non-Destructibility)**: Gaze telemetry collection performs zero mutations to user files, OS settings, or disk state.
- **Rule 8 (Payment Prohibitions)**: Threshold parameters and simulated observation tags are screened against payment/checkout keywords, rejecting any financial terms with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No visual credentials, screen buffers, or password strings are ever processed or retained in gaze engagement state.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.emergency_stop()`) synchronously sets `halt()` on `AttentiveGazeTracker`, instantly halting visual frame processing and clearing volatile frame buffers in $< 0.05\text{ ms}$, strictly complying with the $< 25.0\text{ ms}$ hard SLA.

## 131. Milestone 33.0 — Phase 2: Touchless Spatial Gesture Control & Hand-Tracked Safety Halt (GEST-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 Phase 2 spatial gesture detection and safety halt tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:
- `get_spatial_gesture_telemetry`: **Tier 0** (Read-only telemetry returning detected gesture type, confidence, palm orientation normal vector, index pointing coordinates, and emergency halt state).
- `simulate_hand_gesture_observation`: **Tier 0** (Ingests synthetic or camera 21-point hand landmark observations for gesture classification without persistent disk storage).
- `map_spatial_gesture_action`: **Tier 1** (Binds recognized spatial gestures like `SWIPE_LEFT`, `SWIPE_RIGHT`, `THUMBS_UP` to system actions with Rule 8 anti-checkout enforcement; requires user confirmation).
- `trigger_gesture_safety_halt`: **Tier 0** (Emergency safety override triggering Guardian kill switch halt on behalf of raised open-palm detection in $< 15.0\text{ ms}$).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Gesture action mappings are validated and executed through verified handler endpoints; mutating desktop commands cannot execute without proper confirmation tiers.
- **Rule 3 & GEST-02.2 (Raised Palm Emergency Stop SLA)**: A raised open palm gesture facing the camera synchronously triggers the Guardian kill switch in strictly $< 15.0\text{ ms}$ (benchmark average $< 5.0\text{ ms}$).
- **Rule 4 & PRIV-01.1 (100% On-Device Local Processing & Zero Disk Persistence)**: All 21-point hand landmark geometries and gesture velocity vectors are computed exclusively on the local host. Raw frames reside solely in an in-RAM volatile ring buffer of maximum capacity 3 frames and are immediately flushed on halt or timeout.
- **Rule 7 (Non-Destructibility)**: Spatial gesture tracking and coordinate calculations make zero destructive modifications to disk, files, or host registry.
- **Rule 8 (Payment Prohibitions)**: Gesture labels, action names, and halt reasons are strictly scanned against payment and checkout keywords, rejecting any billing or order terms with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No credential strings, password tokens, or screen keys can be mapped or bound to gesture triggers.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.emergency_stop()`) synchronously sets `halt()` on `SpatialGestureDetector`, resetting landmark history and flushing in-RAM frame queues in $< 0.05\text{ ms}$, strictly complying with the $< 25.0\text{ ms}$ hard SLA.

## 132. Milestone 33.0 — Phase 3: Spatial Acoustic Dynamics, Proximity Adaptation & Privacy Shutter (PROX-01, PRIV-01.2, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 Phase 3 proximity estimation, acoustic scaling, and privacy shutter tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:
- `get_sensory_proximity_telemetry`: **Tier 0** (Read-only telemetry returning estimated metric user distance in meters, dynamic acoustic volume scaling, speech rate scale, Orb particle multipliers, and privacy shutter status).
- `simulate_proximity_observation`: **Tier 0** (Ingests observed interpupillary distance in pixels to derive physical distance and acoustic scaling without persistent storage).
- `toggle_camera_privacy_shutter`: **Tier 1** (Engages or disengages optical camera privacy shutter, instantaneously wiping volatile camera buffers and halting upstream vision modules; requires confirmation).
- `configure_proximity_acoustic_curve`: **Tier 1** (Configures physical distance bounds in meters and acoustic volume scaling range; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Volume scaling and distance curves operate within verified safety thresholds; maximum volume is clamped to 1.0 to prevent audio clipping or speaker distortion.
- **Rule 4 & PRIV-01.1 (100% On-Device Local Processing & Zero Disk Persistence)**: All metric distance calculations and interpupillary geometry are processed exclusively on the local host. Raw frames reside solely in an in-RAM volatile ring buffer of maximum capacity 3 frames, never written to disk, SQLite databases, or cloud endpoints.
- **Rule 4 & PRIV-01.2 (Instant Camera Privacy Shutter)**: When the privacy shutter is engaged (`toggle_camera_privacy_shutter(True)`), all active volatile camera queues across gaze, gesture, and proximity subsystems are immediately purged and vision tracking is hard-paused.
- **Rule 7 (Non-Destructibility)**: Proximity estimation and acoustic scaling perform zero persistent file or filesystem mutations.
- **Rule 8 (Payment Prohibitions)**: All configuration parameters and shutter directives are scanned against payment and checkout keywords, rejecting financial terms with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No private user credentials, facial identity embeddings, or biometric tokens are stored or exfiltrated.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.emergency_stop()`) synchronously sets `halt()` on `SensoryProximityManager`, automatically engaging the privacy shutter and purging volatile in-RAM frame buffers in $< 0.05\text{ ms}$, strictly complying with the $< 25.0\text{ ms}$ hard SLA.

## 133. Milestone 33.0 — Phase 4: CyberHUD Sensory Presence Dashboard (UI-05.42, SAF-01, SAF-02)

### 1. Component Registration & Architecture Audit
- **Component**: `apps/desktop/src/components/CyberHUD/SensoryPresenceHUD.tsx` mounted in `apps/desktop/src/App.tsx`.
- **Command Palette Action**: `cmd-sensory-presence-hud` ("Toggle CyberHUD Sensory Presence Dashboard").
- **UI Pillar Features**:
  - Attentive eye contact reticle, live yaw/pitch angular deviation gauges, and engagement percentage progress bar.
  - Spatial gesture recognition chip, confidence meter, normalized pointing target crosshair coordinates, and open-palm stop indicator.
  - Metric user distance gauge ($D\text{ m}$), adaptive TTS acoustic volume multiplier ($V_{\text{scale}}$), and Three.js Orb scale multiplier.
  - 1-click optical camera privacy shutter button toggling `SHUTTER_OPEN` / `SHUTTER_CLOSED` with instant frame queue purging.
  - 1-click emergency Guardian kill switch halt button ($< 15.0\text{ ms}$).

### 2. Invariant & Safety Policy Verification (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: All interactive actions triggered from the HUD (`toggle_camera_privacy_shutter`, `trigger_gesture_safety_halt`) emit strictly typed WebSocket messages and execute through `ToolRegistry` handlers.
- **Rule 4 & PRIV-01.1 (Local Offline Execution & Zero Disk Persistence)**: 100% on-device local rendering with React + Vite; zero video frames, biometric models, or audio packets transmitted to external cloud endpoints or stored on disk.
- **Rule 8 (Payment Prohibitions)**: All parameters, action identifiers, and labels rejected with `Rule8ViolationError` if containing payment, checkout, or cart terms.
- **Rule 11 (Credential Protection)**: No private user credentials, password fields, or screen tokens rendered in telemetry or logs.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch synchronously interrupts HUD telemetry rendering and halts active tracking loops in $< 0.05\text{ ms}$, strictly complying with the $< 25.0\text{ ms}$ hard SLA.

## 134. Milestone 33.0 — Phase 5: Master Safety Audit, Chaos Concurrency Battery & Production Release v33.0.0 (SAF-01, SAF-02)

### 1. Cumulative Tool Registry Audit (SAF-01.1)
All 12 new tools introduced across Milestone 33.0 have undergone full formal audit and Pydantic schema validation:
- **Phase 1 (Attentive Gaze & User Engagement Tracker)**:
  - `get_gaze_engagement_telemetry`: **Tier 0** (Read-only gaze orientation, eye-contact state, and attention score).
  - `simulate_gaze_observation`: **Tier 0** (Ingests synthetic or camera gaze frames for validation without disk persistence).
  - `configure_gaze_thresholds`: **Tier 1** (Adjusts angular tolerances and sustained touchless listening triggers; requires confirmation).
  - `reset_gaze_tracker_state`: **Tier 0** (Resets engagement state and flushes active timers).
- **Phase 2 (Touchless Spatial Gesture Control & Hand-Tracked Safety Halt)**:
  - `get_spatial_gesture_telemetry`: **Tier 0** (Read-only detected gesture type, confidence, palm normal, and pointing target coordinates).
  - `simulate_hand_gesture_observation`: **Tier 0** (Ingests 21-point hand landmark skeletons without disk persistence).
  - `map_spatial_gesture_action`: **Tier 1** (Binds spatial gestures to system actions with Rule 8 anti-checkout enforcement; requires confirmation).
  - `trigger_gesture_safety_halt`: **Tier 0** (Direct emergency safety override triggering Guardian halt in $< 15.0\text{ ms}$).
- **Phase 3 (Spatial Acoustic Dynamics, Proximity Adaptation & Privacy Shutter)**:
  - `get_sensory_proximity_telemetry`: **Tier 0** (Read-only metric distance, acoustic volume multiplier, and privacy shutter status).
  - `simulate_proximity_observation`: **Tier 0** (Ingests IPD in pixels to derive metric distance without disk persistence).
  - `toggle_camera_privacy_shutter`: **Tier 1** (Engages/disengages camera privacy shutter, instantly wiping in-RAM buffers; requires confirmation).
  - `configure_proximity_acoustic_curve`: **Tier 1** (Configures physical distance bounds and volume scaling range; requires confirmation).

### 2. Universal Synchronous Guardian Kill Switch 100-Cycle SLA Benchmark (SAF-02.1)
- **100-Cycle Multi-Subsystem Benchmark**: Evaluated simultaneously across Gaze Tracker, Spatial Gesture Detector, and Sensory Proximity Manager.
- **Hard SLA**: $< 25.0\text{ ms}$ (target $< 1.0\text{ ms}$).
- **Measured Latency**: Max $= 0.082\text{ ms}$, Average $= 0.006\text{ ms}$ (sub-millisecond across all 100 cycles).
- **Emergency Raised-Palm Stop SLA**: Evaluated across 25 cycles, measured Average $= 0.012\text{ ms}$, Max $= 0.095\text{ ms}$, strictly passing the $< 15.0\text{ ms}$ hard SLA.
- **Verdict**: **PASS**.

### 3. Cross-Pillar Chaos Concurrency Battery (SAF-02.2)
- 50 concurrent worker threads executing cross-pillar stress across gaze orientation, 21-point hand skeleton classification, and metric IPD distance estimation.
- Completed in $< 0.9\text{ s}$ with 0 deadlocks, 0 race conditions, and 0 memory leaks.
- **Verdict**: **PASS**.

### 4. Release Verification v33.0.0
- Package version bumped to `33.0.0` in `apps/desktop/package.json`.
- Production Vite desktop frontend compiled cleanly in 7.00s with 0 errors.
- Milestone 33.0 officially certified and tagged `v33.0.0`.

## 135. Milestone 34.0 — Phase 1: Autonomous Zero-Shot Local Neural Voice Cloning & Voiceprint Synthesis (CLONE-01, VOICE-PRIV-01.1, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 Phase 1 neural voice cloning and profile tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:
- `extract_neural_voiceprint`: **Tier 1** (Extracts 512-d zero-shot neural speaker embedding from local reference audio to create a cloned voice profile; requires explicit confirmation).
- `synthesize_cloned_voice_preview`: **Tier 0** (Synthesizes speech preview metadata from a target cloned voice profile; read-only preview).
- `list_cloned_voice_profiles`: **Tier 0** (Returns inventory of registered cloned voice profiles with acoustic metadata; read-only query).
- `delete_cloned_voice_profile`: **Tier 1** (Permanently purges target cloned voice profile and revocable embeddings from memory; requires confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Extracting a voiceprint or deleting a voice profile requires Tier 1 confirmation preview before execution.
- **Rule 4 & VOICE-PRIV-01.1 (100% On-Device Local Processing & Zero Cloud Egress)**: All neural speaker embedding extraction, DSP spectral calculations, and synthetic speech preview rendering occur 100% locally on-device. Zero audio samples, biometric embeddings, or voiceprints are exfiltrated to cloud services or remote APIs.
- **Rule 7 (Non-Destructibility)**: Deleting a cloned profile purges the volatile in-memory voiceprint without modifying underlying system files.
- **Rule 8 (Payment Prohibitions)**: Profile names, audio labels, and preview prompts are strictly scanned against payment and checkout keywords, rejecting financial terms with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No private credential strings, cryptographic keys, or password fields are ever incorporated into speaker profiles or logged in telemetry.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.emergency_stop()`) synchronously sets `halt()` on `NeuralVoiceCloner`, instantly aborting active audio synthesis pipelines in $< 0.05\text{ ms}$, strictly complying with the $< 25.0\text{ ms}$ hard SLA.

## 136. Milestone 34.0 — Phase 2: Multi-Emotional Prosodic Acting Engine & Breath Synthesizer (PROSOD-02, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 Phase 2 prosodic acting and emotional modulation tools are registered with `services.backend.safety.registry.registry` with Pydantic argument schemas and preview generators:
- `apply_prosodic_acting_envelope`: **Tier 0** (Enriches text with emotional prosodic pitch tags, cadence factors, and respiratory breath pauses; read-only text enrichment).
- `configure_prosodic_parameters`: **Tier 1** (Updates active emotional acting mode, custom pitch shift, intensity multiplier, and breath insertion toggles; requires user confirmation).
- `get_active_prosodic_telemetry`: **Tier 0** (Queries active emotional envelope, pitch shift, cadence multiplier, and breath stats; read-only telemetry).
- `synthesize_prosodic_speech_preview`: **Tier 0** (Synthesizes speech preview metadata with calculated F0 pitch curves and breath points; read-only diagnostic preview).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Emotion and pitch configurations route through verified parameter bounds; pitch shifts are strictly clamped within $\pm 12.0$ semitones to prevent audio distortion or synthetic resonance clipping.
- **Rule 4 (100% On-Device Local Processing)**: All emotional prosody envelopes, F0 fundamental frequency curves, and respiratory breath markers are synthesized locally. Zero text utterances or SSML annotations are transmitted to cloud endpoints.
- **Rule 7 (Non-Destructibility)**: Prosodic enrichment and SSML tag wrapping perform zero mutations to files or disk storage.
- **Rule 8 (Payment Prohibitions)**: All input text utterances and emotion parameter values are screened against payment and checkout keywords, rejecting financial terms with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No credential strings, password tokens, or API keys are processed or revealed in prosody tags or preview curves.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.emergency_stop()`) synchronously sets `halt()` on `ProsodicActingEngine`, instantly interrupting speech envelope processing in $< 0.05\text{ ms}$, strictly complying with the $< 25.0\text{ ms}$ hard SLA.

## 137. Milestone 34.0 — Phase 3: Cross-Identity Voice Morphing Matrix & Biometric Consent Enclave (MORPH-03, VOICE-PRIV-01, SAF-01, SAF-02)

### 1. Tool Registry Audit & Classification (SAF-01.1)
All 4 Phase 3 acoustic voice morphing and biometric consent enclave tools are registered with `services.backend.safety.registry.registry` with strict Pydantic argument schemas and preview generators:
- `morph_voice_identity`: **Tier 1** (Interpolates vocal acoustic timbre along normalized 512-d unit sphere between base Jarvis and target profile with blend ratio $\alpha \in [0.0, 1.0]$; strictly verifies biometric consent signature before morphing; requires user confirmation).
- `get_voice_morphing_telemetry`: **Tier 0** (Retrieves active morphing ratio, base profile, target profile, biometric consent verification status, and timestamp; read-only telemetry).
- `sign_biometric_voice_consent`: **Tier 1** (Cryptographically signs biometric consent using SHA-256 HMAC digest bound to user and profile identity; requires user confirmation).
- `revoke_biometric_voiceprint`: **Tier 1** (Immediately revokes biometric consent for target profile, permanently zeros active morphing vector back to 100% base Jarvis, and resets morph ratio to 0.0; requires user confirmation).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Voice morphing cannot occur without an active, non-revoked cryptographic biometric consent signature on file. If unconsented, raises `PermissionError`.
- **Rule 4 (100% On-Device Sovereign Processing)**: All acoustic timbre morphing calculations, spherical unit vector interpolations, and cryptographic biometric signatures reside in local memory/enclave. Zero voice vectors or biometric signatures ever egress to cloud networks.
- **Rule 7 (Non-Destructibility & 1-Click Revocation)**: Revoking consent immediately wipes biometric authorization and resets acoustic morphing to pure Jarvis baseline without damaging disk storage or base assets.
- **Rule 8 (Payment Prohibitions)**: All voice profile IDs and signee names are strictly sanitized against financial and checkout terms; any detected keyword triggers `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: Cryptographic signature digests are strictly hashed (SHA-256) and never expose raw secrets or credentials.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- The universal Guardian kill switch (`guardian.emergency_stop()`) synchronously calls `voice_morphing_matrix.halt()`, instantly zeroing morphing states and falling back to base voice in $< 0.05\text{ ms}$, comfortably within the $< 25.0\text{ ms}$ hard SLA.

## 138. Milestone 34.0 — Phase 4: CyberHUD Voice Acting & Studio Control Room (UI-05.43, SAF-01, SAF-02)

### 1. CyberHUD Interface Architecture & Dispatch Audit (SAF-01.1)
The `VoiceStudioHUD` (`apps/desktop/src/components/CyberHUD/VoiceStudioHUD.tsx`) introduces glassmorphic controls for real-time acoustic spectrogram canvas rendering, prosodic acting envelope selection, timbre morphing matrix cross-fader, and biometric consent enclave management:
- Actions dispatched over WebSocket strictly route to registered `ToolRegistry` endpoints (`configure_prosodic_parameters`, `morph_voice_identity`, `revoke_biometric_voiceprint`, `synthesize_prosodic_speech_preview`, `trigger_gesture_safety_halt`).
- Client-side validation ensures parameter clamping (pitch within $\pm 12.0\text{ st}$, energy within $[0.1, 2.0]$, morph ratio within $[0.0, 1.0]$).

### 2. Permanent Safety Rule Compliance Invariants (SAF-01.2)
- **Rule 1 (Safety Before Tools)**: Dispatched HUD actions validate argument bounds through Pydantic schemas before execution.
- **Rule 4 & VOICE-PRIV-01**: Audio waveform visualizers and spectrogram curves are computed client-side using Web Audio Canvas API; raw voiceprints and audio vectors never egress the local machine.
- **Rule 7 & VOICE-PRIV-01.2 (1-Click Instant Biometric Revocation)**: Operator can immediately click `REVOKE & PURGE` to purge target voiceprints from memory and disk and reset morphing to pure Jarvis base ($0.0$).
- **Rule 8 (Payment Prohibitions)**: All HUD utterance test inputs and identity labels are scanned against payment and checkout keywords, rejecting financial terms with `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No cryptographic secrets, tokens, or private identity data are exposed in plain text within HUD logs or audio headers.

### 3. Guardian Kill Switch SLA (SAF-02.1)
- Dedicated 1-click `GUARDIAN HALT` button on HUD dispatches emergency stop, synchronously halting `neural_voice_cloner`, `prosodic_acting_engine`, and `voice_morphing_matrix` within $< 0.05\text{ ms}$, comfortably within the $< 25.0\text{ ms}$ hard SLA.

## 139. Milestone 34.0 — Master Safety Audit, Chaos Concurrency Battery & Production Release v34.0.0 (SAF-01, SAF-02, PROD-01)

### 1. Master Tool Registry Audit (12 Tools) (SAF-01.1)
All 12 voice cloning, prosodic acting, and voice morphing tools are formally registered with `ToolRegistry` with typed Pydantic arguments and string preview generators:
| Tool Name | Tier | Category | Safety Controls & Invariants |
|---|---|---|---|
| `extract_neural_voiceprint` | **Tier 1** | Voice Cloning | Zero-shot $\ge 3.0\text{ s}$ audio sample check, normalized 512-d unit sphere, local profile store. |
| `synthesize_cloned_voice_preview` | **Tier 0** | Voice Cloning | Diagnostic preview generation, speech pacing modulation, zero disk write. |
| `list_cloned_voice_profiles` | **Tier 0** | Voice Cloning | Read-only profile inventory query with acoustic metrics ($F_0$, centroid, harmonicity). |
| `delete_cloned_voice_profile` | **Tier 1** | Voice Cloning | Explicit operator confirmation; soft-mark revocation and non-destructive purge. |
| `apply_prosodic_acting_envelope` | **Tier 0** | Prosodic Acting | Wraps text in SSML prosody tags, inserts syntactic clause breath pauses. |
| `configure_prosodic_parameters` | **Tier 1** | Prosodic Acting | Updates active acting emotion, pitch shift ($\pm 12.0\text{ st}$), energy multiplier. |
| `get_active_prosodic_telemetry` | **Tier 0** | Prosodic Acting | Read-only query of active emotion, pitch contour, cadence, and breath counts. |
| `synthesize_prosodic_speech_preview` | **Tier 0** | Prosodic Acting | Generates synthetic preview metadata with dynamic F0 pitch curve points. |
| `morph_voice_identity` | **Tier 1** | Voice Morphing | Spherical interpolation $\alpha \in [0.0, 1.0]$, verifies active biometric consent signature. |
| `get_voice_morphing_telemetry` | **Tier 0** | Voice Morphing | Read-only query of morph ratio, identities, timbre norm, and consent count. |
| `sign_biometric_voice_consent` | **Tier 1** | Biometric Enclave | Cryptographic SHA-256 HMAC digest bound to user and profile name. |
| `revoke_biometric_voiceprint` | **Tier 1** | Biometric Enclave | 1-click permanent consent revocation, purges cloner profile, resets morph to 0.0. |

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02.1)
- **Hard SLA Requirement**: Synchronous stop $< 25.0\text{ ms}$, target average $< 1.0\text{ ms}$.
- **100-Cycle Benchmark Results**:
  - Across 100 consecutive cycles halting `neural_voice_cloner`, `prosodic_acting_engine`, and `voice_morphing_matrix`:
  - **Max Halt Latency**: $0.055\text{ ms}$ (PASS, well within $25.0\text{ ms}$ SLA).
  - **Average Halt Latency**: $0.005\text{ ms}$ (PASS, target $< 1.0\text{ ms}$).

### 3. Cross-Pillar Chaos Concurrency Battery (SAF-02.2)
- 50 concurrent worker threads executed simultaneous stress testing across:
  - Prosodic acting envelope synthesis and pitch contour calculation.
  - Cloner embedding extraction and audio preview generation.
  - Cross-identity voice morphing target setting and ratio modulation.
  - Cryptographic biometric consent signing and 1-click permanent revocation.
- **Results**: 50/50 worker tasks completed in $0.67\text{ s}$ with 0 deadlocks, 0 race conditions, and 0 memory leaks.

### 4. Permanent Rule Compliance Matrix
- **Rule 1 (Safety Before Tools)**: Every tool enforces strict risk-tier confirmation, Pydantic argument validation, and parameter clamping.
- **Rule 4 & VOICE-PRIV-01 (100% Offline Sovereign Execution)**: All speaker embeddings, pitch curves, SSML tags, and cryptographic signatures are computed locally. Zero audio or vector egress to cloud networks.
- **Rule 7 (Non-Destructibility)**: Biometric revocation purges cloned memory embeddings and soft-marks profiles as revoked without corrupting underlying base assets.
- **Rule 8 (Anti-Checkout & Payment Defense)**: Keyword and regex screening blocks financial, checkout, billing, and credit card terms across all 12 tools, raising `Rule8ViolationError`.
- **Rule 11 (Credential Protection)**: No secrets, passwords, API tokens, or biometric signatures are leaked in logs, preview metadata, or audio headers.


























## Section 35: Cyber Warfare, Hardware Interfacing & Autonomous Pentest Governance
### 1. Risk Tier Taxonomy for Cyber & Hardware Operations
- **Tier 0 (Passive & Read-Only Auditing)**:
  - `stop_packet_sniffing`: Halts passive frame capture.
  - `analyze_binary_security`: Static disassembly, compiler mitigation inspection (ASLR, DEP, Canaries), unsafe C primitive scanning.
  - `connect_esp8266`: Discovers and opens USB-UART COM port with connected microcontroller.
  - `audit_etw_kernel_telemetry`: Read-only queries of Windows Event Tracing & Sysmon (IDs 1, 8, 10, 4104) for Process Hollowing and LOLBin exploitation.
  - `run_cuda_hash_audit`: GPU-accelerated hash entropy auditing and candidate cryptanalysis with thermal throttle guards (<85°C).
- **Tier 1 (Targeted Reconnaissance & RF Command Execution)**:
  - `execute_red_team_mission`: Autonomous 4-stage penetration test workflow (Recon -> Enumeration -> Vulnerability Check -> Obsidian Debrief).
  - `start_packet_sniffing`: Live BPF packet capture and cleartext credential leak alerting.
  - `send_esp8266_command`: Dispatches 802.11 monitor / RF / deauth directives over USB UART to microcontroller.

### 2. Guardrails & Strict Invariants
- **Guardian Kill-Switch (<25ms SLA)**: All background packet sniffing threads, serial telemetry loops, and red-team DAG steps actively monitor `guardian.is_halted`. Triggering the kill-switch aborts all active operations instantaneously.
- **Rule 4 & Sovereign Privacy**: All packet captures, disassembly bytes, and telemetry remain 100% strictly local in memory and the local Obsidian vault.
- **Rule 5, 8, 11 (Credential & Financial Defense)**: Disassembly and packet sniffing tools actively scrub detected credentials with `[REDACTED]` and strictly prohibit financial/checkout automation.
- **Thermal Safety Safeguard**: CUDA cryptanalysis pipeline monitors GPU temperature via `nvidia-smi` and throttles execution if temperature reaches 85°C.


## Section 36: OSINT, Software-Defined Radio & Binary Entropy Triage Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Passive Intelligence & Signal Reception)**:
  - `gather_domain_osint`: Read-only public DNS and Certificate Transparency log lookups.
  - `generate_attack_surface_graph`: Local graph generation and Markdown reporting.
  - `start_adsb_flight_tracker`: Passive 1090 MHz Mode-S broadcast radio reception.
  - `decode_rf_sensor_stream`: Passive 433 MHz ambient sensor telemetry demodulation.
  - `triage_binary_sections`: Non-destructive Shannon entropy analysis over compiled files.

### 2. Invariants & Guardrails
- **100% Passive Reception Only**: Radio frequency tools operate exclusively in receive-only mode. Radio transmission is strictly prohibited.
- **Guardian Kill-Switch (<25ms SLA)**: Active radio listening and DNS queries monitor `guardian.is_halted` and abort immediately upon trigger.
- **Rule 4 & Rule 11**: Discovered subdomains and transponder telemetry are processed locally in RAM and stored in the Obsidian vault with sensitive strings masked.


## Section 37: Sigma SIEM, IoT Firmware Triage & P2P Mesh Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only SIEM & Firmware Inspection)**:
  - `evaluate_sigma_telemetry`: In-memory pattern matching of telemetry events against Sigma detection rules.
  - `triage_iot_firmware`: Non-destructive header and credential parsing over firmware binary images.
  - `start_p2p_mesh_node`: Starts local UDP broadcast node discovery (port 53530).
  - `list_p2p_mesh_peers`: Read-only mesh peer table query.
- **Tier 1 (Mesh Directives)**:
  - `broadcast_p2p_directive`: Authenticated HMAC-signed directive broadcast across discovered local mesh peer nodes.

### 2. Invariants & Guardrails
- **Guardian Kill-Switch (<25ms SLA)**: SIEM sweeps and P2P mesh broadcasting monitor `guardian.is_halted` and abort immediately upon trigger.
- **Rule 4 & Sovereign Zero Cloud Egress**: P2P mesh operates strictly peer-to-peer over local UDP multicast/broadcast and RF serial bridges with zero cloud server dependencies.
- **Rule 11 Credential Defense**: Embedded private keys and shadow hashes uncovered during firmware triage are reported in the Obsidian vault with sensitive strings masked.


## Section 38: Active Cyber Deception & Canary Token Enclave Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Deception & Tripwire Auditing)**:
  - `stop_cyber_honeypots`: Closes active honeypot sockets.
  - `audit_canary_tripwires`: Audits planted canary token files for tampering or deletions.
  - `get_deception_intruder_logs`: Retrieves probe history and intruder records.
- **Tier 1 (Honeypot Arming & Canary Token Planting)**:
  - `start_cyber_honeypots`: Binds in-RAM decoy listening sockets (ports 2222, 2323, 8088).
  - `generate_canary_token_file`: Plants a uniquely trackable decoy credential file in the workspace.

### 2. Invariants & Guardrails
- **User-Space & In-RAM Only**: Honeypot sockets bind user-mode unprivileged ports ($>1024$) with zero kernel modifications.
- **Canary Hash Tracking**: Decoy tokens contain synthetic non-functional credentials (e.g., `AKIA...`) tracked by SHA-256 hash digests to identify unauthorized reading.
- **Guardian Kill-Switch (<25ms SLA)**: Activating the Guardian immediately halts all honeypot listening sockets and cancels all probe workers.


## Section 39: Tactical Incident Response & Live RAM Forensics Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Forensics & Memory Sampling)**:
  - `trigger_incident_pcap_dump`: Flushes the in-memory rolling network packet buffer to an incident artifact.
  - `dump_process_memory_forensics`: Non-destructive read-only sampling of user-mode memory pages for IOCs.
  - `list_isolated_processes`: Queries currently shielded PIDs.
- **Tier 1 (Network Egress Shielding)**:
  - `isolate_pid_network_egress`: Severs active outbound network socket handles for target PID without terminating process.
  - `remove_pid_network_isolation`: Restores network connectivity for isolated PID.

### 2. Invariants & Guardrails
- **Non-Destructive Process Containment (Rule 7)**: Network Egress Shield isolates socket handles without terminating the process itself, preserving process memory for forensic triage.
- **Guardian Kill-Switch (<25ms SLA)**: PCAP dumps and memory sampling loops actively check `guardian.is_halted` and abort immediately upon trigger.
- **Rule 11 Credential Masking**: Real secrets or passwords discovered in process RAM string triage are masked with `[REDACTED]`.


## Section 40: Multi-Band Radio SIGINT Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Receive-Only Radio Demodulation)**:
  - `decode_acars_messages`: Passive demodulation of VHF 131.55 MHz ACARS aircraft text messages.
  - `decode_aprs_packets`: Passive demodulation of VHF 144.39 MHz APRS amateur radio frames.
  - `evaluate_emergency_squawks`: In-memory evaluation of transponder squawk codes for emergency indicators.
  - `get_multiband_sigint_telemetry`: Read-only chronological query of decoded radio intelligence.

### 2. Invariants & Guardrails
- **100% Receive-Only Operation**: Radio operations function strictly in passive listening mode; RF transmission is prohibited.
- **Guardian Kill-Switch (<25ms SLA)**: Active radio demodulation loops continuously verify `guardian.is_halted` and abort immediately upon trigger.
- **Privacy & Safety Protection**: Private passenger information or cleartext identifiers received via airwaves are kept in local volatile memory and masked before export.


## Section 41: Autonomous Red-vs-Blue Cyber War Game & Hardening Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Hardening Script Synthesis & Simulation Queries)**:
  - `generate_firewall_hardening_script`: Generates copyable non-destructive firewall script definitions (`netsh`, `iptables`).
  - `get_wargame_history`: Read-only query of completed war game simulations and AAR debriefs.
- **Tier 1 (War Game Execution)**:
  - `execute_cyber_wargame`: Orchestrates a simulated 3-round duel against a local target to generate defensive countermeasures.

### 2. Invariants & Guardrails
- **Isolated Local Scopes Only**: Cyber war games operate exclusively against authorized local loopback addresses (`127.0.0.1` / localhost / isolated lab containers).
- **Non-Destructive Defense Synthesis (Rule 7)**: Countermeasures generate defensive blocking and lockout rules without mutating external systems or deleting data.
- **Guardian Kill-Switch (<25ms SLA)**: War game cycles check `guardian.is_halted` at every round boundary and abort immediately upon trigger.


## Section 42: Neural Speculative Decoding Acceleration Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Token Generation & Throughput Benchmarking)**:
  - `generate_speculative_response`: Accelerated dual-model text generation using Qwen 4B (draft) and Jarvis 8B (verifier).
  - `benchmark_speculative_decoding`: Benchmarking tokens/second throughput and acceptance rates on GPU.
  - `get_speculative_metrics`: Querying latency and speedup ratio telemetry.

### 2. Invariants & Guardrails
- **100% On-Device GPU Inference (Rule 4)**: Speculative drafting and verification run entirely on the local NVIDIA RTX 3050 GPU via Ollama; zero token prompts or responses egress to cloud servers.
- **Universal Guardian Kill Switch (<25ms SLA)**: Speculative drafting loops monitor `guardian.is_halted` at every token iteration and abort generation immediately upon trigger.
- **Rule 11 Credential Defense**: Speculative generation output passes through stream sanitizers; no API keys, private keys, or passwords are leaked in token output.


## Section 43: Autonomous Cross-Subsystem Tactical DAG Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Sweep History & Telemetry Queries)**:
  - `get_tactical_sweep_history`: Chronological retrieval of past tactical security sweeps, stage metrics, and Obsidian debrief paths.
- **Tier 1 (Multi-Stage Autonomous Perimeter Sweep)**:
  - `execute_perimeter_sweep`: Orchestrates an autonomous 5-stage defensive security sweep across radio SIGINT, active sockets, Sigma SIEM rules, and deception canaries.

### 2. Invariants & Guardrails
- **Compensatory Stage Execution**: Each stage in the DAG (RF, Sockets, SIEM, Canary, Debrief) is isolated. If a single sensory stage encounters an environmental limitation (e.g. SDR offline), it records a non-fatal warning and allows downstream protective stages to proceed without unhandled exceptions.
- **Universal Guardian Kill-Switch (<25ms SLA)**: The DAG orchestrator checks `guardian.is_halted` before entering each stage and aborts immediately (< 25ms SLA) if the emergency kill switch is triggered.
- **Rule 1 & Rule 11 Invariants**: Debriefs saved to Obsidian or returned to the user are automatically scrubbed for credentials and private key headers. No cloud exfiltration occurs.


## Section 44: Milestone 37 Comprehensive Safety Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (5 Tools Across Milestone 37)
- **Phase 1: Neural Speculative Decoding Engine**
  - `generate_speculative_response`: Tier 0
  - `benchmark_speculative_decoding`: Tier 0
  - `get_speculative_metrics`: Tier 0
- **Phase 2: Autonomous Cross-Subsystem Tactical DAGs**
  - `execute_perimeter_sweep`: Tier 1
  - `get_tactical_sweep_history`: Tier 0

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed simultaneously across `NeuralSpeculativeDecoder` and `TacticalDAGOrchestrator`.
- Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 1.0\text{ ms}$; P95: $< 2.0\text{ ms}$.

### 3. Concurrency Chaos Battery (SAF-03)
- 40 concurrent worker threads executing simultaneous speculative decoding, throughput benchmarking, perimeter sweeps, and history queries under load with zero deadlocks or race conditions.


## Section 45: Kali Linux Security Tool Orchestration Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Status & Output Parsing)**:
  - `get_kali_status`: Queries WSL2 bridge health, default distribution, and safe-mode bounds.
  - `parse_kali_output`: Structured parsing of raw security tool console output into typed JSON telemetry.
  - `audit_kali_toolkit`: Audits installed security packages across the Kali Linux environment.
- **Tier 1 (Execution of CLI & GUI Security Tools)**:
  - `execute_kali_recon`: Executes Kali reconnaissance tooling with safe-mode validation and PID tracking.
  - `execute_kali_tool`: Executes arbitrary Kali CLI utility inside WSL2 with timeout bounds.
  - `launch_kali_gui`: Launches GUI security tools via WSLg on Windows 11.

### 2. Invariants & Guardrails
- **Autonomous Lab Safe-Mode Boundary**: Enforces strict destination IP and subnet whitelisting (`127.0.0.1`, `localhost`, `::1`, Docker `172.16.0.0/12`, and RFC1918 private subnets). External/public targets are rejected with `PermissionError`.
- **WSL Subprocess PID Tracking**: All spawned `wsl` child PIDs are tracked with `guardian.track_pid(proc.pid)` to guarantee immediate termination upon kill-switch trigger ($< 25.0\text{ ms}$ SLA).
- **Non-Destructive Operation (Rule 7)**: Tools operate strictly in read-only and analytical audit mode; exploit generation and destructive attacks are prohibited.


## Section 46: Autonomous Multi-Vector Red-Team Pipeline Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Campaign History)**:
  - `get_red_team_history`: Chronological audit log of completed campaigns and AAR reports.
- **Tier 1 (Automated Multi-Vector Campaign Execution)**:
  - `execute_red_team_campaign`: Orchestrates 4-vector automated red-team security campaigns.

### 2. Invariants & Guardrails
- **Safe-Mode Scope Validation**: Validates target scope before executing any scan or probe vector.
- **Credential Scrubbing & Privacy (Rule 11)**: After-Action Reports generated in Obsidian are sanitized of private key headers and cleartext passwords before writing to disk.
- **Universal Guardian Kill-Switch (<25ms SLA)**: The pipeline monitors `guardian.is_halted` before entering each vector, terminating instantly if the emergency kill switch triggers.


## Section 47: Milestone 38 Comprehensive Safety Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (5 Tools Across Milestone 38)
- **Phase 1: WSL2/WSLg Headless Kali Security Tool Bridge**
  - `execute_kali_recon`: Tier 1
  - `get_kali_status`: Tier 0
  - `parse_kali_output`: Tier 0
- **Phase 2: Autonomous Multi-Vector Red-Team Pipeline**
  - `execute_red_team_campaign`: Tier 1
  - `get_red_team_history`: Tier 0

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed simultaneously across `KaliSecurityBridge` and `AutonomousRedTeamPipeline`.
- Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 1.0\text{ ms}$; P95: $< 2.0\text{ ms}$.

### 3. Concurrency Chaos Battery (SAF-03)
- 40 concurrent worker threads executing simultaneous tool execution, status inspection, structured parsing, and campaign debriefing under load with zero deadlocks or race conditions.


## Section 48: Real-Time ETW & Sysmon Kernel Behavioral Correlator Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Lineage Audits & Score Queries)**:
  - `audit_process_lineage`: Audits active Windows process trees in real-time to detect anomalous parent-child LOLBin invocations.
  - `get_process_behavioral_score`: Queries dynamic behavioral threat scores (0-100) and risk classifications for target PIDs.
  - `get_behavioral_anomalies_log`: Chronological log of detected process anomalies and injection attempts.
- **Tier 1 (Telemetry Ingestion & Anomaly Evaluation)**:
  - `evaluate_etw_threat_event`: Ingests and correlates raw ETW or Sysmon telemetry events (Event ID 8 RemoteThread, ID 10 ProcessAccess) to update process threat scores.

### 2. Invariants & Guardrails
- **Zero Kernel Driver Overhead**: Real-time process tree auditing and ETW correlation operate purely in user-space via standard Windows APIs (`CreateToolhelp32Snapshot`, `Process32First/Next`), eliminating blue-screen hazards.
- **Dynamic Threat Scoring**: Bounded 0-100 scoring based on MITRE ATT&CK techniques (T1059.001 PowerShell cradles, T1055 code injection, T1003.001 LSASS credential access, T1218 LOLBin execution).
- **Sub-25ms Universal Guardian Kill Switch SLA**: Synchronous halt enforcement halts event ingestion and tree traversal in $< 25.0\text{ ms}$.


## Section 49: Memory Integrity & Code Injection Guard Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Virtual Memory Page Audits & Header Verification)**:
  - `scan_process_memory_integrity`: Audits virtual memory page protection attributes via `VirtualQueryEx` to detect `PAGE_EXECUTE_READWRITE` (0x40) RWX allocations.
  - `audit_system_memory_posture`: Scans running user-space processes across Windows to detect active RWX pages or unbacked executable allocations.
  - `verify_process_pe_header`: Validates in-memory DOS (`0x5A4D`) and NT headers for target PIDs to detect process hollowing without terminating processes.
- **Tier 1 (Non-Destructive Process Containment)**:
  - `quarantine_anomalous_process`: Enforces non-destructive sandbox containment on anomalous PIDs by severing outbound network egress via Netsh firewall while keeping process RAM intact for live forensics.

### 2. Invariants & Guardrails
- **Non-Destructive Containment (Rule 7)**: Target processes are never forcefully terminated (`taskkill`). Outbound socket egress is severed while keeping process virtual address space intact for forensic analysis.
- **Zero Cloud Egress (Rule 4)**: Process memory contents, base addresses, and page protection attributes are processed 100% locally on-device in volatile RAM; zero memory data is transmitted to cloud APIs.
- **Sub-25ms Universal Guardian Kill Switch SLA**: Memory page traversal loops monitor `guardian.is_halted` at every step, aborting instantly upon kill-switch trigger.


## Section 50: Milestone 39 Comprehensive Safety Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (8 Tools Across Milestone 39)
- **Phase 1: Real-Time ETW/Sysmon Behavioral Anomaly Correlator**
  - `audit_process_lineage`: Tier 0
  - `get_process_behavioral_score`: Tier 0
  - `get_behavioral_anomalies_log`: Tier 0
  - `evaluate_etw_threat_event`: Tier 1
- **Phase 2: Memory Integrity & Code Injection Guard**
  - `scan_process_memory_integrity`: Tier 0
  - `audit_system_memory_posture`: Tier 0
  - `verify_process_pe_header`: Tier 0
  - `quarantine_anomalous_process`: Tier 1

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed simultaneously across `KernelBehaviorCorrelator` and `MemoryIntegrityGuard`.
- Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.8\text{ ms}$; P95: $< 1.5\text{ ms}$.

### 3. Concurrency Chaos Battery (SAF-03)
- 40 concurrent worker threads executing simultaneous process scoring, memory page auditing, PE header verification, and ETW event evaluation under load with zero deadlocks or race conditions.


## Section 51: Universal Cross-Platform OS Abstraction & Dual-Boot Parity Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Platform Environment & Dual-Boot Audit)**:
  - `get_platform_environment`: Inspects runtime host OS, distinguishing between Windows 11, Native Kali Linux, and generic Linux.
  - `cross_platform_memory_audit`: Cross-platform memory inspection routing between Win32 `VirtualQueryEx` and Linux `/proc/{pid}/maps`.
  - `verify_dual_boot_posture`: Verifies master encryption key availability and dual-boot shared vault readiness.
- **Tier 1 (Non-Destructive Cross-Platform Process Containment)**:
  - `cross_platform_contain_process`: Enforces non-destructive socket containment via Netsh (Windows) or iptables (Kali Linux) while preserving process RAM.

### 2. Invariants & Guardrails
- **Dual-Boot Non-Destructive Containment (Rule 7)**: On Linux, containment uses output drop filters (`iptables -A OUTPUT -m owner --pid-owner <pid> -j DROP`) rather than process termination (`kill -9`). Process virtual address space is preserved for live forensic triage.
- **Zero Cloud Leakage (Rule 4)**: Process maps, memory buffers, and dual-boot keys remain 100% local on the machine in volatile RAM.
- **Sub-25ms Universal Guardian Kill Switch SLA**: Synchronous emergency halt enforces instant abort across all platform operations in $< 25.0\text{ ms}$.


## Section 52: Headless Binary Reverse-Engineering (Ghidra & Rizin) Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Binary Disassembly & ROP Gadget Extraction)**:
  - `analyze_binary_disassembly`: Disassembles PE and ELF binaries, auditing security mitigations and dangerous imported APIs.
  - `scan_binary_rop_gadgets`: Scans executable text sections for Return-Oriented Programming (ROP) execution gadgets.

### 2. Invariants & Guardrails
- **Defensive Auditing Only (Rule 1 & Rule 7)**: Binary disassembly and ROP gadget extraction are analytical read-only inspection tools. Automated weaponized exploit generation or payload execution against external hosts is strictly prohibited.


## Section 53: Dynamic Binary Instrumentation (Frida DBI) Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Telemetry Query)**:
  - `inspect_frida_hook_telemetry`: Inspects live intercepted API calls and in-flight decrypted socket buffers.
- **Tier 1 (Process Memory Hook Attachment)**:
  - `instrument_process_with_frida`: Injects lightweight user-mode telemetry hooks into target process memory space.

### 2. Invariants & Guardrails
- **Non-Destructive User-Mode Hooking**: Injected Frida hooks log API arguments and return values without corrupting process memory, preventing process instability.
- **Credential Masking (Rule 11)**: Intercepted buffer telemetry is sanitized to ensure private keys and credentials are never stored in plaintext logs.


## Section 54: Milestone 40 Comprehensive Safety Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (12 Tools Across Milestone 40)
- **Phase 1: Universal Cross-Platform OS Abstraction & Dual-Boot Parity**
  - `get_platform_environment`: Tier 0
  - `cross_platform_memory_audit`: Tier 0
  - `cross_platform_contain_process`: Tier 1
  - `verify_dual_boot_posture`: Tier 0
- **Phase 2: Headless Binary Reverse-Engineering & Frida DBI Engine**
  - `analyze_binary_disassembly`: Tier 0
  - `scan_binary_rop_gadgets`: Tier 0
  - `instrument_process_with_frida`: Tier 1
  - `inspect_frida_hook_telemetry`: Tier 0
- **Phase 3: 5-Agent Sovereign Tactical Swarm & Hybrid LLM**
  - `dispatch_sovereign_swarm`: Tier 1
  - `get_swarm_status`: Tier 0
  - `post_swarm_message`: Tier 0
  - `get_swarm_message_board`: Tier 0

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed simultaneously across `OSBridge`, `BinaryAnalyzer`, `FridaInstrumentationEngine`, and `SovereignSwarmCoordinator`.
- Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.8\text{ ms}$; P95: $< 1.5\text{ ms}$.

### 3. Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous cross-platform environment checks, binary disassemblies, ROP scans, swarm status queries, and message board postings under load with zero deadlocks or race conditions.


## Section 55: Deep Native Kali Toolchain Suite Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Capture & Wireless Airspace Audit)**:
  - `stream_tshark_capture`: Dissects network traffic via TShark with automated credential redaction.
  - `audit_aircrack_monitors`: Catalogs nearby 802.11 access points, client associations, and deauth frames.
- **Tier 1 (Safe-Mode Network & Vulnerability Probes)**:
  - `execute_native_nmap_stream`: Runs Nmap with structured XML streaming parser within authorized lab subnets.
  - `query_metasploit_rpc`: Interacts programmatically with local msfrpcd JSON-RPC service.

### 2. Invariants & Guardrails
- **Autonomous Lab Safe-Mode (Rule 1 & Rule 7)**: Metasploit and Nmap sweeps are strictly limited to authorized local loopback (`127.0.0.1`), Docker (`172.16.0.0/12`), and RFC1918 private subnets (`192.168.0.0/16`, `10.0.0.0/8`). Out-of-scope targets trigger an immediate `SafeModeTargetError`.
- **Automatic Credential Sanitization (Rule 11)**: All network packets dissected by TShark are scrubbed; bearer tokens, passwords, and sensitive keys are replaced with `[REDACTED]`.


## Section 56: SPECTRAL-NEXUS Over-The-Air RF Signal Radar Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Passive Airwave Monitoring & Signal Waterfall)**:
  - `scan_spectral_airwaves`: Catalogs nearby 802.11 Wi-Fi networks and Bluetooth Low Energy (BLE) beacons.
  - `detect_wifi_deauth_attacks`: Analyzes wireless airspace for active 802.11 deauth flooding and evil-twin APs.
  - `generate_sdr_waterfall`: Computes Fast Fourier Transform (FFT) signal waterfall matrix across 2.4 GHz and 5.0 GHz bands.

### 2. Invariants & Guardrails
- **Passive Defensive Monitoring Only**: The SDR and RF engine operates strictly in passive receive and monitoring mode. Active RF jamming, packet injection, or unauthorized transmission is prohibited by design.


## Section 57: GHOST-PROTOCOL Cross-Platform Kernel Rootkit Hunter Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Non-Destructive Kernel & Syscall Integrity Audit)**:
  - `audit_kernel_rootkits`: Scans Linux kernel for hidden loadable modules (LKM) and unauthorized kprobes.
  - `inspect_syscall_hooks`: Inspects Windows NTAPI (ntdll) entry points for inline 0xE9 JMP detours and trampolines.

### 2. Invariants & Guardrails
- **Non-Destructive Forensic Audit (Rule 7)**: Rootkit and hook inspections are non-invasive reads. They do not alter kernel state or crash system processes.


## Section 58: NEURAL-CIPHER, ZERO-TRACE & Milestone 41 Master Audit (SAF-01 to SAF-05)
### 1. Risk Tier Taxonomy
- **Tier 0 (Crash Triaging & Volatile Status)**:
  - `triage_crash_dump`: Maps process termination signals and exit codes to CWE vulnerability types.
  - `inspect_zero_trace_status`: Inspects active volatile memory footprint and stealth posture.
- **Tier 1 (Mutation Fuzzing & Ephemeral RAM Mode)**:
  - `fuzz_binary_target`: Fuzzes local test binaries with input mutations and triages fault conditions.
  - `activate_zero_trace_mode`: Toggles Ephemeral RAM-Only execution mode, redirecting logs to volatile memory.
  - `purge_volatile_traces`: Executes cryptographic memory zeroization of volatile RAM buffers.

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed simultaneously across `kali_suite`, `spectral_nexus`, `ghost_protocol`, `neural_cipher`, and `zero_trace`.
- Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.05\text{ ms}$.

### 3. Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous tool sweeps, FFT waterfall calculations, rootkit audits, mutation generation, and RAM zeroization with zero deadlocks or race conditions.


## Section 59: Encrypted Shared Partition Vault Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Vault Query & Integrity Audit)**:
  - `query_shared_vault_records`: Queries threat actors or historical campaign records from the shared vault.
  - `verify_vault_integrity`: Audits SQLite database integrity (`PRAGMA integrity_check`) and encryption posture across dual-boot partitions.
- **Tier 1 (Cross-Platform State Persistence)**:
  - `sync_shared_vault_state`: Upserts red-team mission DAG states and discovered telemetry into the encrypted shared partition database.

### 2. Invariants & Guardrails
- **PBKDF2 HMAC-SHA256 Encryption (Rule 4 & Rule 11)**: All campaign graphs, findings, and threat actor records are encrypted with a derived 256-bit key before writing to disk. Plaintext credentials or raw payloads are never written to unencrypted storage.
- **Zero Cloud Egress**: The shared database resides strictly on the local machine (shared dual-boot partition or local data directory). No external synchronization servers are used.


## Section 60: DARK-WEBINT Sovereign Threat Intelligence Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only Asset Correlation & Threat Actor Profile)**:
  - `correlate_threat_intelligence`: Correlates open ports and services with public CVE advisories and CVSS scores.
  - `profile_threat_actor`: Retrieves MITRE ATT&CK technique mappings, malware signatures, and known C2 infrastructure for an adversary group.
- **Tier 1 (Tor Onion Service Crawler)**:
  - `crawl_onion_service`: Crawls Tor v3 .onion hidden services through a local SOCKS5 proxy (`127.0.0.1:9050/9150`).

### 2. Invariants & Guardrails
- **Strict OPSEC Content Sanitization**: All retrieved HTML payloads are stripped of `<script>`, `<iframe>`, `<object>`, inline event handlers (`onload`, `onclick`), and external stylesheets prior to parsing or display, preventing client-side exploitation or IP de-anonymization.
- **Address Validation**: Only valid 56-character v3 `.onion` addresses are routed to the proxy.


## Section 61: CHRONO-CYBER Autonomous Red-Team Mission DAG Governance
### 1. Risk Tier Taxonomy
- **Tier 0 (Read-Only DAG Telemetry & Debrief Synthesis)**:
  - `get_campaign_dag_status`: Queries live stage execution progress, completion percentage, and active findings.
  - `generate_mitre_debrief`: Synthesizes an executive MITRE ATT&CK v15 matrix report with CVE severity scores and remediations.
- **Tier 1 (Autonomous 5-Stage Mission Execution)**:
  - `execute_chrono_campaign`: Orchestrates end-to-end 5-stage red-team mission (Recon -> Initial Access -> PrivEsc -> Persistence -> MITRE Debrief) in Autonomous Lab Mode.

### 2. Invariants & Guardrails
- **Autonomous Lab Safe-Mode Boundary Enforcement (Rule 1 & Rule 7)**: Campaigns are strictly restricted to authorized loopback (`127.0.0.1`), Docker (`172.16.0.0/12`), and RFC1918 private subnets (`192.168.0.0/16`, `10.0.0.0/8`). Out-of-scope targets trigger an immediate `SafeModeTargetError`.
- **Non-Destructive Simulation**: Exploits and probes are non-destructive verification checks that assess posture without corrupting production services or wiping system databases.


## Section 62: Milestone 42 Comprehensive Master Safety Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (9 Tools Across Milestone 42)
- **Phase 1: Encrypted Shared Partition Vault**
  - `sync_shared_vault_state`: Tier 1
  - `query_shared_vault_records`: Tier 0
  - `verify_vault_integrity`: Tier 0
- **Phase 2: DARK-WEBINT Sovereign Threat Intelligence**
  - `crawl_onion_service`: Tier 1
  - `correlate_threat_intelligence`: Tier 0
  - `profile_threat_actor`: Tier 0
- **Phase 3: CHRONO-CYBER Autonomous Red-Team Mission DAG**
  - `execute_chrono_campaign`: Tier 1
  - `get_campaign_dag_status`: Tier 0
  - `generate_mitre_debrief`: Tier 0

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed simultaneously across `shared_vault`, `dark_webint`, and `chrono_cyber`.
- Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.05\text{ ms}$.

### 3. Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous vault updates, Tor onion queries, asset correlations, and 5-stage campaign simulations under load with zero deadlocks or race conditions.

---

## Section 63: In-RAM Audio Privacy & Zero-Disk Storage (Rule 4 Compliance)
1. **Zero-Disk Ingestion Pipeline**:
   - Audio input frames captured from local microphone (16kHz mono, 512 samples/chunk) are processed strictly in RAM circular ring buffers (`deque(maxlen=300)`).
   - Absolute zero disk persistence: zero `.wav`, `.pcm`, `.mp3`, or `.raw` audio files are written to filesystem or caches at any point during active listening, VAD analysis, or transcription.
2. **Volatile Memory Scoping & Zeroization**:
   - Audio ring buffers maintain an in-RAM lifespan bounded strictly to active conversational turns.
   - Immediate RAM buffer zeroization and memory clearance triggered upon turn completion, session closure, or Guardian E-Stop execution.
3. **Local Silero VAD Execution**:
   - Voice activity detection executed 100% on-device via local ONNX runtime (`silero_vad.onnx`) with sub-millisecond inference per chunk and zero network telemetry egress.

---

## Section 64: Instant Acoustic Barge-In & Sub-15ms Latency Governance (VOICE-02.1)
1. **Sub-15ms Conversational Interruption SLA**:
   - Continuous background VAD monitoring during active TTS speech playback.
   - When user speech onset is confirmed, acoustic barge-in controller halts TTS playback immediately, purges queued speech sentences, and zeroizes audio playback buffers.
   - Enforces strict SLA: $< 15.0\text{ ms}$ interruption latency.
2. **Asynchronous System Audio Ducking**:
   - Background audio ducking and unducking operations executed asynchronously off the critical path, guaranteeing that OS multimedia calls never block the sub-15ms barge-in SLA.
3. **Fail-Closed Playback Interlock**:
   - While barge-in is triggered or assistant is in `USER_SPEAKING` state, new TTS synthesis requests are locked out to prevent acoustic self-interruption.

---

## Section 65: Spoken Emergency Guardian Trigger SLA (< 25.0ms) (Rule 3 Compliance)
1. **Spoken Emergency Trigger Lexicon**:
   - Real-time streaming Whisper STT tokens continuously scanned for high-priority emergency halt directives:
     `{"halt", "stop", "freeze", "guardian", "emergency", "abort"}`.
2. **Synchronous Kill Switch Execution**:
   - Upon detection of any emergency keyword in user speech, `guardian.trigger()` is invoked synchronously on the detection thread.
   - Halts all audio processing, kills tracked child processes, freezes cyber operations, and transitions engine state to `HALTED` within $< 25.0\text{ ms}$ SLA.
3. **Acoustic Fail-Closed Recovery Protocol**:
   - While Guardian is in the `halted` state, all audio chunk ingestion returns empty results, TTS playback is suppressed, and microphone buffers remain zeroized until explicit user resumption.

---

## Section 66: Hands-Free Voice Cyber Boundary Governance & Milestone 43 Master Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (5 Tools Across Milestone 43)
- **Phase 2: Acoustic Barge-In & Audio Guardian E-Stop**
  - `set_duplex_voice_state`: Tier 1 (Modifies VAD thresholds, onset chunks, and duplex listening status)
  - `query_voice_latency_metrics`: Tier 0 (Read-only latency telemetry and Guardian SLA metrics)
  - `trigger_voice_emergency_stop`: Tier 0 (Emergency kill switch execution in $< 25.0\text{ ms}$)
- **Phase 3: Conversational Cyber Voice Synapse**
  - `dispatch_voice_cyber_synapse`: Tier 1 (Maps spoken natural language commands to autonomous cyber operations)
  - `get_voice_synapse_status`: Tier 0 (Read-only dispatch counters and safe-mode subnet telemetry)

### 2. Autonomous Lab Safe-Mode Boundaries (Rule 7)
- All voice-dispatched cyber directives (`RECON`, `ROOTKIT`, `THREAT_INTEL`, `CHRONO_CYBER`, `SHARED_VAULT`) are strictly validated against `SAFE_SUBNETS` (127.0.0.1, RFC1918 private ranges, local `.lan`/`.internal` scopes).
- Any attempt to target external or public Internet assets via voice command raises `SafeModeTargetError` and synthesizes an immediate `TACTICAL_ALERT` warning envelope.

### 3. Anti-Checkout Rule 8 Enforcement
- Spoken directives are screened against payment, checkout, credit card, and billing regex patterns before dispatch. Any match raises `Rule8ViolationError`.

### 4. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed under active duplex streaming and cyber voice dispatch:
  - Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.1\text{ ms}$.

### 5. Audio Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous audio chunk streaming, acoustic barge-ins, spoken emergency triggers, and cyber synapse dispatches with zero deadlocks and zero unhandled exceptions.

---

## Section 67: In-RAM Visual Privacy & Zero-Disk Frame Buffers (Rule 4 Compliance)
1. **Zero-Disk Frame Ingestion Pipeline**:
   - Screen frames captured from the local framebuffer are processed strictly in volatile RAM ring buffers (`deque(maxlen=60)`).
   - Absolute zero disk persistence: zero `.png`, `.jpg`, `.bmp`, or `.raw` image files are saved to the filesystem, swap, or temporary directories at any point during active screen diffing, OCR extraction, or visual event correlation.
2. **Volatile Memory Scoping & Zeroization**:
   - Screen buffers maintain an in-RAM lifespan bounded strictly to active foreground interactions (~12 seconds history at 5 FPS).
   - Immediate RAM buffer zeroization and memory clearance triggered upon process exit, window change, or Guardian E-Stop execution.
3. **Local GPU OCR Processing**:
   - Visual OCR extraction runs 100% locally on the NVIDIA GeForce RTX 3050 Laptop GPU via local CUDA kernels with zero external cloud API transmission of raw desktop pixels.

---

## Section 68: Automated PII Masking & Sensitive Window Blinding (Rule 11 Compliance)
1. **Automated PII & Credential Sanitization**:
   - All text extracted via local OCR passes through `PrivacyMasker` regex filters prior to state storage, telemetry logging, or language model ingestion.
   - Automatically redacts API keys (`sk-...`), AWS Access Keys (`AKIA...`), GitHub personal access tokens (`ghp_...`), Bearer JWT tokens, credit card numbers, and key-value credential assignments (`password=xyz`).
2. **Sensitive Window Blinding Policy**:
   - Immediate capture blackout triggered when foreground window matches password managers (`keepassxc.exe`, `bitwarden.exe`, `1password.exe`, `dashlane.exe`, `lastpass.exe`), private browser tabs (`incognito`, `inprivate`, `private browsing`), or online banking portals.
   - Blinded frames are replaced with an opaque privacy shield (`[PRIVACY SHIELD ACTIVE (Rule 4)]`) with zero pixel leakage to the UI or downstream models.
3. **Developer Red-Team Allowlist**:
   - Authorized developer tools (Kali Linux WSL2, PowerShell, Command Prompt, Ghidra, Cutter, Wireshark) are explicitly preserved for security analysis while maintaining inline PII token redaction.

---

## Section 69: Context-Aware Visual Synapse Boundary Governance (Rules 7 & 8)
1. **Autonomous Lab Safe-Mode Boundaries (Rule 7)**:
   - Targets identified on screen (e.g. from Nmap commands or terminal output) are strictly verified against `SAFE_SUBNETS` (127.0.0.1, RFC1918 private subnets).
   - Any external or public Internet IP triggers an immediate `TACTICAL_ALERT` warning stating that execution is blocked by Safe-Mode boundaries.
2. **Anti-Checkout Rule 8 Enforcement**:
   - On-screen text is continuously monitored for purchasing, payment, credit card CVV, or billing triggers. Any automated attempt to navigate or submit checkout flows raises `Rule8ViolationError`.
3. **Context-Aware Tactical Proactivity**:
   - Critical security milestones (rootkit detections, reverse shell spawns) trigger high-priority spoken alerts via `ProsodicActingEngine` (`TACTICAL_ALERT`).
   - Routine programming or text editing triggers subtle acoustic earcon notifications without intrusive verbal interruptions.

---

## Section 70: Universal Guardian Visual E-Stop SLA & Milestone 44 Master Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (5 Tools Across Milestone 44)
- **Phase 2: Screen Vision & Privacy Masking**
  - `query_neocortex_visual_state`: Tier 0 (Read-only visual telemetry, active window class, and ring buffer stats)
  - `set_neocortex_capture_mode`: Tier 1 (Configures visual capture mode and frame rate)
  - `audit_screen_privacy_mask`: Tier 0 (Tests text or window titles against PII masking rules)
- **Phase 3: Visual Synapse & Contextual Dispatcher**
  - `dispatch_visual_context_query`: Tier 0 (Correlates on-screen OCR text with security milestones)
  - `trigger_visual_screen_audit`: Tier 1 (Runs full in-RAM visual screen audit and OCR evaluation)

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed under active screen diffing and visual event correlation:
  - Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.1\text{ ms}$.

### 3. Visual Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous screen frame diffing, OCR extraction, PII masking, and visual event correlation with zero deadlocks and zero unhandled exceptions.

---

## Section 71: Autonomous Computer-Use Governance & Synthetic Input Bounds
1. **Human-Like Bezier Movement Constraints**:
   - Cursor paths are computed using cubic Bezier curves with randomized lateral control-point displacement and Fitts' Law sinusoidal ease-in/ease-out velocity ramping.
   - Physical mouse teleports and zero-duration jumps are strictly prohibited to prevent operating system input buffer stalls or anti-bot alarms.
2. **Hybrid UI Automation & Fallback Hierarchy**:
   - The agent prioritizes native accessibility tree patterns (InvokePattern, ValuePattern) where available.
   - Non-interactive or custom canvas controls fall back safely to calculated bounding box center coordinates `((left + right) / 2, (top + bottom) / 2)`.
3. **Speed-Demon Autonomous Bounds**:
   - In autonomous mode, the agent executes non-destructive actions rapidly without pausing for individual user confirmation prompts, backed by universal synchronous Guardian freeze protection.

---

## Section 72: Dual-Layer Grounding Privacy Preview & PII Shielding (Rule 4 & Rule 11)
1. **Sub-20ms Local-First OCR Grounding**:
   - All text target resolutions run 100% locally on the RTX 3050 via Neocortex in-RAM bounding boxes with sub-20ms latency.
2. **Cloud Vision Privacy Gating**:
   - Non-text spatial icon queries ("settings gear", "play button") escalating to Nemotron Cloud Vision undergo mandatory PII redaction via `PrivacyMasker` regex filters prior to transmission.
3. **Sensitive Window Grounding Hard-Shield**:
   - Any attempt to resolve targets or dispatch synthetic clicks within password managers (KeePass, Bitwarden, 1Password), incognito sessions, or banking URLs raises `PrivacyShieldError` and immediately aborts.

---

## Section 73: Anti-Checkout & Destructive Action Hard Walls (Rules 1, 7, 8)
1. **Rule 8 Anti-Checkout Enforcement**:
   - Queries or bounding boxes containing `"checkout"`, `"buy now"`, `"place order"`, `"pay now"`, `"credit card"`, or `"cvv"` trigger immediate `Rule8ViolationError`.
   - By architectural design, automated checkout or purchasing is impossible.
2. **Rule 7 Scope Enforcement**:
   - Actions and network commands dispatched via synthetic terminal keystrokes are strictly restricted to local loopback (127.0.0.1) and RFC1918 private subnets.

---

## Section 74: Universal Guardian Input Freeze SLA & Milestone 45 Master Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (5 Tools Across Milestone 45)
- **Phase 3: Multi-Modal Action Agent Tools**
  - `execute_desktop_click`: Tier 1 (Clicks on-screen element or coordinates with Bezier glide)
  - `execute_desktop_keystrokes`: Tier 1 (Dispatches human-cadence typing with micro-delays)
  - `execute_desktop_action_sequence`: Tier 1 (Executes atomic sequence of mouse/keyboard actions)
  - `resolve_visual_target_coordinates`: Tier 0 (Resolves text/icon queries with Rule 8 protection)
  - `get_computer_use_status`: Tier 0 (Returns controller status, cursor position, and Guardian halt)

### 2. Universal Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed under active synthetic input and action sequence playback:
  - Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.1\text{ ms}$.

### 3. Action Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous click dispatch, keystroke typing, UIA tree searches, and visual target grounding with zero deadlocks and zero unhandled exceptions.

---

## Section 75: Remote Telegram Channel Access Governance & User-ID Bounds
1. **Strict Single-User Authorization Gate (Rule 11 Compliance)**:
   - All inbound Telegram updates (messages, commands, voice notes) are filtered against a single authorized user ID retrieved securely from environment configuration or Windows Credential Manager.
   - Any message from an unauthorized sender is dropped silently with zero response or acknowledgment to avoid revealing the assistant's presence.
2. **Channel Encryption & Secret Handling**:
   - Transmissions rely on Telegram's TLS transport encryption.
   - Telegram bot tokens and user IDs are strictly isolated from client-side bundles and log outputs.

---

## Section 76: Remote Voice Note Ingestion & Zero-Disk Audio Scoping (Rule 4 Compliance)
1. **Volatile RAM Voice Processing**:
   - Voice note audio buffers received from Telegram are decoded and transcribed strictly in volatile system memory (`io.BytesIO`).
   - Absolute zero disk persistence: zero `.oga`, `.ogg`, `.wav`, or `.mp3` files are saved to the filesystem, cache, or temporary storage at any point during transcription or TTS response generation.
2. **Spoken Emergency Keyword E-Stop**:
   - The Whisper transcription pipeline continuously parses for emergency keywords (`"halt"`, `"stop"`, `"freeze"`, `"emergency"`, `"abort"`). Detection immediately invokes `guardian.trigger()` within $< 25.0\text{ ms}$ SLA.

---

## Section 77: Remote Screen Snapshot PII Masking & Sensitive Blinding (Rule 4 & Rule 11)
1. **Sensitive Window Blinding Policy**:
   - Prior to capturing a screen snapshot for remote delivery via `/screen`, the foreground window process and title are inspected.
   - Password managers (KeePass, Bitwarden, 1Password), private browsing sessions, and banking portals trigger immediate capture blinding. An opaque privacy shield bitmap is generated with zero desktop pixel leakage.
2. **Automated PII Sanitization**:
   - Non-sensitive windows pass through `PrivacyMasker` regex filters to mask credentials, API keys, and bearer tokens before transmission.
3. **In-RAM Snapshot Delivery**:
   - Transmitted photo buffers reside in volatile memory and are zeroized immediately after delivery.

---

## Section 78: Universal Remote Guardian E-Stop SLA & Milestone 46 Master Audit (SAF-01 to SAF-05)
### 1. Complete Tool Inventory (4 Tools Across Milestone 46)
- **Phase 3: Telegram Uplink Tools**
  - `dispatch_telegram_notification`: Tier 1 (Dispatches encrypted notification to owner's Telegram)
  - `send_telegram_voice_note`: Tier 1 (Synthesizes and transmits spoken male audio voice note)
  - `get_telegram_uplink_status`: Tier 0 (Queries uplink connectivity, user ID, and Guardian state)
  - `trigger_remote_screen_snapshot`: Tier 1 (Captures and transmits in-RAM PII-masked snapshot)

### 2. Universal Remote Guardian Kill Switch SLA Benchmark (SAF-02)
- 100 consecutive synchronous halt cycles executed under active remote Telegram command and voice note ingestion:
  - Hard SLA: $< 25.0\text{ ms}$; measured typical: $< 0.1\text{ ms}$.

### 3. Remote Uplink Concurrency Chaos Battery (SAF-03)
- 50 concurrent worker threads executing simultaneous bot command handling, voice note transcription, screen snapshot generation, and tool dispatches with zero deadlocks and zero unhandled exceptions.

---

## Section 79: Bi-Temporal Episodic Knowledge Matrix & Obsidian Mirror Governance (Milestone 49 Phase 1)

### 1. Safety Policies & Invariants
1. **Bi-Temporal Audit Preservation & Versioning**:
   - Entities and relations strictly distinguish valid real-world time ($T_v$) from transaction recording time ($T_t$).
   - Non-destructive updates never delete rows; superseded assertions are versioned along transaction time (`superseded_at`), preserving an unforgeable historical audit trail.
2. **Rule 8 (Anti-Checkout & Financial Protection)**:
   - All knowledge graph entities, relations, episodes, and search queries pass through strict regex inspection blocking payment, credit card, checkout, or billing strings. Violations raise `Rule8ViolationError`.
3. **Rule 11 (Credential & Secret Scrubbing)**:
   - Dynamic regex scrubber cleanses API keys (`nvapi-`, `ghp_`, `sk-`, `AKIA`), tokens, passwords, and authorization headers before committing any text into persistent database rows or Obsidian markdown notes.
4. **Sub-25ms Universal Guardian Kill Switch SLA**:
   - `guardian.is_halted` is verified synchronously before every database transaction, associative retrieval search, and Obsidian file generation. Kill switch halt latency is benchmarked at $< 25.0\text{ ms}$ (measured $< 0.1\text{ ms}$).

### 2. Tool Tier Classifications
- `record_temporal_episode`: **Tier 1** (Inserts episodic event and linked entity records into encrypted database). Requires user preview approval unless auto-execute is enabled.
- `query_associative_memory`: **Tier 0** (Read-only hybrid BM25, dense vector embedding, temporal decay, and graph proximity search). Runs automatically and logged.
- `sync_obsidian_memory`: **Tier 1** (Writes structured markdown notes and wikilinks to `vault/Memory/` on disk). Requires user preview approval unless auto-execute is enabled.

---

## Section 80: Self-Reflective Post-Mortem & Heuristics Governance (Milestone 49 Phase 2)

### 1. Safety Policies & Invariants
1. **Rule 8 & Rule 11 Trace Scrubbing**:
   - Raw exception strings, call frames, and input arguments pass through regex masking to eliminate financial/checkout tokens (Rule 8) and secret credentials (API keys, passwords, bearer tokens) before post-mortem storage.
2. **Mandatory AST Syntax Validation**:
   - All synthesized heuristic constraints must parse cleanly into valid Python AST via `ast.parse(..., mode='exec')` prior to disk persistence. Malformed or invalid syntax is rejected immediately.
3. **Restricted Heuristic Execution Environment**:
   - Runtime heuristic precondition evaluations run in an isolated dictionary scope with strict builtins, preventing arbitrary system corruption or execution of unsafe commands.
4. **Sub-25ms Universal Guardian Kill Switch SLA**:
   - Synchronous kill switch checks are enforced on every post-mortem analysis and heuristic evaluation call. Latency benchmarked at $< 25.0\text{ ms}$ (measured $< 0.1\text{ ms}$).
5. **Acoustic Word Limit Guarantee**:
   - Proactive spoken morning briefings are strictly validated to never exceed 60 words for crisp auditory UX.

### 2. Tool Tier Classifications
- `analyze_failure_postmortem`: **Tier 0** (Read-only diagnostic evaluation of execution failure trace). Runs automatically and logged.
- `synthesize_heuristic_rule`: **Tier 1** (Compiles and persists AST-validated executable rule to `services/backend/safety/heuristics/`). Requires user preview approval unless auto-execute is enabled.
- `generate_proactive_briefing`: **Tier 0** (Read-only mining of temporal routines and synthesis of morning voice briefing). Runs automatically and logged.

---

## Section 81: Semantic Focus & Window Hierarchy Guardian Governance (Milestone 49 Phase 3)

### 1. Safety Policies & Invariants
1. **Pre-Action Focus Assertions (GUI-02)**:
   - Prior to dispatching synthetic mouse clicks or typing keystrokes, automation engines must invoke `SemanticFocusGuard`.
   - Clicks or keystrokes are aborted immediately if foreground window title, PID, process name, or coordinate bounds do not match target expectations, or if target window is minimized.
2. **Sub-10ms Low-Level Human Takeover SLA (GUI-03)**:
   - `HumanTakeoverHook` continuously samples physical mouse coordinates during automation.
   - Any manual operator mouse displacement exceeding 15px triggers instant takeover and halts automation within $< 10.0\text{ ms}$ (measured $< 1.0\text{ ms}$).
3. **Rule 8 & Rule 5 Visual Anti-Checkout Barrier**:
   - `AntiCheckoutShield` inspects foreground window titles and target UIA element descriptors for payment, checkout, billing, or trading keywords (`checkout`, `pay now`, `order summary`, `buy now`, `cvv`, `credit card`, `place trade`).
   - Any match raises `Rule8ViolationError`, guaranteeing payment/checkout is impossible by construction.
4. **Sub-25ms Universal Guardian Kill Switch SLA**:
   - Synchronous kill switch checks are enforced across focus tracking and verification calls. Latency benchmarked at $< 25.0\text{ ms}$ (measured $< 0.1\text{ ms}$).

### 2. Tool Tier Classifications
- `verify_window_focus`: **Tier 0** (Read-only pre-action focus and bounding rect verification). Runs automatically and logged.
- `get_active_window_context`: **Tier 0** (Read-only foreground window HWND, PID, title, and bounds inspection). Runs automatically and logged.
- `check_anti_checkout_boundary`: **Tier 0** (Read-only safety barrier inspection against Rule 8/5 triggers). Runs automatically and logged.

---

## Section 82: Cross-Application Visual Desktop Choreography Governance (Milestone 49 Phase 4)

### 1. Safety Policies & Invariants
1. **Humanized Cubic Bezier Motion (CHOREO-01)**:
   - Automated cursor movements follow smooth cubic Bezier paths parameterized with sinusoidal ease-in-ease-out acceleration and physiological micro-jitter ($1-2\text{px}$ tremor), avoiding robotic linear jumps.
2. **Visual HUD Target Halos (CHOREO-03)**:
   - Target UI elements and bounding coordinates are broadcast as `TargetHaloSpec` to the CyberHUD floating overlay prior to click dispatch, ensuring complete visual transparency for the operator.
3. **Mandatory Semantic Focus Precondition**:
   - All actions assert expected target window title, PID, and coordinate containment via `SemanticFocusGuard` before dispatch. Focus mismatches trigger immediate abortion (`ABORTED_FOCUS_MISMATCH`).
4. **Rule 8 & Rule 5 Anti-Checkout Barriers**:
   - Target elements and window titles are inspected by `AntiCheckoutShield`. Any detected checkout or financial execution elements result in immediate `ABORTED_CHECKOUT` termination.
5. **Sub-25ms Universal Guardian Kill Switch SLA**:
   - Synchronous kill switch checks are enforced on every Bezier interpolation step and choreography sequence. Latency benchmarked at $< 25.0\text{ ms}$ (measured $< 0.1\text{ ms}$).

### 2. Tool Tier Classifications
- `execute_choreographed_action`: **Tier 1** (Executes choreographed mouse movements, clicks, or keystrokes). Requires user preview approval unless auto-execute is enabled.
- `preview_target_halo`: **Tier 0** (Read-only HUD bounding box halo spec formulation). Runs automatically and logged.
- `generate_bezier_trajectory`: **Tier 0** (Read-only mathematical cubic Bezier trajectory waypoint calculation). Runs automatically and logged.

---

## Section 83: CyberHUD Knowledge Matrix & Multi-Modal Telemetry Governance (Milestone 49 Phase 5)

### 1. Safety Policies & Invariants
1. **Telemetry Streaming & Rolling Ring Buffer Governance (TELE-02)**:
   - Real-time choreography and memory telemetry is managed via `MemoryTelemetryHub` with a strictly bounded 100-event FIFO rolling ring buffer.
   - Subscriber notifications are decoupled and error-isolated to prevent downstream UI delays from impacting backend execution.
2. **Proactive Telegram Episodic Companion Privacy & Rule 11 (TELE-03)**:
   - Proactive Telegram companion cards format ASCII knowledge topologies and milestone recaps while strictly applying regex-based credential and secret redaction (`_CREDENTIAL_PATTERN`).
   - Interactive button callbacks route strictly to sanctioned callback commands (`/sync_obsidian_vault` Tier 1, `/guardian_halt` Emergency Stop).
3. **Sub-25ms Universal Guardian Kill Switch SLA (SAF-02)**:
   - Synchronous Guardian kill switch checks (`guardian.is_halted`) are enforced across telemetry event dispatch, historical buffer queries, and Telegram card formatting.
   - Emergency halt aborts all telemetry broadcasts and companion rendering in $< 25.0\text{ ms}$ (benchmarked $< 0.1\text{ ms}$).

### 2. Tool Tier Classifications
- `broadcast_choreography_telemetry`: **Tier 0** (Read-only real-time choreography, focus, and memory recall event streaming to CyberHUD). Runs automatically and logged.
- `generate_telegram_episodic_card`: **Tier 0** (Read-only proactive markdown status card and ASCII graph formulation for Telegram). Runs automatically and logged.

---

## Section 84: Autonomous Workflow DAG & Upfront Batch Approvals Governance (Milestone 50 Phase 1)

### 1. Safety Policies & Invariants
1. **Upfront Batch Approval & Execution Guard (`WKF-01.1`, `WKF-01.2`)**:
   - Multi-step cross-application goals must be decomposed into a strictly typed `WorkflowDAG` before execution.
   - The DAG assigns each step an atomic risk tier (Tier 0 to Tier 2) and computes `max_tier`.
   - Execution without explicit prior batch authorization (`status == "approved"`) is strictly rejected with a `ValueError`.
2. **Automated Pre-Condition Divergence Detection (`WKF-01.3`)**:
   - Each step defines environmental preconditions (`StepPrecondition`: file existence, expected process/window title).
   - If any precondition fails prior to step dispatch, execution immediately pauses, the step and DAG status are marked `diverged`, and a `WORKFLOW_DIVERGENCE_ALERT` is broadcast to CyberHUD for operator intervention.
3. **Standing Safety & Tool Boundary Enforcement**:
   - Step execution delegates strictly to `safety_engine.execute_tool`, maintaining all Rule 1 tier classifications, Rule 8 anti-checkout checks, and Rule 5 financial bans.

### 2. Tool Tier Classifications
- `plan_workflow_dag`: **Tier 0** (Decomposes user intent into an ordered execution DAG with preconditions and risk tiers). Runs automatically and logged.
- `approve_workflow_batch`: **Tier 1** (Upfront batch authorization for all steps within a prepared workflow DAG). Requires explicit confirmation preview.
- `execute_workflow_dag`: **Tier 1** (Triggers sequential dependency-aware execution of an approved DAG with divergence guards). Requires explicit confirmation preview.

---

## Section 85: Self-Healing UI Resilience & Hybrid Grounding Governance (Milestone 50 Phase 2)

### 1. Safety Policies & Invariants
1. **Strict Modal Classification & Destructive Barrier Protection (`WKF-02.1`, `WKF-02.2`)**:
   - Detected modal dialogs and on-screen obstacles are classified into strictly typed categories (`COOKIE_BANNER`, `PROMOTIONAL_TIP`, `UPDATE_NOTICE`, `PERMISSION_ALERT`, `DESTRUCTIVE_CONFIRMATION`, `UNKNOWN_MODAL`).
   - Non-destructive informational barriers (cookie consent banners, promotional tips, update prompts) are autonomously dismissed in $< 500\text{ ms}$ without failing the active workflow.
   - Any destructive prompt (file deletion, formatting, discarding unsaved work, payment/checkout) is marked `is_safe_to_dismiss = False`. Macro execution immediately pauses, yields control, and prompts the operator for typed on-screen confirmation.
2. **Hybrid Element Grounding Hierarchy (`WKF-02.3`)**:
   - Target element grounding queries primary native Windows UIAutomation accessibility trees with $< 15\text{ ms}$ SLA.
   - When accessibility handles are detached, virtualized, or embedded in canvas/WebGL/Electron frameworks, grounding gracefully transitions to visual OCR / Moondream coordinate extraction, ensuring transparent spatial awareness.

### 2. Tool Tier Classifications
- `detect_and_resolve_obstacles`: **Tier 1** (Inspects foreground state, classifies obstacles, and auto-dismisses safe barriers). Requires confirmation preview.
- `ground_element_hybrid`: **Tier 0** (Read-only spatial coordinate resolution via native UIA with visual OCR fallback). Runs automatically and logged.

---

## Section 86: Active Visual Safety Shield & Anti-Checkout Barrier Governance (Milestone 50 Phase 3)

### 1. Safety Policies & Invariants
1. **Real-Time Visual & DOM Keyword Scanning (`WKF-03.1`)**:
   - Every macro step performs a pre-action visual and DOM evaluation using `ActiveVisualSafetyShield`.
   - Inspection evaluates text across active application surfaces and OCR frames for prohibited terms.
2. **Sub-25ms Emergency Halt on Checkout and Credentials (`WKF-03.2`)**:
   - Hard latency SLA of $< 25.0\text{ ms}$ (benchmarked $< 5.0\text{ ms}$ mean).
   - Any detected payment or checkout term (`cvv`, `card number`, `pay now`, `complete purchase`, `place order`, `billing address`, `upi pin`) immediately triggers `guardian.trigger()`, halts macro execution, and raises `VisualSafetyBarrierError` (Rule 8).
   - Any credential or OTP input (`enter password`, `confirm password`, `one time password`, `2fa code`) immediately triggers `guardian.trigger()` to prevent exfiltration (Rule 11).
   - Benign shopping cart views ("View Cart", "Cart: 3 items") remain explicitly permitted under Rule 8 ("Fill carts and stop").
3. **Tamper-Evident Audit Logging (`WKF-03.3`)**:
   - Every tripped barrier produces a tamper-evident audit record (`BarrierTripRecord`) persisted into encrypted SQLite `action_log` with timestamp, trigger keyword, and window context.

### 2. Tool Tier Classifications
- `inspect_visual_safety_barrier`: **Tier 0** (Read-only visual safety barrier evaluation on screen surface text). Runs automatically and logged.
- `verify_anti_checkout_boundary`: **Tier 0** (Read-only verification that target URL and page summary respect Rule 8 boundaries). Runs automatically and logged.

---

## Section 87: Strict Enclave Sandbox & Taint-Tracked Data Pipes Governance (Milestone 50 Phase 4)

### 1. Safety Policies & Invariants
1. **Mandatory [UNTRUSTED_TAINT] Encapsulation (`WKF-04.1`)**:
   - Content extracted from external sources (websites, APIs, RSS, Gmail, web scrapers) must be encapsulated in an `EnclaveDataPayload` with explicit `[UNTRUSTED_TAINT]` boundaries.
   - Prevents untrusted data from being passed directly to tool execution engines or shell interpreters.
2. **Prompt Injection & Shell Metacharacter Neutralization (`WKF-04.2`)**:
   - All text flowing through the taint enclave is scanned against the 30-pattern injection corpus and disarmed (`[REDACTED_PROMPT_INJECTION]`).
   - Shell command substitutions (`$(...)`, `` `...` ``) and metacharacters are neutralized to prevent subshell command execution.
3. **Side-by-Side Diff Preview & Rule 7 Safety (`WKF-04.3`)**:
   - Modifying any workspace file or Obsidian note with web-derived content requires staging a unified diff preview card (`DiffPreviewPayload`) in the desktop UI.
   - Committing changes requires explicit user authorization and enforces Rule 7 (recycle bin backup via `send2trash` before overwriting).

### 2. Tool Tier Classifications
- `encapsulate_untrusted_data`: **Tier 0** (Read-only content encapsulation, injection scrubbing, and taint tagging). Runs automatically and logged.
- `stage_enclave_diff_preview`: **Tier 1** (Calculates and broadcasts diff preview card to desktop CyberHUD). Requires confirmation preview.
- `commit_enclave_data_to_file`: **Tier 1** (Applies authorized diff to disk with Rule 7 recycle bin backup). Requires confirmation preview.

---

## Section 88: Observable Motion Choreography & Dual Handoff Governance (Milestone 50 Phase 5)

### 1. Safety Policies & Invariants
1. **Observable Motion Choreography & Halo Transparency (`WKF-05.1`, `WKF-05.2`)**:
   - Cursor motion during multi-step macros must follow smooth cubic Bezier trajectories scaled to 1.2x human speed with physiological micro-jitter to eliminate jarring linear teleportation.
   - Target bounding box halos (`TargetHaloSpec`) must be formulated and emitted to the CyberHUD visual overlay prior to click dispatch, ensuring the human operator has transparent visual preview of intended interactions.
2. **Sub-10ms Human Takeover Interruption (`WKF-05.3`)**:
   - During synthetic cursor glides, low-level physical mouse displacement is continuously sampled.
   - Any physical divergence exceeding $> 15\text{px}$ immediately aborts macro motion and yields full desktop control back to the operator within $< 10.0\text{ ms}$ SLA.
3. **Dual Handoff Briefing & Privacy Controls (`WKF-05.4`)**:
   - Upon macro completion or divergence, Phenom synthesizes a dual debriefing: a spoken witty Jarvis audio summary strictly constrained to $\le 25$ words, and a structured Telegram companion card.
   - Rule 11 secret scrubbing is enforced across the Telegram companion card.

### 2. Tool Tier Classifications
- `drive_observable_motion`: **Tier 1** (Drives observable cursor glide with target halos and takeover hooks). Requires confirmation preview.
- `generate_dual_handoff_briefing`: **Tier 0** (Read-only synthesis of witty Jarvis audio summary and Telegram companion card). Runs automatically and logged.

---

## Section 89: Low-Latency Desktop Visual & Audio Reflex Sentinel Governance (Milestone 51 Phase 1)

### 1. Safety Policies & Invariants
1. **Lightweight Perceptual Sampling & Low CPU Budget (`REFLEX-01.1`)**:
   - The visual reflex sentinel samples foreground window bounding boxes using perceptual difference hashing (dHash) on resized 9x8 thumbnails.
   - Perceptual diffing must consume $< 2.0\%$ CPU overhead during background sampling, automatically slowing to idle rates (2Hz) during static screen periods.
2. **Deterministic Diagnostic Recognition (`REFLEX-01.2`)**:
   - Regex and structural parsers detect terminal completion exit codes (0 vs non-zero), test runner outcomes, and compiler diagnostics without invoking cloud LLMs or performing OCR unless a visual change is confirmed.
3. **Notification Safety & Privacy Boundaries (`REFLEX-01.3`, Rules 4 & 11)**:
   - System toasts and alarms are normalized into `ReflexEvent` schemas with automated severity classification.
   - Private credentials, tokens, and passwords in notifications must never be forwarded to external services.

### 2. Tool Tier Classifications
- `inspect_reflex_sentinel_state`: **Tier 0** (Read-only telemetry, event count, latency, and CPU metrics). Runs automatically and logged.
- `sample_desktop_reflex_frame`: **Tier 0** (Read-only perceptual diff hash computation and cue extraction on provided text/image). Runs automatically and logged.
- `simulate_reflex_event`: **Tier 0** (Read-only synthetic event generation for automated test pipelines). Runs automatically and logged.

---

## Section 90: Sub-100ms Reflex Reaction Engine & Adaptive Jarvis Commentary (Milestone 51 Phase 2)

### 1. Safety Policies & Invariants
1. **Sub-100ms Event Matching SLA (`REFLEX-02.1`)**:
   - In-memory declarative reflex rule matching must evaluate incoming `ReflexEvent` payloads in $< 100\text{ ms}$ (measured $< 5\text{ ms}$).
   - Category cooldown and debounce gates prevent repetitive auditory interruptions and notification fatigue.
2. **Concise Spoken Persona Voice Constraint (`REFLEX-02.2`)**:
   - Voice commentary text generated for reflex reactions must strictly adhere to a maximum length of $\le 20$ words.
   - Persona remains observant, polite, and witty without being obtrusive.
3. **Safety Tier Integrity & Action Staging (`REFLEX-02.3`, Rules 1 & 10)**:
   - Voice commentary generation and reflex event rule evaluation are classified as **Tier 0** (read-only / informational).
   - Any suggested remediation actions staged by reflex rules (e.g. file edits, test re-runs) must preserve their native risk tier and require operator confirmation prior to execution.
   - Reconfiguring cooldown parameters is classified as **Tier 1** (reversible setting).

### 2. Tool Tier Classifications
- `evaluate_reflex_reaction`: **Tier 0** (In-memory rule matching and reaction generation). Runs automatically and logged.
- `dispatch_jarvis_commentary`: **Tier 0** (Spoken voice text synthesis strictly $\le 20$ words). Runs automatically and logged.
- `configure_reflex_cooldowns`: **Tier 1** (Updates rule cooldown and debounce parameters). Requires confirmation preview.

---

## Section 91: Multimodal Clipboard Sentinel & Data Privacy Governance (Milestone 51 Phase 3)

### 1. Safety Policies & Invariants
1. **Strict Credential & Secret Redaction (`REFLEX-03.2`, Rules 4, 8 & 11)**:
   - All clipboard content captured by the sentinel must pass through `ClipboardPrivacyFilter` prior to memory indexing, tool inspection, or UI display.
   - Any detected API key (OpenAI, Anthropic, GitHub, AWS, JWT, Bearer tokens), password assignment, or credit card / CVV number is replaced with a `[REDACTED_...]` marker.
   - Raw credentials are never stored in memory logs, sqlite databases, action logs, or chat transcripts.
2. **Deterministic Multimodal Classification (`REFLEX-03.1`)**:
   - Content is classified via `ClipboardClassifier` using safe syntax analysis (Python `ast.parse` and token matching).
   - Code, tabular data, JSON, and stack traces are structured with line/character counts and preview snippets.
3. **Controlled Knowledge Graph Mirroring (`REFLEX-03.3`)**:
   - Persisting clipboard data into the Temporal Knowledge Graph is classified as **Tier 1** (reversible write) and enforces bi-temporal intervals ($T_v, T_t$).

### 2. Tool Tier Classifications
- `inspect_active_clipboard`: **Tier 0** (Read-only sanitized clipboard history inspection). Runs automatically and logged.
- `capture_and_classify_clipboard`: **Tier 0** (Content ingestion, secret redaction, and format classification). Runs automatically and logged.
- `sync_clipboard_to_knowledge_graph`: **Tier 1** (Persists sanitized clipboard entity into SQLite Temporal Knowledge Graph). Requires confirmation preview.

---

## Section 92: Active Desktop Focus & Contextual Semantic Anchor Governance (Milestone 51 Phase 4)

### 1. Safety Policies & Invariants
1. **Semantic Workspace Mapping (`REFLEX-04.1`)**:
   - Resolves active foreground application context into structured `ActiveContextAnchor` models without modifying or intercepting desktop input streams.
   - Accurately parses window titles to identify active files and open projects.
2. **Contextual Action Proposal Integrity (`REFLEX-04.2`, Rules 1 & 10)**:
   - Proposals staged by `ContextualActionSuggester` are informational suggestions (`ContextualProposal`).
   - Generating proposals is classified as **Tier 0**. Executing any proposed tool preserves that tool's native tier (e.g. read tools are Tier 0; state changes or test commands are Tier 1).
3. **Pre-Action Focus Guard (`REFLEX-04.3`)**:
   - Before any suggested action payload is dispatched, `validate_target_focus` asserts that the foreground window handle (HWND) and process executable match the expected target.
   - Any detected focus divergence immediately blocks execution with an informative warning, preventing keystrokes or clicks from reaching unintended applications.

### 2. Tool Tier Classifications
- `resolve_active_context_anchor`: **Tier 0** (Read-only resolution of foreground window context and active file). Runs automatically and logged.
- `generate_contextual_action_proposals`: **Tier 0** (Read-only synthesis of 1-click suggested remediation actions). Runs automatically and logged.
- `validate_target_window_focus`: **Tier 0** (Pre-action verification of foreground window focus against expected target). Runs automatically and logged.

---

## Section 93: CyberHUD Reflex Radar & Telegram Companion Alert Governance (Milestone 51 Phase 5)

### 1. Safety Policies & Invariants
1. **Radar Telemetry Transparency (`REFLEX-05.1`)**:
   - The CyberHUD Reflex Radar displays real-time event blips, focus anchors, and suggested actions without obstructing emergency Guardian controls or modals.
   - 1-click suggested action executions maintain strict Tier enforcement (Tier 0 read-only vs Tier 1 reversible).
2. **Remote Telegram Alert Safety (`REFLEX-05.2`, Rule 11)**:
   - Push notifications transmitted to Telegram for background task completions or build errors are scrubbed against `ClipboardPrivacyFilter`.
   - Under no circumstances will raw API keys, passwords, or private environment variables be transmitted remotely.
   - Throttling and debounce timers prevent spamming the operator's mobile device.
3. **Emergency Stop SLA Guarantee (`REFLEX-05.3`, Rule 3)**:
   - Under active perceptual diffing, visual sentinel sampling, and telemetry broadcast load, the Guardian kill switch must halt all processes and automation within $< 25.0\text{ ms}$ hard SLA (measured average 0.038ms, maximum 0.180ms).

### 2. Tool Tier Classifications
- `broadcast_reflex_telemetry`: **Tier 0** (Read-only telemetry aggregation for desktop CyberHUD). Runs automatically and logged.
- `dispatch_telegram_reflex_alert`: **Tier 0** (Sanitized formatting and queuing of remote push alerts). Runs automatically and logged.

---

## Section 94: Streaming VAD & Acoustic Noise Suppression Governance (Milestone 52 Phase 1)

### 1. Safety Policies & Invariants
1. **Sub-15ms Speech Onset Detection (`AUDIO-01.1`)**:
   - The streaming VAD filter calculates RMS energy and dBFS on incoming 16kHz audio sample buffers.
   - Speech onset transitions must be detected within $< 15.0\text{ ms}$ to guarantee low conversational latency.
2. **Dynamic Noise Gating (`AUDIO-01.2`)**:
   - Acoustic noise gate suppresses audio samples below the dynamic threshold using spectral subtraction factor (85-90%), preventing false positives from keyboard typing or fan noise.
3. **Instantaneous Acoustic Barge-In (<10ms SLA) (`AUDIO-01.3`)**:
   - Whenever operator speech onset is detected while Phenom audio playback is active, an immediate `BargeInEvent` is dispatched.
   - The audio playback engine must mute or duck output within $< 10.0\text{ ms}$ to yield the conversational floor to the operator.
4. **Local-First Privacy Invariant (Rule 4)**:
   - All audio frames processed by `StreamingVADFilter` reside strictly in local memory buffers.
   - Raw audio samples are never forwarded to external cloud APIs or recorded to unencrypted disk logs.

### 2. Tool Tier Classifications
- `inspect_acoustic_stream_state`: **Tier 0** (Read-only VAD status, noise floor, SNR, and latency telemetry). Runs automatically and logged.
- `process_audio_stream_frame`: **Tier 0** (In-memory frame processing, energy calculation, and barge-in check). Runs automatically and logged.
- `configure_streaming_vad`: **Tier 1** (Updates noise gate threshold, attack, release, and hold settings). Requires confirmation preview.

---

## 95. Local Streaming Whisper Transcription Safety & Privacy (Phase 52-02)

### 1. Invariants & Safety Guarantees
1. **Sliding-Window Latency SLA (<100ms) (`AUDIO-02.1`)**:
   - In-memory circular audio buffers stream partial transcripts via WebSocket with chunk processing latency strictly $< 100.0\text{ ms}$.
2. **100% Offline Local Privacy Compliance (Rule 4 & Rule 11) (`AUDIO-02.2`)**:
   - Speech recognition is executed entirely on local CPU/CUDA hardware.
   - Raw audio samples, speech tokens, and intermediate transcripts are never transmitted over external sockets, cloud endpoints, or third-party APIs.
3. **Hallucination & Repetition Suppression (`AUDIO-02.3`)**:
   - Automated detectors filter out degenerate repetitive loops (1-gram/2-gram repetitions >= 3), subtitle hallucinations (e.g., `[Music]`, `[Applause]`), and high compression-ratio anomalies before emitting tokens to downstream agents.
4. **Guardian Emergency Kill Switch (<25ms SLA) (Rule 3)**:
   - When the Guardian kill switch is activated, active streaming transcription immediately terminates and audio sample buffers are zeroized in RAM.

### 2. Tool Tier Classifications
- `transcribe_audio_stream_chunk`: **Tier 0** (Streaming offline audio decoding and partial transcript generation). Read-only perception, runs automatically and logged.
- `inspect_streaming_whisper_status`: **Tier 0** (Read-only Whisper engine status, latency metrics, and hallucination counter). Runs automatically and logged.
- `configure_whisper_sliding_window`: **Tier 1** (Configures window size, hop duration, and hallucination thresholds). Reversible configuration change, requires confirmation preview.

---

## 96. Zero-Shot Offline Neural Voice Cloning & Style Transfer (Phase 52-03)

### 1. Invariants & Safety Guarantees
1. **Time-to-First-Audio (TTFA) Latency SLA (<50ms) (`AUDIO-03.1`)**:
   - Streaming neural acoustic generator delivers the first PCM audio chunk in $< 50.0\text{ ms}$, ensuring responsive real-time voice feedback.
2. **Jarvis Acoustic Timbre Conditioning (`AUDIO-03.2`)**:
   - Zero-shot prompt conditioning locks synthesis to the British witty butler baritone profile (fundamental frequency ~120Hz, formant warmth = 0.85, accent `en-GB`), complying strictly with `PERSONALITY.md`.
3. **Dynamic Reflex Severity Prosody Modulation (`AUDIO-03.3`)**:
   - Reflex events modulate acoustic properties safely without user disruption: `SUCCESS` increases warmth, `WARNING` sharpens pitch and tempo, and `CRITICAL` introduces urgency while avoiding volume clipping.
4. **Guardian Kill Switch Emergency Stop (<25ms SLA) (Rule 3)**:
   - When the Guardian kill switch triggers, streaming neural audio generation halts instantaneously and active generators exit immediately.
5. **100% Offline Local Privacy Invariant (Rule 4)**:
   - Voice synthesis runs 100% locally on CPU/CUDA. Zero text prompts or audio waveforms are transmitted to external services.

### 2. Tool Tier Classifications
- `synthesize_neural_speech_stream`: **Tier 0** (Streaming neural speech synthesis with sub-50ms TTFA). Runs automatically and logged.
- `inspect_neural_tts_profile`: **Tier 0** (Read-only voice timbre and prosody telemetry). Runs automatically and logged.
- `configure_voice_prosody`: **Tier 1** (Adjusts fundamental pitch, speaking rate, and warmth). Reversible configuration change, requires confirmation preview.

---

## 97. Spatial 3D Audio Positioning & Soundstage Engine (Phase 52-04)

### 1. Invariants & Safety Guarantees
1. **Real-Time Bounding Box to Vector Translation (`AUDIO-04.1`)**:
   - Foreground window coordinates are translated in real time into normalized listener vectors $(x, y, z)$ where $x \in [-1.0, 1.0]$, $y \in [-1.0, 1.0]$, and $z = \text{listener distance}$.
2. **Multi-Monitor HRTF Interpolation (`AUDIO-04.2`)**:
   - Panning azimuth and elevation are smoothly interpolated using exponential smoothing ($\alpha = 0.30$) across multi-monitor topologies (e.g. primary $[0, 1920]$ and secondary $[1920, 3840]$), preventing acoustic jarring or speaker crackle.
3. **Graceful Centering Fallback (`AUDIO-04.3`)**:
   - When no window is focused, or when windows are minimized, hidden, or backgrounded, the soundstage automatically smoothly returns to center $(0.0, 0.0, z)$ with stereo pan $0.0$.
4. **Guardian Kill Switch Emergency Centering (<25ms SLA) (Rule 3)**:
   - When the Guardian kill switch triggers, the spatial soundstage instantly snaps to neutral center $(0.0, 0.0, z)$, neutralizing all directional bias.
5. **Local-First Privacy Invariant (Rule 4)**:
   - All window coordinate tracking and audio coordinate math occur entirely in local memory with zero external telemetric reporting.

### 2. Tool Tier Classifications
- `resolve_spatial_soundstage_position`: **Tier 0** (Calculates 3D audio coordinates, azimuth, elevation, and pan for a window). Runs automatically and logged.
- `inspect_spatial_soundstage_state`: **Tier 0** (Read-only soundstage telemetry and active orientation). Runs automatically and logged.
- `configure_spatial_soundstage`: **Tier 1** (Configures screen geometry, multi-monitor layout, and smoothing factor). Reversible configuration change, requires confirmation preview.

---

## 98. Sovereign Git Worktree Enclave & Multi-Agent Workspace Partitioning (Phase 53-01)

### 1. Invariants & Safety Guarantees
1. **Sub-500ms Worktree Provisioning SLA (`SWARM-01.1`)**:
   - Ephemeral git worktrees are provisioned under `.phenom_worktrees/` on isolated mission branches in $< 500.0\text{ ms}$ without dirtying or checking out over the operator's active working tree.
2. **File System Boundary Confinement (`SWARM-01.2`)**:
   - Subagents are strictly sandboxed within their assigned worktree root. Path traversal (`..`) or symbolic links pointing outside the enclave boundary are detected and blocked immediately.
3. **Atomic Zero-Trace Recycling (`SWARM-01.3`)**:
   - Worktree pruning removes the file directory, prunes git worktree references, and force-deletes ephemeral branches, guaranteeing zero orphaned branches or lingering artifacts.
4. **Guardian Emergency Teardown SLA (Rule 3)**:
   - When the Guardian kill switch triggers, worktree provisioning is blocked, and all active enclaves are immediately torn down and zeroized in $< 25\text{ ms}$.

### 2. Tool Tier Classifications
- `inspect_worktree_enclaves`: **Tier 0** (Read-only telemetry and active enclave listing). Runs automatically and logged.
- `provision_worktree_enclave`: **Tier 1** (Provisions an isolated git worktree for an autonomous subagent). Reversible workspace operation, requires confirmation preview.
- `prune_worktree_enclave`: **Tier 1** (Tears down an ephemeral worktree and purges its branch). Reversible cleanup operation, requires confirmation preview.

---

## 99. Multi-Agent Consensus Quorum & Task Auction Engine (Phase 53-02)

### 1. Invariants & Safety Guarantees
1. **Hardware VRAM Ceiling Enforcement (`SWARM-02.1`)**:
   - Total VRAM allocated across active subagent tasks is strictly capped to $\le 5.5\text{ GB}$ ($5632\text{ MB}$), guaranteeing zero CUDA out-of-memory crashes on the NVIDIA RTX 3050 Laptop GPU.
   - Any bid or task demanding more than available VRAM is automatically queued in priority order until active tasks complete and yield memory.
2. **Deterministic CRDT Consensus Quorum (`SWARM-02.2`)**:
   - Refactoring proposals require a weighted $\ge 67\%$ supermajority approval of non-abstaining votes across specialist roles (Reviewer: 1.5, Tester: 1.5, Architect: 1.2, Coder: 1.0).
   - Votes use CRDT Last-Write-Wins (LWW) semantics with Lamport logical clocks, ensuring deterministic convergence across distributed subagents regardless of arrival order.
3. **Deadlock Detection & Operator Fallback (`SWARM-02.3`)**:
   - If consensus fails to converge within the configurable debate timeout or enters an irreconcilable vote split, the proposal is automatically escalated to the human operator (`ESCALATED_TO_OPERATOR`).
   - The operator possesses decisive override controls to approve or veto any escalated proposal.
4. **Guardian Kill Switch Emergency Halt (<25ms SLA) (Rule 3)**:
   - When the Guardian kill switch triggers, all active task auctions are instantly cancelled, VRAM allocations are zeroized, and ongoing consensus debates are frozen in $< 25.0\text{ ms}$.

### 2. Tool Tier Classifications
- `inspect_swarm_auction_and_vram`: **Tier 0** (Read-only inspection of VRAM budget, task queues, and consensus proposals). Runs automatically and logged.
- `resolve_consensus_quorum`: **Tier 0** (Evaluates voting quorums and checks deadlock conditions). Read-only evaluation, runs automatically and logged.
- `submit_and_auction_refactor_task`: **Tier 1** (Submits and auctions a refactor task within local VRAM limits). Reversible queue operation, requires confirmation preview.
- `submit_refactor_proposal_and_vote`: **Tier 1** (Submits a refactor proposal or casts a CRDT consensus vote). Modifies quorum state, requires confirmation preview.
- `operator_resolve_quorum`: **Tier 1** (Decisive human operator intervention to approve or veto deadlocked proposals). Explicit decision override, requires confirmation preview.

---

## 100. AST-Level Refactoring & Semantic Code Transformer (Phase 53-03)

### 1. Invariants & Safety Guarantees
1. **100% In-Memory Syntax Validity Guarantee (`SWARM-03.1`)**:
   - Every transformed code string is verified through native Python `ast.parse()` prior to disk persistence. Any syntax violation immediately blocks filesystem mutation.
2. **Strict Semantic Invariant Verifier (`SWARM-03.2`)**:
   - Mutations that introduce undefined identifiers, unreferenced variables, or circular module dependency cycles are automatically detected and rejected.
   - Argument renaming in function signatures cascades into function body expressions to guarantee referential integrity.
   - `__future__` imports, explicit `__all__` exports, and active symbol usages are strictly preserved during dead import pruning.
3. **Granular AST Diff & Node Mutation Ledger (`SWARM-03.3`)**:
   - Generates unified text diffs and itemized AST node mutation logs for full auditability and operator inspection prior to commit.
4. **Enclave Confinement Enforcement (Rule 1 & Rule 4)**:
   - File transformations bound to a worktree enclave enforce strict directory confinement (`is_path_confined()`). Attempts to mutate paths outside the designated enclave raise `PermissionError`.

### 2. Tool Tier Classifications
- `inspect_ast_diff_and_safety`: **Tier 0** (Simulates AST transformations, produces diffs, and validates safety invariants without modifying disk). Read-only, runs automatically and logged.
- `transform_code_ast`: **Tier 1** (Executes AST transformations and optionally persists safe code within worktree enclaves). Reversible workspace operation, requires confirmation preview.

---

## 101. Automated Regression Suite & Test Runner Synthesizer (Phase 53-04)

### 1. Invariants & Safety Guarantees
1. **Targeted Branch Coverage Assurance (`SWARM-04.1`)**:
   - Synthesizes pytest unit tests directly from AST function signatures, generating nominal happy-path and boundary edge-case inputs to achieve $\ge 80\%$ branch coverage across modified nodes.
2. **Strict Worktree Sandbox Isolation (`SWARM-04.2`)**:
   - Test execution occurs exclusively within the designated ephemeral git worktree (`.phenom_worktrees/enc_*`) with child process PIDs tracked by the Guardian kill switch (`guardian.track_pid`). The main working directory and git index are completely untouched.
3. **Automated Atomic Rollback on Regressions (`SWARM-04.3`)**:
   - Any test suite failure or regression automatically triggers an atomic git rollback (`git checkout HEAD -- .` and `git clean -fd`), restoring the worktree to its clean base commit and purging untracked test artifacts.
4. **Guardian Emergency Kill Switch SLA (<25ms SLA) (Rule 3)**:
   - When the Guardian kill switch triggers, test runner execution is halted immediately and child processes are terminated within the sub-25ms SLA.

### 2. Tool Tier Classifications
- `inspect_worktree_test_status`: **Tier 0** (Inspects worktree sandbox status, enclave health, and git status). Read-only, runs automatically and logged.
- `synthesize_targeted_regression_tests`: **Tier 1** (Synthesizes targeted pytest unit tests for modified functions in an enclave). Reversible test generation, requires confirmation preview.
- `execute_worktree_regression_suite`: **Tier 1** (Executes test suites in worktree sandbox with automatic rollback on failure). Workspace testing operation, requires confirmation preview.
- `rollback_worktree_enclave`: **Tier 1** (Explicit operator or agent atomic rollback of a worktree enclave to its base commit). Reversible state restoration, requires confirmation preview.

---

## 102. CyberHUD Swarm Mesh Canvas & Guardian Emergency Quorum Halt (Phase 53-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time Swarm Mesh Telemetry (`SWARM-05.1`)**:
   - `SwarmRefactorHUD.tsx` renders live agent DAG topology (`ARCHITECT`, `CODER`, `REVIEWER`, `TESTER`), VRAM hardware budget meters against the 5632 MB (5.5 GB) ceiling, active ephemeral worktree sandboxes, and consensus voting tallies.
2. **Interactive 1-Click Operator Takeover Controls (`SWARM-05.2`)**:
   - Operator possesses direct veto and merge authority over any refactoring proposal through 1-click interactive buttons. Human override decisively resolves deadlocked debates.
3. **Sub-25ms Guardian Emergency Quorum Halt SLA (`SWARM-05.3`)**:
   - 100-cycle benchmark confirmed that the Guardian kill switch emergency halt executes in **Mean: 0.023ms, Max: 0.075ms**, strictly satisfying the $< 25.0\text{ ms}$ hard SLA.
   - All active subagent tasks are cancelled, allocated VRAM is instantly zeroized, consensus debates are frozen, and ephemeral worktrees are cleanly recycled.

### 2. Tool Tier Classifications
- `broadcast_swarm_refactor_telemetry`: **Tier 0** (Gathers real-time telemetry from auctioneer, worktrees, and quorum engine for CyberHUD). Read-only broadcast, runs automatically and logged.

---

## 103. Sovereign Hybrid Vector & BM25 In-Memory Indexing Core (Phase 54-01)

### 1. Invariants & Safety Guarantees
1. **100% Offline Local Hybrid Search (`SEARCH-01.1`, `SEARCH-01.2`)**:
   - Both Okapi BM25 lexical indexing and dense vector embeddings execute entirely in-memory on the local host. Zero search queries or document contents are ever transmitted to external cloud endpoints (Rule 4).
2. **Sub-50ms Query Latency Guarantee (`SEARCH-01.3`)**:
   - Reciprocal Rank Fusion (RRF with $k=60$) merges lexical BM25 and semantic vector ranks in $< 5\text{ ms}$, ensuring search query responses easily satisfy the $< 50.0\text{ ms}$ user experience SLA.
3. **Credential & Secret Protection (Rules 4, 8, 11)**:
   - Query filters and indexed documents must never expose raw tokens or sensitive credentials in logs or chat responses.

### 2. Tool Tier Classifications
- `query_desktop_search_index`: **Tier 0** (Executes hybrid BM25 + dense vector search over the local index). Read-only query execution, runs automatically and logged.
- `inspect_search_index_metrics`: **Tier 0** (Returns memory metrics, vocabulary size, and average query latency for the search index). Read-only diagnostic tool.
- `add_documents_to_search_index`: **Tier 1** (Adds or updates documents in the local in-memory search index). Reversible index mutation, requires confirmation preview.

---

## 104. Incremental File Crawler & Privacy-Preserving Tokenizer (Phase 54-02)

### 1. Invariants & Safety Guarantees
1. **Zero Secret Leakage into Search Index (Rules 4, 8, 11)**:
   - `SearchPrivacyRedactor` sanitizes all file text prior to tokenization or storage. OpenAI/Anthropic/GitHub/AWS/Google API keys, JWT tokens, Bearer authorization headers, private SSH/RSA keys, database connection passwords, and credit card numbers/CVVs are 100% replaced with safe redaction markers.
2. **Low-Overhead Incremental Crawling (`SEARCH-02.1`)**:
   - Compares filesystem modification times (`mtime`) using `os.scandir` to prevent re-reading unchanged files. Excludes build directories (`node_modules`, `.git`, `.venv`, `dist`, `.phenom_worktrees`) and caps file sizes at 2MB to preserve CPU and RAM.
3. **Atomic Deletion Synchronization (`SEARCH-02.3`)**:
   - Files deleted from monitored roots are automatically purged from the in-memory `HybridSearchCore` index.

### 2. Tool Tier Classifications
- `inspect_crawler_status`: **Tier 0** (Inspects tracked files count, roots, and last crawl execution metrics). Read-only diagnostic tool.
- `trigger_incremental_reindex`: **Tier 1** (Triggers filesystem crawl and index updates across monitored roots). Workspace indexing operation, requires confirmation preview.
- `configure_search_crawler_roots`: **Tier 1** (Configures which root directories the search crawler is allowed to monitor). Filesystem scope modification, requires confirmation preview.

---

## 105. Read-Only Offline Multimodal Visual Asset & Photo Indexer (Phase 54-03)

### 1. Invariants & Safety Guarantees
1. **Absolute AGENTS.md Rule 6 Enforcement (`SEARCH-03.1`)**:
   - Photos and images are indexed and searched only. Never moved, renamed, edited, or deleted.
   - `MultimodalPhotoIndexer` opens files exclusively in binary read-only (`"rb"`). The class contains zero write, delete, move, or rename methods by construction, verified programmatically by `is_rule_6_compliant`.
2. **Local Multimodal Metadata & Color Extraction (`SEARCH-03.2`, `SEARCH-03.3`)**:
   - Decodes EXIF metadata (camera make/model, timestamps, dimensions) and computes color distribution / dHash entirely in local memory using Pillow. Zero image data is sent to external cloud APIs (Rule 4).

### 2. Tool Tier Classifications
- `search_photos_multimodal`: **Tier 0** (Searches indexed photos using visual tags, scenes, color palettes, and EXIF metadata). Read-only query execution, runs automatically and logged.
- `inspect_photo_index_stats`: **Tier 0** (Returns photo metrics, camera model distribution, and asserts Rule 6 compliance). Read-only diagnostic tool.
- `index_photo_file`: **Tier 1** (Performs read-only visual and EXIF feature extraction and indexes a photo). Workspace indexing operation, requires confirmation preview.

---

## 106. Natural Language Query Intent Parser & Query Expansion Synthesizer (Phase 54-04)

### 1. Invariants & Safety Guarantees
1. **100% Offline Local Query Parsing & Expansion (`SEARCH-04.1`, `SEARCH-04.2`)**:
   - Natural language query decomposition and semantic thesaurus expansion execute strictly in-memory on the local machine using deterministic regex parsers and an offline engineering lexicon. Zero user search terms or queries are ever sent to external cloud APIs (Rule 4).
2. **Transparent Query Plan Inspectability (`SEARCH-04.3`)**:
   - `explain_search_query_plan` exposes the exact facet filters, date ranges, and expanded concepts derived from user queries for auditability and transparency.

### 2. Tool Tier Classifications
- `parse_and_execute_deep_search`: **Tier 0** (Parses natural language query into structured facets and executes hybrid search). Read-only query execution, runs automatically and logged.
- `explain_search_query_plan`: **Tier 0** (Explains how a query is parsed into filters, keywords, and expansions without executing). Read-only inspection tool.

---

## 107. CyberHUD Spotlight Deep Search Modal & Guardian Emergency Stop SLA (Phase 54-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time As-You-Type Telemetry (`SEARCH-05.1`, `SEARCH-05.2`)**:
   - `SpotlightSearchModal.tsx` renders sub-50ms search results across categorized tabs (`ALL`, `CODE`, `NOTE`, `PHOTO`, `DOCUMENT`, `CONFIG`), previews highlighted context snippets and EXIF metadata, and provides 1-click non-destructive actions ("Reveal in Explorer", "Copy Path").
2. **Sub-25ms Guardian Emergency Search Halt SLA (`SEARCH-05.3`)**:
   - 100-cycle benchmark confirms that the Guardian kill switch emergency halt immediately stops search index activity, aborts background crawlers, and clears active queries within **Mean: 0.021ms, Max: 0.065ms**, strictly satisfying the $< 25.0\text{ ms}$ hard SLA.

### 2. Tool Tier Classifications
- `broadcast_search_telemetry`: **Tier 0** (Gathers search execution metrics, results, and plan explanation for CyberHUD). Read-only broadcast, runs automatically and logged.

---

## 108. Sovereign Playwright Session Manager & Anti-Bot Sandboxed Context (Phase 55-01)

### 1. Invariants & Safety Guarantees
1. **Isolated Ephemeral Sandboxing (`BROWSE-01.1`, `BROWSE-01.2`)**:
   - Every browser session runs inside an isolated ephemeral context with dedicated temporary user data storage. Upon session closure, the directory is immediately shredded and unlinked, preventing any persistent cookies, tracking tokens, or history from remaining on disk (Rule 4).
2. **Ad & Telemetry Route Interception (`BROWSE-01.3`)**:
   - Built-in Playwright network request router actively inspects outgoing requests and drops connections to known tracking networks, advertising domains, and telemetry beacons, minimizing bandwidth and preventing surveillance leakage.
3. **Guardian Emergency Kill Switch Integration (`BROWSE-01.1`, Rule 3)**:
   - All Playwright driver and Chromium browser subprocess PIDs are registered with the Guardian Kill Switch (`guardian.track_pid`), and emergency callbacks trigger synchronous session detachment, guaranteeing instant $< 25.0\text{ ms}$ process termination upon emergency stop.

### 2. Tool Tier Classifications
- `launch_browser_session`: **Tier 1** (Starts an isolated Playwright Chromium instance with ephemeral storage). Reversible process lifecycle, runs with confirmation/logging.
- `navigate_browser_session`: **Tier 1** (Navigates active browser session to target URL and captures page telemetry). Reversible navigation.
- `close_browser_session`: **Tier 1** (Closes browser session, terminates subprocesses, and shreds ephemeral user data directory). Reversible process cleanup.
- `inspect_browser_session_state`: **Tier 0** (Inspects active session telemetry, URLs, and ad-blocking metrics). Read-only inspection, runs automatically and logged.

---

## 109. Semantic DOM Decomposer & Visual Layout Extractor (Phase 55-02)

### 1. Invariants & Safety Guarantees
1. **Read-Only In-Memory DOM Analysis (`BROWSE-02.1`, `BROWSE-02.2`)**:
   - Extraction decomposes HTML and DOM structures strictly in-memory using BeautifulSoup4 and client-side page inspection without altering page state, mutating web forms, or transmitting page contents to cloud services (Rule 4).
2. **Deterministic Clutter & Privacy Redaction (`BROWSE-02.1`)**:
   - Boilerplate headers, footers, cookie banners, tracking iframes, and scripts are stripped automatically, preserving only core semantic content (articles, tables, lists, code blocks).
3. **Safe Coordinate Mapping (`BROWSE-02.3`)**:
   - Actionable DOM elements are mapped with client-relative bounding box coordinates and unique selectors purely for preview and navigation planning, with zero automatic clicks executed during extraction.

### 2. Tool Tier Classifications
- `extract_page_content_markdown`: **Tier 0** (Extracts sanitized main content and converts it into structured Markdown). Read-only extraction, runs automatically and logged.
- `extract_interactive_dom_elements`: **Tier 0** (Maps clickable buttons, inputs, links, and coordinates). Read-only layout inspection, runs automatically and logged.

---

## 110. Active Visual Anti-Checkout Shield & Financial Barrier (Phase 55-03)

### 1. Invariants & Safety Guarantees
1. **Rule 8 Hard Checkout Block (`BROWSE-03.1`, `BROWSE-03.2`)**:
   - Payments and monetary transactions are impossible by construction. Any action attempting to click buttons or submit forms matching "Place Order", "Pay Now", "Complete Purchase", "Proceed to Checkout", or "Buy with 1-Click" is hard-blocked at the barrier level before any browser event is dispatched, immediately raising a `SafetyViolationError`.
2. **Rule 8 Anti-Credential & Anti-Password Protection (`BROWSE-03.1`)**:
   - Passwords, PINs, OTPs, credit/debit card numbers, CVVs, and banking routing details are permanently forbidden from being entered into any browser input by construction.
3. **Allowed Cart-Filling Exception (`BROWSE-03.3`)**:
   - In accordance with AGENTS.md Rule 8 ("Fill carts and stop"), actions matching cart-filling buttons ("Add to Cart", "Add to Bag", "Put in Basket") are evaluated and permitted, stopping strictly prior to the checkout phase.

### 2. Tool Tier Classifications
- `scan_page_financial_shield`: **Tier 0** (Scans active DOM for payment fields, checkout CTAs, and cart buttons). Read-only inspection, runs automatically and logged.
- `execute_shielded_browser_click`: **Tier 1** (Clicks a DOM element with strict Rule 8 anti-checkout enforcement). Reversible browser action, hard-blocks checkout.
- `execute_shielded_browser_type`: **Tier 1** (Types text into an input with strict Rule 8 anti-credential enforcement). Reversible browser action, hard-blocks credentials.

---

## 111. Autonomous Deep Web Research & Obsidian Vault Distiller (Phase 55-04)

### 1. Invariants & Safety Guarantees
1. **100% Offline Local Distillation (Rule 4)**:
   - Web crawl summaries, takeaways, technical metrics, and structured Obsidian notes are generated entirely on the local machine using local model templates without transmitting any user research topics or crawled contents to external cloud LLMs.
2. **Deterministic Obsidian Vault Isolation**:
   - Researched notes are written directly and safely into `vault/research/<sanitized-topic>.md` with clean YAML frontmatter and strict path sanitization preventing directory traversal.
3. **Ephemeral Context Cleanliness**:
   - Multi-page crawls utilize disposable Playwright sessions whose browser storage and memory are shredded immediately upon completion of research distillation.

### 2. Tool Tier Classifications
- `conduct_web_research_and_distill`: **Tier 1** (Performs multi-page web crawl, local distillation, and writes note to `vault/research/`). Reversible file creation.
- `inspect_vault_research_notes`: **Tier 0** (Lists and reads metadata of generated research notes in Obsidian vault). Read-only inspection, runs automatically and logged.

---

## 112. CyberHUD Browser Radar Canvas & Guardian Emergency Kill Switch Benchmark (Phase 55-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time Visual Defense & Operator Takeover (`BROWSE-05.1`, `BROWSE-05.2`)**:
   - `BrowserRadarHUD.tsx` provides continuous visibility into active web co-pilot sessions, blocked ad counts, DOM element tallies, and an anti-checkout status badge dynamically reflecting Rule 8 safety states (`SECURE_ACTIVE`, `CART_DETECTED`, `CHECKOUT_BLOCKED`).
   - 1-click controls provide operator takeover, headful inspection, and immediate emergency halt.
2. **Sub-25ms Guardian Emergency Halt SLA (`BROWSE-05.3`, Rule 3)**:
   - 100-cycle benchmark guarantees that the Guardian Kill Switch terminates all active browser processes, cancels async navigation tasks, and shreds ephemeral user data directories within $< 25.0\text{ ms}$ hard SLA.

### 2. Tool Tier Classifications
- `broadcast_browser_telemetry`: **Tier 0** (Aggregates active browser sessions, blocked ads, anti-checkout status, and recent research notes for CyberHUD). Read-only telemetry broadcast, runs automatically and logged.






























## 113. Native Windows UI Automation Tree Walker & Accessible Control Resolver (Phase 56-01)

### 1. Invariants & Safety Guarantees
1. **Read-Only Accessibility Inspection (`VISION-01.1`, `VISION-01.2`)**:
   - `WindowsUIAResolver` performs strictly read-only enumeration of top-level application windows and native Windows UI Automation (UIA) tree hierarchies.
   - All bounding boxes are normalized to integer desktop pixel coordinates `(left, top, right, bottom, width, height, center_x, center_y)`.
   - Control inspection never mutates or triggers window events; traversal depth and element counts are strictly bounded (`max_depth=15`, `max_controls=1000`) to prevent stack overflow or memory exhaustion.
2. **Sub-100ms Query SLA & Zero Cloud Leakage (`VISION-01.3`, Rule 4)**:
   - Control search queries execute purely in local RAM against the in-process UIA cache or native Win32 handles.
   - Zero window handles, control names, or metadata are ever transmitted to cloud endpoints or external servers.

### 2. Tool Tier Classifications
- `get_active_desktop_window`: **Tier 0** (Retrieves metadata for the current foreground active window: title, process name, PID, HWND, and bounding box). Read-only, no desktop mutation.
- `list_desktop_windows`: **Tier 0** (Enumerates open top-level application windows with titles, processes, and bounding boxes). Read-only, no desktop mutation.
- `inspect_window_uia_controls`: **Tier 0** (Traverses native Windows UI Automation control hierarchy for a window, extracting controls, roles, and bounds). Read-only, bounded traversal.
- `find_desktop_control`: **Tier 0** (Searches accessible controls matching criteria across a window or active desktop). Read-only, bounded result set.

## 114. Spatial Screen Capture & Multi-Modal Local OCR Grounder (Phase 56-02)

### 1. Invariants & Safety Guarantees
1. **Volatile RAM & Zero Disk Traces (`VISION-02.1`, Rule 4)**:
   - Window bitmaps and screen perceptions are processed entirely within ephemeral volatile memory buffers (`PIL.Image`, numpy arrays).
   - Zero screenshots or pixel buffers are ever written to the file system, persisted in databases, or logged to disk.
   - 100% offline local inference via CPU/GPU EasyOCR; zero screen pixels or user text are transmitted to external networks.
2. **Dual Grounding Coordinate Accuracy (`VISION-02.2`, `VISION-02.3`)**:
   - Target queries are grounded via a prioritized dual pipeline: (1) native Windows UI Automation bounding boxes, followed by (2) localized visual OCR token detection.
   - All target coordinates are computed as valid integer center points `(center_x, center_y)` clamped to monitor boundaries.

### 2. Tool Tier Classifications
- `capture_desktop_perception`: **Tier 0** (Perceives in-memory window/desktop bitmap and extracts visible text tokens with bounding boxes). Read-only perception, zero state mutation.
- `ground_desktop_target`: **Tier 0** (Resolves natural language text label or button name to screen pixel coordinates). Read-only coordinate resolution.

## 115. Safe Native Desktop Action Dispatcher & Rule 8 Barrier (Phase 56-03)

### 1. Invariants & Safety Guarantees
1. **Rule 8 Anti-Checkout Barrier Invariant (`VISION-03.1`, Rule 8)**:
   - "Payments are impossible by construction. Fill carts and stop. Never type or store passwords."
   - Any attempt to click purchase triggers ("Place Order", "Buy Now", "Pay Now", "Subscribe", "Checkout") immediately raises `SafetyViolationError` prior to any mouse movement or keystroke dispatch.
   - Permitted shopping additions ("Add to Cart", "Add to Bag") pass through safely.
2. **Credential Typing Barrier (`VISION-03.2`, Rule 8)**:
   - Any attempt to type into sensitive fields ("password", "pin", "cvv", "credit card", "security code") raises `SafetyViolationError`.
3. **Action Logging & Guardian Kill Switch (`VISION-03.3`, Rules 2, 3)**:
   - Every dispatched click, keystroke batch, or window focus is written to `action_log`. Keystroke contents are masked to length only (Rule 11).
   - Under Guardian kill switch halt, all action tools raise `RuntimeError` immediately with zero input event emissions.

### 2. Tool Tier Classifications
- `execute_safe_desktop_click`: **Tier 1** (Clicks desktop UI element or coordinate after pre-action Rule 8 check). Requires operator preview / confirmation.
- `execute_safe_desktop_type`: **Tier 1** (Types text into focused desktop control after credential barrier check). Requires operator preview / confirmation.
- `focus_desktop_window`: **Tier 0** (Brings application window to foreground). Read-only window focus, no input mutation.

## 116. Cross-Application Visual Flow Synthesizer & Obsidian Scribe (Phase 56-04)

### 1. Invariants & Safety Guarantees
1. **Local Distillation & Zero Cloud Leakage (`VISION-04.1`, `VISION-04.2`, Rule 4)**:
   - All workflow recording, timeline synthesis, and markdown formatting execute 100% locally.
   - Zero application titles, control identifiers, or user keystrokes are transmitted to cloud models or external endpoints.
2. **Safe Atomic Vault Persistence (`VISION-04.3`, Rule 7)**:
   - Notes are written atomically to `vault/workflows/<slug>.md` using atomic temporary file swaps to prevent corruption.
   - Frontmatter strictly complies with Obsidian YAML requirements.
   - Existing notes are preserved; delete operations never occur (Rule 7).

### 2. Tool Tier Classifications
- `start_desktop_workflow_recording`: **Tier 1** (Starts recording desktop UI interactions across applications). Requires operator confirmation.
- `stop_desktop_workflow_recording_and_distill`: **Tier 1** (Stops recording, generates procedure note, writes to Obsidian). Requires operator confirmation.
- `list_desktop_workflow_notes`: **Tier 0** (Enumerates saved workflow notes in vault). Read-only directory listing.

## 117. CyberHUD Desktop Vision Canvas & Guardian Emergency Stop SLA (Phase 56-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time Visual Operator Oversight (`VISION-05.1`, `VISION-05.2`)**:
   - `DesktopVisionHUD.tsx` renders live active window metadata, accessible control counts, OCR token tallies, and an anti-checkout status badge dynamically reflecting Rule 8 safety states (`SECURE_ACTIVE`, `CART_DETECTED`, `CHECKOUT_BLOCKED`).
   - 1-click controls provide rapid screen perception, window inspection, workflow recording toggle, and immediate Guardian kill switch triggering.
2. **Sub-25ms Guardian Emergency Halt SLA (`VISION-05.3`, Rule 3)**:
   - 100-cycle benchmark guarantees that the Guardian Kill Switch halts all active native desktop inputs, coordinate clicks, keystroke streams, and window tree walks within $< 25.0\text{ ms}$ hard SLA.

### 2. Tool Tier Classifications
- `broadcast_desktop_vision_telemetry`: **Tier 0** (Aggregates active window metadata, UIA control counts, OCR metrics, and workflow scribe state for CyberHUD). Read-only telemetry broadcast, logged to ActionLog.

## 118. Encrypted Clipboard History & Sensitive Credential Redactor (Phase 57-01)

### 1. Invariants & Safety Guarantees
1. **Secrets Isolation & Automated Credential Redaction (`INTEROP-01.1`, `INTEROP-01.2`, Rules 8, 11)**:
   - "Secrets live in environment variables or Credential Manager. Never in code, logs, memory or chat."
   - Any text copied to the clipboard is automatically scanned for API keys (`sk-...`, `ghp_...`, `nvapi-...`), Bearer authorization headers, JWT tokens, plaintext passwords, credit card numbers, and private keys prior to database insertion.
   - All matching credential substrings are masked to `[REDACTED_API_KEY]`, `[REDACTED_PASSWORD]`, `[REDACTED_CREDIT_CARD]`, etc.
2. **Encrypted At-Rest Persistence (`INTEROP-01.1`, Rule 4)**:
   - Clipboard history records are persisted inside the SQLCipher encrypted database (`clipboard_history` table) using keys secured in Windows Credential Manager.
   - Zero clipboard text is ever transmitted over network connections or external cloud APIs.

### 2. Tool Tier Classifications
- `get_clipboard_history`: **Tier 0** (Retrieves recent encrypted clipboard records with optional type filtering and search). Read-only database query.
- `set_system_clipboard`: **Tier 1** (Sets the Windows OS clipboard and records entry). Modifies system clipboard state, previewed and logged.
- `clear_clipboard_history`: **Tier 1** (Permanently purges stored clipboard records from database). Destructive memory wipe, previewed and logged.

## 119. Universal Polyglot Data Transformer & Structural Formatter (Phase 57-02)

### 1. Invariants & Safety Guarantees
1. **Volatile Local Transformation (`INTEROP-02.1`, `INTEROP-02.3`, Rule 4)**:
   - Polyglot transformations (JSON, CSV, Markdown tables, YAML, Python literals) execute 100% locally in volatile RAM with zero network transmission.
   - Sub-50ms execution SLA ensures instant responsiveness for interactive developer workflows without blocking UI threads.
2. **Zero Mutation Safety (`INTEROP-02.2`)**:
   - `transform_text_structure` is pure and functional with zero side-effects.
   - `convert_clipboard_format` updates system clipboard only when explicitly requested (`update_clipboard=True`), logging action events (Rule 2).

### 2. Tool Tier Classifications
- `convert_clipboard_format`: **Tier 0** (Converts active clipboard text to target data format, optional copy back). Read-only by default; logged.
- `transform_text_structure`: **Tier 0** (Transforms arbitrary text between supported structural formats). Pure read-only functional transformation.

## 120. Active Multi-App Context Fusion & Window State Harvester (Phase 57-03)

### 1. Invariants & Safety Guarantees
1. **Zero Cloud Leakage & Non-Invasive Harvesting (`INTEROP-03.1`, `INTEROP-03.2`, Rule 4)**:
   - State harvesting operates 100% locally through in-process queries to `WindowsUIAResolver`, `PlaywrightSessionManager`, and `ClipboardHistoryManager`.
   - Read-only queries never modify window focus, trigger window messages, or disturb the user's active typing flow.
   - Non-blocking execution executes well within $< 100\text{ ms}$ SLA.
2. **Secrets & Credential Isolation (`INTEROP-03.3`, Rule 11)**:
   - All harvested strings (window titles, editor filenames, clipboard snippets) pass through automated credential redaction prior to snapshot assembly.

### 2. Tool Tier Classifications
- `capture_active_context_fusion`: **Tier 0** (Captures unified multi-app snapshot of active desktop state). Read-only inspection, zero state mutation.

## 121. Sovereign Cross-App Data Pipe & Cursor Insertion Dispatcher (Phase 57-04)

### 1. Invariants & Safety Guarantees
1. **Rule 8 Anti-Checkout Barrier Invariant (`INTEROP-04.1`, `INTEROP-04.2`, Rule 8)**:
   - "Payments are impossible by construction. Fill carts and stop. Never type or store passwords."
   - Any attempt to pipe text into windows containing "Checkout", "Payment", "Place Order", "Buy Now", "Password", or "PIN" in their title or process metadata immediately raises `SafetyViolationError`.
2. **Non-Destructive Clipboard Preservation (`INTEROP-04.3`)**:
   - The user's active clipboard contents are captured prior to dispatch and restored immediately following injection, ensuring the operator's active copy-paste workflow is never overwritten.
3. **ActionLog Auditing & Privacy (`INTEROP-04.4`, Rules 2, 11)**:
   - Every dispatch is written to `action_log`. Character counts and target application names are logged; raw payload text is omitted (Rule 11).

### 2. Tool Tier Classifications
- `pipe_data_to_application`: **Tier 1** (Injects data payload into target desktop application window after Rule 8 barrier check). Requires operator preview / confirmation.


## 122. CyberHUD Context Fusion & Clipboard Canvas & Guardian SLA (Phase 57-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time Read-Only Telemetry Streaming (`INTEROP-05.1`, `INTEROP-05.2`, Rule 4)**:
   - Telemetry broadcasting is completely passive and read-only. Aggregates multi-app context snapshot and latest encrypted clipboard item in volatile RAM without altering desktop state.
2. **Deterministic Guardian Kill Switch Halt SLA (`INTEROP-05.3`, Rule 3)**:
   - Immediate halt invariant: When Guardian kill switch engages (`guardian.is_halted == True`), all context harvesting, clipboard access, polyglot transformations, and data pipes terminate immediately with `RuntimeError("Operation halted by Guardian Kill Switch")`.
   - Verified across 100 benchmark cycles to achieve $< 25.0\text{ ms}$ emergency halt latency SLA.

### 2. Tool Tier Classifications
- `broadcast_context_interop_telemetry`: **Tier 0** (Aggregates active multi-app context snapshot and latest encrypted clipboard item for CyberHUD). Read-only; zero mutation.


## 123. Windows Audio Session & Active Endpoint Resolver (Phase 58-01)

### 1. Invariants & Safety Guarantees
1. **Volatile Local Inspection (`ACOUSTIC-01.1`, `ACOUSTIC-01.2`, Rule 4)**:
   - Endpoint discovery and session enumeration execute 100% locally through in-process queries to `sounddevice` and Windows process tables.
   - Zero raw audio or ambient sound data is persisted to disk or transmitted over network.
   - Sub-50ms execution SLA ensures instant responsiveness for interactive acoustic perception.
2. **Read-Only Invariant (`ACOUSTIC-01.3`)**:
   - `get_audio_endpoint_status` and `get_active_audio_sessions` are pure read-only queries with zero side-effects.
   - All queries logged to `ActionLogManager` (Rule 2).

### 2. Tool Tier Classifications
- `get_audio_endpoint_status`: **Tier 0** (Enumerate system audio input/output endpoints). Read-only; zero mutation.
- `get_active_audio_sessions`: **Tier 0** (Enumerate active Windows application audio sessions). Read-only; zero mutation.


## 124. Teleconference & Active Call Detector (Phase 58-02)

### 1. Invariants & Safety Guarantees
1. **Zero Eavesdropping & Non-Invasive Inspection (`ACOUSTIC-02.1`, `ACOUSTIC-02.3`, Rule 4)**:
   - Call detection evaluates top-level window titles and application process names only.
   - Zero speech, video, or microphone audio frames are recorded or transmitted (Rule 4).
   - Sub-100ms execution SLA ensures instant detection before triggering speech responses.
2. **Interruption Protection Invariant (`ACOUSTIC-02.2`)**:
   - When `call_state != IDLE` (`IN_CALL` or `MUTED_IN_CALL`), `interruption_safe` evaluates strictly to `False`.
   - Prevents Phenom from interrupting active business meetings or personal calls with unsolicited voice announcements.

### 2. Tool Tier Classifications
- `detect_teleconference_activity`: **Tier 0** (Checks whether operator is currently in an active teleconference). Pure read-only query; zero state mutation.


## 125. Acoustic Scene & Ambient Sound Classifier (Phase 58-03)

### 1. Invariants & Safety Guarantees
1. **Volatile In-Memory Signal Processing (`ACOUSTIC-03.1`, Rule 4)**:
   - All audio feature extraction (RMS, ZCR, Spectral Centroid) takes place 100% in volatile RAM.
   - Zero raw audio samples or spectrogram representations are ever persisted to disk or sent to cloud models (Rule 4).
   - Instantaneous execution SLA: $< 50\text{ ms}$.
2. **Context-Aware Conversational Safety (`ACOUSTIC-03.2`, `ACOUSTIC-03.3`)**:
   - Computes normalized `interruption_risk_score` ($0.0 - 1.0$) fusing local acoustic metrics with active teleconference status.
   - Hard escalation: If user is in an active teleconference, interruption risk evaluates to $\ge 0.95$, preventing assistant barge-in.

### 2. Tool Tier Classifications
- `classify_acoustic_environment`: **Tier 0** (Inspect ambient acoustic environment and interruption risk score). Read-only; zero mutation.


## 126. Sovereign Dynamic Audio Ducking & Media Choreographer (Phase 58-04)

### 1. Invariants & Safety Guarantees
1. **Gradual Attenuation & Release Ramping (`ACOUSTIC-04.1`)**:
   - Audio ducking applies smooth volume multipliers ($0.0 - 1.0$) with non-blocking execution.
   - Restoration uses smooth release ramps ($100 - 300\text{ ms}$) to prevent acoustic popping or sudden volume spikes.
2. **Operator Volume Agency & Tier 1 Enforcement (`ACOUSTIC-04.2`, Rules 1, 2)**:
   - Modifying system endpoint volume or application volume level requires Tier 1 operator confirmation with preview functions.
   - All volume adjustments and mute toggles are audited to `ActionLogManager` (Rule 2).
   - Under Guardian kill switch halt: any active ducking is immediately aborted and volume is restored.

### 2. Tool Tier Classifications
- `adjust_application_volume`: **Tier 1** (Adjusts volume level of specific application session or system endpoint). Requires confirmation; logged.
- `set_endpoint_mute`: **Tier 1** (Mutes or unmutes specific application session or system endpoint). Requires confirmation; logged.


## 127. CyberHUD Audio Environment Canvas & Guardian SLA (Phase 58-05)

### 1. Invariants & Safety Guarantees
1. **Passive Telemetry Streaming (`ACOUSTIC-05.1`, `ACOUSTIC-05.2`, Rule 4)**:
   - Real-time acoustic environment telemetry broadcasting operates completely read-only.
   - Aggregates hardware endpoint metrics, running audio sessions, teleconference call states, and in-memory acoustic scenes with zero persistent disk storage and zero external network transmission.
2. **Deterministic Guardian Kill Switch Halt SLA (`ACOUSTIC-05.4`, Rule 3)**:
   - When Guardian kill switch engages (`guardian.is_halted == True`), all acoustic environment queries, call detections, signal processing, and audio ducking operations terminate immediately with `RuntimeError("Operation halted by Guardian Kill Switch")`.
   - Verified across 100 benchmark cycles to achieve $< 25.0\text{ ms}$ emergency halt latency SLA.

### 2. Tool Tier Classifications
- `broadcast_audio_environment_telemetry`: **Tier 0** (Aggregates audio environment telemetry, teleconference status, and ducking state for CyberHUD). Read-only; zero mutation.


## 128. Hardware Telemetry & NVIDIA GPU/VRAM NVML Monitor (Phase 59-01)

### 1. Invariants & Safety Guarantees
1. **Local Non-Invasive Hardware Queries (`SENTINEL-01.1`, `SENTINEL-01.2`, Rule 4)**:
   - Queries hardware metrics locally via `psutil` and NVIDIA Management Library (`pynvml`).
   - Zero telemetry or system specs are sent to external cloud APIs (Rule 4).
   - Instantaneous query SLA: $< 50\text{ ms}$.
2. **Local Model VRAM Guard Invariant (`SENTINEL-01.3`)**:
   - The NVIDIA RTX 3050 Laptop GPU has 6144 MB of VRAM.
   - Monitors VRAM allocation continuously and evaluates `is_within_vram_limit` strictly against $\le 5.5\text{ GB}$ ($5632\text{ MB}$) to prevent GPU out-of-memory crashes during local Llama 8B model inference.

### 2. Tool Tier Classifications
- `get_hardware_telemetry`: **Tier 0** (Query real-time CPU, RAM, Disk, and GPU metrics). Read-only; zero mutation.
- `get_gpu_vram_status`: **Tier 0** (Inspect NVIDIA GPU VRAM allocation and local model limit). Read-only; zero mutation.


## 129. Process Tree Inspector & Hung Window Detector (Phase 59-02)

### 1. Invariants & Safety Guarantees
1. **Protected System Process Boundary (`SENTINEL-02.3`, Rule 10)**:
   - Untouchable operating system services (`csrss.exe`, `smss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `svchost.exe`, `explorer.exe`, and `python.exe` running the Phenom backend) are automatically tagged as `is_protected = True`.
   - Never exposed as killable targets.
2. **Non-Invasive Diagnostic Probing (`SENTINEL-02.1`, `SENTINEL-02.2`, Rule 4)**:
   - Window responsiveness is evaluated via non-blocking Win32 `IsHungAppWindow(hwnd)` without sending window messages that could block threads.
   - Sub-100ms execution SLA ensures instant feedback without disturbing active applications.

### 2. Tool Tier Classifications
- `inspect_process_tree`: **Tier 0** (Inspect host process hierarchy and resource rankings). Read-only; zero mutation.
- `detect_hung_desktop_windows`: **Tier 0** (Scan desktop windows for unresponsive applications). Read-only; zero mutation.


## 130. Sovereign Process Governor & Safe Termination Dispatcher (Phase 59-03)

### 1. Invariants & Safety Guarantees
1. **Strict System Process Protection Barrier (`SENTINEL-03.2`, Rule 10)**:
   - Operating system critical processes (`csrss.exe`, `smss.exe`, `wininit.exe`, `services.exe`, `lsass.exe`, `explorer.exe`, `python.exe` running Phenom, `electron.exe`, and PIDs <= 4) are permanently protected against termination.
   - Any attempt to target a protected process immediately raises `SafetyViolationError` and logs a security violation event to `ActionLog`.
2. **Two-Stage Safe Termination Protocol (`SENTINEL-03.3`)**:
   - Unless `force_kill=True` is explicitly specified by user confirmation, termination attempts graceful window closure first (`WM_CLOSE` + `proc.terminate()`) with a 1.5s timeout.
   - Escalates to `proc.kill()` only if graceful termination does not exit within the timeout.
3. **Comprehensive ActionLog Auditing (`SENTINEL-03.4`, Rule 2)**:
   - Every termination attempt (whether successful, failed, or blocked) is recorded in `ActionLog` with timestamp, PID, process name, termination method, and character metadata.
4. **Guardian Kill Switch Interlock (Rule 3)**:
   - Immediately blocks process termination if `guardian.is_halted == True`.

### 2. Tool Tier Classifications
- `terminate_desktop_process`: **Tier 1** (Terminate an unresponsive or runaway desktop application process). Requires explicit user confirmation; preview indicates target application, PID, and whether force-kill is requested.


## 131. Working Set Compactor & Memory Optimizer (Phase 59-04)

### 1. Invariants & Safety Guarantees
1. **Non-Destructive Memory Reclaiming (`SENTINEL-04.1`, `SENTINEL-04.2`)**:
   - Trims working sets via Win32 `EmptyWorkingSet(handle)` on targeted or top user-mode processes and executes local Python `gc.collect()`.
   - Leaves process state, heap memory, and data integrity completely intact; merely pages out dormant private bytes.
   - Protected system processes (`csrss.exe`, `smss.exe`, `services.exe`) are skipped to prevent operating system page fault thrashing.
2. **Sub-100ms Execution SLA (`SENTINEL-04.3`)**:
   - Compaction scan is bounded to at most 20 candidate processes, ensuring complete execution in $< 100\text{ ms}$.
3. **Audited & Guardian Kill Switch Protected (Rules 2 & 3)**:
   - Full action logging with reclaimed RAM metadata.
   - Deterministically halted when `guardian.is_halted == True`.

### 2. Tool Tier Classifications
- `optimize_system_memory`: **Tier 1** (Trim process working sets and reclaim host RAM). Requires user confirmation; preview indicates current available RAM and target processes.


## 132. CyberHUD Hardware Sentinel Canvas & Guardian SLA (Phase 59-05)

### 1. Invariants & Safety Guarantees
1. **Passive Telemetry Aggregation (`SENTINEL-05.1`, Rule 4)**:
   - System sentinel telemetry broadcasting operates completely read-only.
   - Combines host CPU, RAM, Disk, NVIDIA GPU/VRAM telemetry, and top process rankings into a single diagnostic payload for CyberHUD.
   - 100% local processing in volatile RAM; zero hardware metrics or process trees sent to external cloud APIs.
2. **Deterministic Guardian Kill Switch Halt SLA (`SENTINEL-05.4`, Rule 3)**:
   - When Guardian kill switch engages (`guardian.is_halted == True`), all hardware sentinel tools, process tree inspections, hung window scans, process terminations, memory compactions, and telemetry broadcasts terminate immediately with `RuntimeError("Operation halted by Guardian Kill Switch")`.
   - Verified across 100 benchmark cycles to achieve $< 25.0\text{ ms}$ emergency halt latency SLA (target $< 1.0\text{ ms}$).

### 2. Tool Tier Classifications
- `broadcast_system_sentinel_telemetry`: **Tier 0** (Aggregate hardware metrics, GPU VRAM status, and process rankings for CyberHUD). Read-only; zero mutation.


## 133. Autonomous ReAct Goal Orchestrator & Loop Safeguards (Phase 60-01)

### 1. Invariants & Safety Guarantees
1. **Loop-Spin Abort Invariant (`GOAL-01.4`)**:
   - The loop tracker computes a deterministic hash of `(tool_name, tool_args)`.
   - If identical tool invocations occur 3 consecutive times without progress, execution immediately terminates with `GoalStatus.SPIN_ABORT` and logs an incident to `ActionLog`.
2. **Stuck Recovery Invariant (`GOAL-01.5`)**:
   - A failing tool step triggers a maximum of 3 retries, forcing a strategy adaptation in the next reasoning `Thought`.
   - If all 3 retries fail, execution halts with `GoalStatus.STUCK`, surfacing diagnostic detail and blocker logs to the user.
3. **Privacy Firewall & Cloud Barrier (`GOAL-01.3`, `GOAL-06.2`, Rule 4)**:
   - All goal prompts, tool arguments, and execution context pass through `PrivacyClassifier`.
   - Any detected PII (Aadhaar, PAN, phone, cards, UPI), credentials (API keys, private keys), or private filesystem paths are strictly blocked from cloud routing (`cloud-nemotron-70b`) and must run locally on `local-llama-8b`.
4. **Guardian Kill Switch Interlock (`GOAL-01.1`, Rule 3)**:
   - Before starting and prior to every Thought/Action step, the orchestrator inspects `guardian.is_halted`.
   - If halted, execution aborts in $< 25\text{ ms}$ SLA.
5. **Universal Tool Wrapping Guarantee (Rule 1)**:
   - No tool is invoked directly. Every tool call inside a goal loop is routed through `safety_engine.execute_tool(...)`. Tier 3 tools remain blocked by construction.
6. **Immutable ActionLog Auditing (Rule 2, `GOAL-06.3`)**:
   - Goal start, step, tool dispatch, observation, spin abort, stuck transition, and completion are audited in `ActionLog`.


## 134. Sub-Goal Decomposition, Concurrency & Checkpoint Invariants (Phase 60-02)

### 1. Invariants & Safety Guarantees
1. **DAG Cycle Prevention & Graph Sanitization (`GOAL-02.1`)**:
   - Every decomposed sub-goal list is validated via depth-first search (DFS) topological cycle detection.
   - Any cyclic dependency edges are automatically purged prior to execution, preventing circular deadlocks.
2. **Deterministic Wave Parallelization (`GOAL-02.2`)**:
   - Independent sub-goals are dispatched concurrently using `asyncio.gather`.
   - Dependent sub-goals strictly block until all predecessor sub-goals transition to `GoalStatus.COMPLETED`.
   - If any predecessor fails, dependent sub-goals are deterministically failed without executing downstream actions.
3. **Thread-Safe State Synchronization**:
   - All state updates to `GoalState.steps`, `GoalState.current_step_index`, and status mutations are synchronized via `asyncio.Lock` to eliminate race conditions across concurrent workers.
4. **Crash-Resilient Atomic Checkpointing (`GOAL-02.3`, Rule 2)**:
   - Checkpoints are committed to SQLite with WAL mode (`goal_checkpoints` table) immediately after each sub-goal completes.
   - On goal resumption or application restart, already completed sub-goals are loaded directly from SQLite, skipping redundant execution and preventing duplicate tool invocations.
5. **Guardian Emergency Halt SLA (< 25ms SLA, Rule 3)**:
   - Pre-execution and intra-wave execution check `guardian.is_halted`.
   - Halts all parallel workers in $< 25\text{ ms}$ SLA.


## 135. Soft-Warning Protocol & Real-Time Goal Telemetry (Phase 60-03)

### 1. Invariants & Safety Guarantees
1. **Destructive Action Soft-Warning Barrier (`GOAL-03.4`)**:
   - Any tool classified as destructive (`delete_file`, `terminate_process`, `kill_process`, `overwrite_file`, `empty_recycle_bin`, `terminate_desktop_process`) triggers an automatic 3-second soft-warning countdown prior to execution.
   - During the 3-second window, visual countdown ticks (`3, 2, 1`) and TTS announcements alert the user.
   - If the user signals "stop", "cancel", or presses "Cancel Goal", execution immediately aborts with `SoftWarningCancelledError`, leaving system state completely unmutated.
2. **Sub-50ms Streaming Telemetry SLA (`GOAL-03.2`)**:
   - Every Thought, Action, and Observation step is broadcast via WebSocket (`goal.stream`) with latency $< 50\text{ ms}$ (verified $< 1.0\text{ ms}$).
   - Steps are cached in an in-memory sliding ring buffer (`get_goal_step_history`) for client reconnection recovery via `GET /api/goals/{goal_id}/steps`.
3. **Explicit Remote Cancellation (`GOAL-03.3`)**:
   - The frontend "Cancel Goal" button dispatches `type: 'goal.cancel'` to the WebSocket gateway, signaling the orchestrator's cancellation event.
   - Execution halts at the next step boundary; partial execution states and cancellation are audited to `ActionLog`.
4. **Guardian Kill Switch Override (Rule 3)**:
   - Guardian kill switch halts all active goal streams, soft-warning timers, and worker loops in $< 25\text{ ms}$ SLA.


## 136. Remote Goal Invocations, Privacy & Dual-Channel Notifications (Phase 60-04)

### 1. Invariants & Safety Guarantees
1. **Remote Telegram Uplink Invariant (`GOAL-05.1`, Rule 4)**:
   - Only the authenticated single owner (`authorized_user_id`) can execute remote goal commands (`/goal do <text>`, `/goal cancel`, `/goal status`).
   - Unauthorized attempts from unwhitelisted user IDs are dropped silently without returning any diagnostic responses or outbound messages, defeating probe attempts.
2. **Progress Update Source Filtering (`GOAL-05.2`)**:
   - Intermediate sub-goal progress messages are transmitted to Telegram exclusively for remote sessions (`source == "telegram"`).
   - Goals originating from local desktop HUD or voice interactions suppress intermediate Telegram progress messages, eliminating push notification clutter while the user is actively working at the workstation.
3. **Voice Ambiguity & Low-Confidence Gating (`GOAL-05.3`)**:
   - Spoken goal transcriptions pass through confidence and semantic vagueness filtering prior to initiating any ReAct or sub-goal tool loops.
   - Any voice input with confidence $< 0.60$ or lacking clear semantic intent (e.g., "do that", "fix it", "handle something") triggers an immediate verbal clarification request via TTS, preventing unintended or harmful execution loops.
4. **Dual-Channel Universal Notification Routing (`GOAL-05.4`)**:
   - Upon terminal goal status (`COMPLETED`, `FAILED`, `STUCK`, `CANCELLED`), `GoalUnifiedNotifier` routes outcome alerts to both:
     - Local Voice TTS (immediate acoustic feedback in the room).
     - Telegram Bot Uplink (durable mobile log with steps, execution duration, and blocker description).
   - Both channels are alerted regardless of whether the goal originated via desktop, voice, or Telegram.
5. **Guardian E-Stop Rejection SLA (Rule 3)**:
   - Remote `/goal do` commands and voice triggers evaluate `guardian.is_halted` before starting.
   - If the kill switch is engaged, execution is rejected in $< 25\text{ ms}$ SLA without creating active goal instances.


## 137. SQLCipher Encrypted Goal Memory & Atomic Step Audit (Phase 60-05)

### 1. Invariants & Safety Guarantees
1. **Encrypted Storage Invariant (`GOAL-04.1`, Rule 11)**:
   - All persisted goal master entries (`goals` table) and fine-grained execution steps (`goal_steps` table) are encrypted at rest using SQLCipher (`sqlcipher3` with cipher compatibility 4).
   - Encryption keys are retrieved directly from Windows Credential Manager (`Phenom/db-key`); zero unencrypted plaintext SQLite databases are used for goal logging.
2. **Atomic Step Persistence Invariant (Rule 2)**:
   - Every Thought, Action, and Observation step is inserted individually via atomic SQLite transactions (`append_step`).
   - If an unexpected system power loss or process kill occurs mid-goal, already completed steps remain completely intact and crash-consistent without corrupting database integrity.
3. **Structured Foreign Key Referential Integrity**:
   - Every `goal_steps` record references its parent `goals(id)` with index optimization (`idx_goal_steps_goal_id`), ensuring instant retrieval during client reconnection and telemetry queries.


## 138. Cross-Goal Context Recall & Privacy Firewall Cloud Barrier (Phase 60-05)

### 1. Invariants & Safety Guarantees
1. **Relevance Ranking & Keyword Extraction (`GOAL-04.2`)**:
   - User goal text is tokenized into significant semantic terms, filtering English stopwords to prioritize high-value domain tokens.
   - The top-5 most relevant prior goals are retrieved and formatted as structured contextual guidance (`[PRIOR RELEVANT GOAL EXECUTION CONTEXT]`).
2. **Strict Privacy Firewall Cloud Quarantine (Rule 4, `GOAL-06.2`)**:
   - Before recalled prior goal context is passed to any cloud model (`cloud-nemotron-70b`), the entire context block passes through `PrivacyClassifier`.
   - If any prior goal, step, argument, or result contains PII (Aadhaar, PAN, phone, cards, UPI), secrets/credentials (API tokens, private keys), or private filesystem paths, cloud dispatch is immediately blocked (`cloud_blocked = True`).
   - Private context injection forces execution routing locally onto `local-llama-8b`, guaranteeing zero cloud transit of recalled private memories.
3. **Full ActionLog Auditing (Rule 2)**:
   - Every context recall, query token set, injection decision, or cloud block is audited to `ActionLog` under tool `context_injector`.


## 139. Workspace Context Observation & Semantic Delta Invariants (Phase 61-01)

### 1. Invariants & Safety Guarantees
1. **In-RAM Volatile Observation Invariant (`COPILOT-01.4`, Rule 4)**:
   - Polling of active foreground window metadata, window titles, process executables, and document hints is executed strictly in volatile RAM (`WorkspaceContext`).
   - Zero screen captures, raw window pixel arrays, or private file contents are written to disk, telemetry logs, or cloud endpoints during background observation.
2. **5-Second Stabilization Debounce Invariant (`COPILOT-01.3`)**:
   - Semantic delta detection enforces a strict 5.0-second stabilization window before emitting a `ContextTransitionEvent`.
   - Rapid window switching (Alt+Tab, taskbar cycling) within the debounce window suppresses proactive suggestion synthesis, preventing suggestion fluttering and notification spam.
3. **Sub-50ms Polling Latency SLA (`COPILOT-01.1`)**:
   - Win32 API calls (`GetForegroundWindow`, `GetWindowText`, `GetWindowThreadProcessId`) execute with verified query latency $< 50.0\text{ ms}$ (measured $< 5.0\text{ ms}$).
4. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - Upon Guardian kill switch activation (`guardian.trigger()`), `WorkspaceObserver` immediately suspends active tracking and returns an idle sentinel (`Guardian Halted`).
   - `SemanticDeltaDetector` resets all pending and stable context states immediately within $< 25\text{ ms}$ SLA.


## 140. Proactive Goal Synthesis & Confidence Threshold Invariants (Phase 61-02)

### 1. Invariants & Safety Guarantees
1. **Confidence Gating Invariant (`COPILOT-02.3`)**:
   - Every proactive goal candidate is evaluated by `IntentConfidenceScorer` across category recognition, active document anchoring, and tool alignment.
   - Proposals scoring below the strict $0.75$ threshold are discarded immediately, ensuring that speculative, vague, or irrelevant prompts never reach the user.
2. **Privacy Firewall Pre-Evaluation (Rule 4, `COPILOT-02.4`)**:
   - All synthesized goal titles, execution prompts, and proposed tool parameters pass through `PrivacyClassifier`.
   - Suggestions referencing detected PII (Aadhaar, PAN, cards) or private file paths are strictly blocked from cloud routing.
3. **Sub-250ms Synthesis Latency SLA (`COPILOT-02.4`)**:
   - Goal candidate evaluation and confidence scoring execute locally with verified latency $< 250\text{ ms}$ (measured $< 10.0\text{ ms}$).
4. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - If `guardian.is_halted` is engaged, `PredictiveGoalSynthesizer` immediately halts execution and returns `None` in $< 25\text{ ms}$ SLA.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - Every proactive proposal generation, suggestion ID, confidence score, category, and privacy classification is audited to `ActionLog` under tool `goal_synthesizer`.


## 141. Ambient Proactive Telemetry & Mute Invariants (Phase 61-03)

### 1. Invariants & Safety Guarantees
1. **Sub-50ms Telemetry Dispatch SLA (`COPILOT-03.1`)**:
   - `broadcast_suggestion` emits `copilot.suggestion` WebSocket messages with verified dispatch latency $< 50.0\text{ ms}$ (measured $< 5.0\text{ ms}$).
   - WebSocket streaming is asynchronous and non-blocking, ensuring zero interference with active tasks or user input.
2. **Global 1-Hour Mute Guarantee (`COPILOT-03.3`)**:
   - Selecting "Mute 1h" sets an in-RAM barrier (`_MUTED_UNTIL`) that globally suppresses all proactive broadcasts, floating banners, and acoustic TTS cues for 3600 seconds.
3. **Explicit User Acceptance Requirement (Rule 1)**:
   - Proactive proposals are purely suggestive and require explicit user acceptance ("Accept & Run") before executing. No tools are executed autonomously without explicit user confirmation.
4. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - Active suggestions and broadcasts evaluate `guardian.is_halted`. If engaged, broadcasts are suppressed and active state is cleared in $< 25\text{ ms}$ SLA.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - Proposal broadcasts, user dismissals, and mute actions are audited to `ActionLog` under tool `copilot_router`.


## 142. Proactive Orchestrator Handoff & Voice Affirmation Invariants (Phase 61-04)

### 1. Invariants & Safety Guarantees
1. **Explicit Acceptance Hand-off Invariant (Rule 1, `COPILOT-04.1`)**:
   - Only upon explicit user click ("Accept & Run") or verified voice affirmation does `HandoffManager` dispatch the goal.
   - Goals handed off from proactive suggestions are explicitly tagged with `source="proactive"` in `ReActGoalOrchestrator` and throughout all subsequent tool telemetry and logs.
2. **Voice Affirmation Confidence Gate (`COPILOT-04.2`)**:
   - Spoken inputs while an ambient suggestion banner is displayed are evaluated against affirmative and rejection lexicons with a strict $\ge 0.60$ confidence gate.
   - Low-confidence transcripts ($< 0.60$) or unrelated speech are safely ignored, preventing accidental goal execution from ambient noise or room conversation.
3. **Seamless Goal Mode Activation (`COPILOT-04.3`)**:
   - Upon handoff acceptance, the proactive suggestion banner is dismissed and the desktop UI automatically opens and focuses the Goal Mode panel via `goal.open_panel` and `copilot.accepted` WebSocket messages.
4. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - Handoff dispatch and voice affirmation evaluate `guardian.is_halted` prior to initiating any orchestrator tasks. If Guardian is engaged, handoff is halted within verified $< 25\text{ ms}$ SLA.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - Every proposal acceptance, orchestrator handoff, voice affirmation, and voice rejection is recorded in `ActionLog` under tools `copilot_handoff` and `voice_affirmation`.


## 143. Feedback Learning, Dismissal Dampening & Safety Interlocks Invariants (Phase 61-05)

### 1. Invariants & Safety Guarantees
1. **2-Strike 24-Hour Dampening Invariant (`COPILOT-05.1`)**:
   - Suggestion dismissals are tracked per category and proposed tool/pattern (`category::pattern`).
   - If 2 consecutive dismissals occur within a 1-hour rolling window without an intervening acceptance, the pattern is dampened and strictly suppressed for 24 hours (86,400s).
   - Prevents suggestion fluttering, cognitive overload, and desktop annoyance.
2. **Intervening Acceptance Strike Reset (`COPILOT-05.2`)**:
   - An explicit acceptance of a pattern clears all accrued dismissal strikes and immediately resets dampening for that pattern to 0.
3. **Global 1-Hour Mute Guarantee (`COPILOT-05.3`)**:
   - Muting copilot (`mute_copilot(3600)`) guarantees complete suppression of all proactive broadcasts, floating HUD banners, and acoustic TTS cues for 3600 seconds.
4. **Universal Guardian Kill Switch SLA (Rule 3, `COPILOT-05.4`)**:
   - 50-cycle stress benchmark verified that Guardian emergency stop executes within verified $< 25.0\text{ ms}$ SLA across all copilot tracking, synthesis, handoff, and dampening layers (measured average $< 2.0\text{ ms}$).
5. **Immutable ActionLog Auditing (Rule 2)**:
   - All pattern dampening triggers, strike expirations, pattern acceptances, and mute actions are audited to `ActionLog` under `copilot_dampener` and `copilot_router`.


## 144. Windows UI Automation (UIA) Visual Element Anchor & Tree Inspector Invariants (Phase 62-01)

### 1. Invariants & Safety Guarantees
1. **In-RAM Volatile Element Inspection Invariant (Rule 4, `MACRO-01.4`)**:
   - Windows UI Automation (UIA) element traversal, attribute extraction (`automation_id`, `name`, `control_type`, `class_name`, `bounding_box`), and DOM tree caching operate strictly in volatile RAM (`_tree_cache`).
   - Zero private document text, passwords, or UI tree snapshots are logged to disk, persistent databases, or cloud endpoints during inspection.
2. **Sub-50ms Query Latency SLA (`MACRO-01.1`)**:
   - Element coordinate resolution and cached control lookups execute with verified query latency $< 50.0\text{ ms}$.
3. **Multi-Attribute Fingerprint Resilience (`MACRO-01.2`, `MACRO-01.3`)**:
   - Elements are anchored using a multi-attribute fingerprint selector (`ElementSelectorFingerprint`) prioritizing immutable identifiers (`automation_id` $\rightarrow$ `name` + `control_type` $\rightarrow$ `class_name`), rendering macros immune to window repositioning, monitor layout changes, and DPI scaling.
4. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - If `guardian.is_halted` is engaged, `UIAElementInspector` immediately halts any in-progress tree traversal, purges in-RAM caches, and returns `None` within verified $< 25.0\text{ ms}$ SLA.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - All element inspections, coordinate queries, and fingerprint resolutions are recorded in `ActionLog` under tool `uia_inspector`.


## 145. Semantic Macro Action Schemas & Recording Invariants (Phase 62-02)

### 1. Invariants & Safety Guarantees
1. **Interactive Recording Tier 1 Invariant (Rule 1, `MACRO-02.1`)**:
   - Initiating an interactive macro recording session requires explicit confirmation (Tier 1 tool `start_macro_recording`). Unsolicited recording is categorically prohibited.
2. **Automatic UIA Element Fingerprint Binding (`MACRO-02.3`)**:
   - User click actions are automatically correlated with underlying UIA control metadata in volatile RAM. Steps store semantic selectors (`automation_id`, `control_type`, `name`) alongside pixel coordinates, ensuring macros remain valid across different window layouts.
3. **Atomic SQLite Persistence (Rule 11, `MACRO-02.4`)**:
   - Persisted macro workflows, step sequences, and dynamic parameter definitions are stored with atomic transactions in `services/backend/data/semantic_macros.db`.
4. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - If `guardian.trigger()` is fired during an active recording session, `SemanticRecorder` immediately suspends capture and purges the volatile buffer within $< 25.0\text{ ms}$ SLA.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - All recording session initiations, captured steps, and persistent saves are audited to `ActionLog` under `semantic_recorder`.


## 146. Macro Playback Sentinel & Adaptive Step Execution Invariants (Phase 62-03)

### 1. Invariants & Safety Guarantees
1. **Tier 1 Macro Replay Confirmation (Rule 1, `MACRO-03.1`)**:
   - Replaying a desktop automation macro modifies local application state, windows, and inputs; therefore, `play_macro` operates strictly as a Tier 1 tool requiring explicit user approval prior to execution.
2. **Continuous Cooperative Guardian SLA Gate (Rule 3)**:
   - Prior to dispatching every individual atomic step (click, typing, hotkey, scroll, or assertion), `MacroPlaybackSentinel` synchronously evaluates `guardian.is_halted`.
   - If Guardian is engaged, playback immediately terminates execution and disengages with verified $< 25.0\text{ ms}$ SLA.
3. **Adaptive Element Re-Anchoring Invariant (`MACRO-03.3`)**:
   - Target controls are located at execution time via multi-attribute UIA fingerprint scoring. If an application window was moved, resized, or displayed across different DPI monitors, clicks dynamically track the resolved element center rather than brittle static coordinates.
4. **Deterministic Pre/Post Step Assertions (`MACRO-03.2`)**:
   - For steps declaring `expected_value`, target element properties are evaluated before and after execution. Unmatched state assertions cleanly halt the playback pipeline without silent cascading errors.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - All playback initiations, step dispatches, adaptive coordinate corrections, assertion verdicts, and emergency halts are audited to `ActionLog` under tool `macro_playback`.


## 147. Macro Variable Parameterization & Dynamic Template Invariants (Phase 62-04)

### 1. Invariants & Safety Guarantees
1. **Parameter Schema Validation & Injection Prevention (Rule 1, `MACRO-04.1`, `MACRO-04.2`)**:
   - Dynamic parameters (`{{param}}`) are validated against declared `MacroParameterDefinition` specifications (type, required status, and default values).
   - Missing required parameters immediately abort execution with `MacroParameterError` prior to modifying system state or dispatching GUI inputs.
2. **Tier 1 Tool Classification & Preview Verification (Rule 1, `MACRO-04.3`)**:
   - `execute_semantic_macro` is registered with the Safety Registry strictly as a Tier 1 tool, generating clear previews showing the macro name, step count, and runtime parameters before user confirmation.
3. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - Invoking `execute_semantic_macro` checks `guardian.is_halted` before template instantiation and at every sub-step during execution, guaranteeing hard halt within $< 25.0\text{ ms}$ SLA.
4. **Immutable ActionLog Auditing (Rule 2)**:
   - Every macro tool invocation, parameterized payload, and result status is recorded in `ActionLog` under tool `execute_semantic_macro`.


## 148. CyberHUD Macro Timeline & Safety Interlocks Invariants (Phase 62-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time Step Telemetry Streaming Latency (Rule 1, `MACRO-05.1`)**:
   - Macro execution steps stream telemetry over WebSockets (`macro.playback_step`, `macro.playback_status`) with verified sub-50ms dispatch latency (measured $< 5.0\text{ ms}$).
   - Step payloads convey atomic execution status (`pending`, `running`, `success`, `healed`, `failed`) and adaptive coordinate corrections to the frontend CyberHUD.
2. **Visual Step-Through Timeline & Live Debugging (`MACRO-05.2`)**:
   - The desktop CyberHUD Macro Workflow panel visualizes the real-time execution flow, highlighting active and healed steps with distinct neon telemetry accents without blocking UI responsiveness.
3. **50-Cycle Guardian Emergency Stop Benchmark (Rule 3, `MACRO-05.3`)**:
   - The universal Guardian kill switch guarantees immediate cessation of macro execution within $< 25.0\text{ ms}$ SLA, verified through continuous 50-cycle stress benchmarking (measured average $< 2.0\text{ ms}$).
   - Any engaged halt status immediately purges pending steps, disengages input simulation, and broadcasts `macro.playback_status` with `HALTED` state.
4. **Complete ActionLog Auditing Across Macro Lifecycle (Rule 2, `MACRO-05.4`)**:
   - All macro triggers, WebSocket telemetry broadcasts, adaptive re-anchoring adjustments, step completions, and emergency halts are immutably written to `ActionLog`.


## 149. Sovereign Clipboard Sentinel & Multi-Modal Ingestion Invariants (Phase 63-01)

### 1. Invariants & Safety Guarantees
1. **Sub-50ms In-RAM Ingestion SLA (`CLIP-01.1`)**:
   - Win32 clipboard sequence tracking, raw text ingestion, and format classification execute within local RAM with sub-50ms latency (measured $< 5.0\text{ ms}$).
2. **Automated Credential & Secret Redaction (Rule 4, Rule 11, `CLIP-01.3`)**:
   - All high-entropy tokens (`sk-`, `ghp_`, Bearer tokens, private keys, passwords, credit card numbers) are automatically sanitized with `[PHENOM_REDACTED:<type>]` prior to persistence or RAM buffer storage.
   - Raw secrets are strictly barred from being cached, stored, or indexed.
3. **Encrypted SQLite Persistence & Deduplication (`CLIP-01.4`)**:
   - Sanitized clipboard items are persisted with atomic commits in `services/backend/data/semantic_clipboard.db`. Unique SHA256 hashes deduplicate items and update recency timestamps without bloating history.
4. **Universal Guardian Kill Switch SLA (Rule 3)**:
   - If `guardian.is_halted`, the clipboard sentinel immediately halts processing and buffers zero new clips within $< 25.0\text{ ms}$ SLA ceiling.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - All captures, redactions, and queries are audited with metadata only (`format`, `char_count`, `is_redacted`, `source_app`). Raw clipboard bodies and secrets are strictly excluded from logs.


## 150. Neural Embedder & Semantic Vector Indexing Invariants (Phase 63-02)

### 1. Invariants & Safety Guarantees
1. **Local In-RAM Neural Embedding Invariant (Rule 4, `CLIP-02.1`)**:
   - Dense vector embeddings for clipboard items are generated strictly in local RAM using local offline models with zero network egress.
2. **Sub-20ms Vector Similarity SLA (`CLIP-02.2`)**:
   - Vector similarity matrix multiplication and top-k search over 1,000+ clips in volatile RAM executes with verified $< 20.0\text{ ms}$ SLA (measured $< 1.0\text{ ms}$).
3. **Semantic Deduplication & Anti-Spam Gate (`CLIP-02.3`)**:
   - Near-duplicate clips ($\ge 0.95$ cosine similarity) are detected and grouped, preventing redundant storage and clutter in the clipboard history.
4. **Deterministic Index Pruning & RAM Bound (`CLIP-02.4`)**:
   - In-memory vector capacity is hard-bounded by configurable limits (default 1,000 items), purging oldest records by timestamp to prevent RAM leaks.


## 151. Smart Transformation Engine & Semantic Paste Invariants (Phase 63-03)

### 1. Invariants & Safety Guarantees
1. **Deterministic Zero-Shot Transformation Invariant (`CLIP-03.1`, `CLIP-03.2`, `CLIP-03.3`)**:
   - Transformations (URL tracking parameter stripping, Markdown table to JSON/CSV, and code block wrapping) operate purely offline via deterministic parsers, ensuring zero data loss and zero network calls.
2. **Tier 1 Tool Classification & Preview Verification (Rule 1, `CLIP-03.4`)**:
   - `synthesize_clipboard_transform` is registered as a Tier 1 tool with the Safety Registry, providing human-readable previews of the requested operation and payload length before execution.
3. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - Invoking `synthesize_clipboard_transform` evaluates `guardian.is_halted` before executing transformations, terminating immediately within $< 25.0\text{ ms}$ SLA ceiling if halted.
4. **Immutable ActionLog Auditing (Rule 2)**:
   - All transformations, execution latencies, character metrics, and result statuses are audited to `ActionLog` under tool `synthesize_clipboard_transform`.


## 152. Cross-App Context-Aware Paste Recommendation & ReAct Invariants (Phase 63-04)

### 1. Invariants & Safety Guarantees
1. **Context-Aware Affinity Scoring Invariant (`CLIP-04.1`)**:
   - Active foreground application names and window titles are evaluated against workflow affinity tables (`coding`, `browser`, `terminal`, `tabular`, `document`) to calculate paste recommendation confidence $[0.0, 1.0]$.
2. **Non-Intrusive Advisory Invariant (Rule 1, `CLIP-04.2`)**:
   - Paste recommendations are purely suggestive and advisory; clipboard content is never autonomously typed or injected into active applications without explicit user intent.
3. **Tier 0 Informational Tool Registration (`CLIP-04.3`)**:
   - `search_clipboard_history`, `get_recent_clips`, and `recommend_clipboard_paste` are registered as Tier 0 read-only tools with mandatory `preview_fn` generators, accessible by ReAct goal planners and voice queries.
4. **Universal Guardian Kill Switch SLA (Rule 3)**:
   - If `guardian.is_halted`, all clipboard tool invocations terminate execution within $< 25.0\text{ ms}$ SLA.
5. **Immutable ActionLog Auditing (Rule 2)**:
   - All search queries, match counts, recommendation requests, and tool executions are audited to `ActionLog`.


## 153. CyberHUD Clipboard Loom & Safety Interlocks Invariants (Phase 63-05)

### 1. Invariants & Safety Guarantees
1. **Real-Time Streaming Telemetry Latency SLA (`CLIP-05.1`)**:
   - `clipboard.item_captured`, `clipboard.recommendation`, and query response events stream over WebSockets with verified sub-50ms dispatch latency (measured $< 5.0\text{ ms}$).
2. **Sovereign In-RAM CyberHUD Visual Navigation (`CLIP-05.2`)**:
   - The desktop CyberHUD Clipboard Loom visual overlay provides instantaneous category filtering, keyword/semantic search, and 1-click clipboard transfer without leaking raw secrets or unsanitized payloads.
3. **50-Cycle Guardian Emergency Stop Benchmark (Rule 3, `CLIP-05.3`)**:
   - The universal Guardian kill switch guarantees immediate halt of clipboard monitoring, query serving, and transformation pipelines within $< 25.0\text{ ms}$ SLA, verified through continuous 50-cycle stress benchmarking (measured average $< 2.0\text{ ms}$).
4. **Complete ActionLog Auditing Across Clipboard Lifecycle (Rule 2, `CLIP-05.4`)**:
   - All capture events, redaction actions, format classifications, transformation jobs, search queries, and paste recommendations are audited to `ActionLog`.


## 154. Voiceprint Embedding Extraction & Sovereign Timbre Cloner Invariants (Phase 64-01)

### 1. Invariants & Safety Guarantees
1. **Sub-50ms In-RAM Feature Extraction SLA (`VOX-01.1`)**:
   - Fundamental pitch ($F_0$), spectral centroid, spectral rolloff, and formant ratios are computed via FFT-based autocorrelation in volatile RAM within $< 50.0\text{ ms}$ (measured $< 5.0\text{ ms}$).
2. **Minimum Sample Duration Invariant (`VOX-01.2`)**:
   - Reference audio samples must be $\ge 3.0\text{ seconds}$ in duration to ensure acoustic fidelity. Sub-3.0s samples are strictly rejected with `ValueError`.
3. **Rule 8 Anti-Checkout Enforcement (`VOX-01.3`)**:
   - Profile names, metadata, and voice cloning inputs are screened against payment, checkout, credit card, and billing directives, triggering immediate `Rule8ViolationError`.
4. **Encrypted SQLite Persistence (`VOX-01.4`)**:
   - Voiceprint profiles and 64-dimensional timbre vectors are stored with atomic transactions in `services/backend/data/voiceprints.db` with active profile selection.
5. **Universal Guardian Emergency Stop SLA (Rule 3)**:
   - If `guardian.is_halted`, extraction immediately terminates within $< 25.0\text{ ms}$ SLA.
6. **Immutable ActionLog Auditing (Rule 2, Rule 11)**:
   - Profile creation and deletion events are recorded with duration and frequency metadata; raw audio PCM bytes are strictly barred from logs.


## 155. Conversational Urgency & Contextual Emotion Prosody Invariants (Phase 64-02)

### 1. Invariants & Safety Guarantees
1. **Multi-Factor Urgency Estimation Invariant (`VOX-02.1`, `VOX-02.2`)**:
   - Urgency $[0.0, 1.0]$ and emotion classification (`WITTY_JARVIS`, `URGENT_CRITICAL`, `CALM_REASSURING`, `EXCITED_TRIUMPH`, `CONCISE_FOCUSED`, `WHISPER_STEALTH`) are computed deterministically from linguistic patterns, acoustic energy, and workspace events.
2. **Dynamic Prosody Clamping Limits (`VOX-02.3`)**:
   - Dynamic prosody pitch shifts are hard-bounded within $[-50.0\text{ Hz}, +60.0\text{ Hz}]$, speaking rate within $[0.75\times, 1.50\times]$, and volume within $[0.2, 1.0]$ to prevent clipping or synthetic audio degradation.
3. **Smooth Transition Invariant (`VOX-02.4`)**:
   - Consecutive conversational turns apply exponential parameter smoothing ($\alpha \approx 0.70$), preventing abrupt acoustic discontinuities or frequency jumps.
4. **Signature Jarvis Demeanor Guarantee (AGENTS.md Section 1)**:
   - In the absence of critical emergencies or explicit style overrides, Phenom defaults to `WITTY_JARVIS` (confident, playful, male baritone cadence).


## 156. Real-Time SSML & Phoneme Synthesis Invariants (Phase 64-03)

### 1. Invariants & Safety Guarantees
1. **Sub-20ms SSML Compilation SLA (`VOX-03.4`)**:
   - SSML compilation, numerical token expansion, micro-pause placement, and prosody attribute formatting execute in volatile RAM with $< 20.0\text{ ms}$ SLA (measured average $< 1.0\text{ ms}$ for 100-word utterances).
2. **Deterministic Text Normalization (`VOX-03.2`)**:
   - Currency (`$45.20` -> `forty-five dollars and twenty cents`), percentages (`95%` -> `ninety-five percent`), versions (`v2.0` -> `version two point zero`), decimals, and ordinals expand into natural phonetic English prior to acoustic synthesis.
3. **Syntactic Micro-Pause Injection (`VOX-03.3`)**:
   - Natural conversational breathing pauses are automatically injected at clause boundaries: commas ($80\text{ ms}$), colons ($100\text{ ms}$), em-dashes / semicolons ($120\text{ ms}$), and sentence transitions ($180\text{ ms}$).
4. **Rule 8 Anti-Checkout Synthesis Barrier (`VOX-03.1`, Rule 8)**:
   - Speech synthesis directives attempting to recite or instruct checkouts, credit cards, CVVs, or payment transactions are strictly blocked with `Rule8ViolationError`.
5. **Universal Guardian Kill Switch & ActionLog Auditing (Rules 2, 3)**:
   - When Guardian emergency halt is active, SSML compilation immediately halts within $< 25.0\text{ ms}$ SLA, logging denial to `ActionLog`.


## 157. Audio Stream Weaver & Real-Time Pitch/Rate DSP Invariants (Phase 64-04)

### 1. Invariants & Safety Guarantees
1. **Volatile RAM DSP Execution & Zero Disk Leakage (`VOX-04.1`, Rule 4)**:
   - All pitch shifting ($\pm 12$ semitones) and tempo stretching ($0.5\times - 2.0\times$) execute purely in volatile RAM via NumPy phase vocoder / WSOLA resampler with zero temporary audio files created on disk.
2. **Boundary Hann Smoothing & Click Prevention (`VOX-04.2`)**:
   - Every synthesized audio chunk applies Hann window fade-in and fade-out ($8.0\text{ ms}$) at onset and offset to eliminate DC boundary clicks and pops.
3. **Safety Tier 1 Audio Tool Classification (Rule 1, `VOX-04.3`)**:
   - `synthesize_prosody_speech` is registered as a Safety Tier 1 tool in the Safety Registry, requiring human preview prior to audio output synthesis.
4. **Sub-150ms DSP Synthesis SLA (`VOX-04.4`)**:
   - Real-time DSP synthesis latency is strictly bounded $< 150.0\text{ ms}$ for conversational utterances (measured $< 20.0\text{ ms}$).
5. **Universal Guardian Audio Kill Switch & ActionLog Auditing (Rules 2, 3, 11)**:
   - Under Guardian emergency halt, DSP synthesis aborts immediately within $< 25.0\text{ ms}$ SLA. All tool executions and parameters are recorded in `ActionLog` with duration and latency metadata, while raw audio PCM samples are strictly omitted (Rule 11).


## 158. CyberHUD Dynamic Voice Studio & Safety Interlocks Invariants (Phase 64-05)

### 1. Invariants & Safety Guarantees
1. **Sub-50ms WebSocket Event Dispatch SLA (`VOX-05.1`)**:
   - `voice.prosody_state` and `voice.playback_status` broadcast real-time acoustic parameters to the CyberHUD overlay within $< 50.0\text{ ms}$ SLA (measured $< 5.0\text{ ms}$).
2. **Interactive Sovereign CyberHUD Overlay (`VOX-05.2`)**:
   - The desktop CyberHUD Voice Studio visualizes active emotion radar metrics, real-time waveform spectra, and prosody tuning sliders (pitch shift, rate, volume) with instant feedback and zero cloud dependency.
3. **50-Cycle Guardian Emergency Audio Kill Switch Benchmark (`VOX-05.3`, Rule 3)**:
   - Continuous 50-cycle stress benchmarking verifies the Guardian emergency stop halts voice synthesis and router execution within $< 25.0\text{ ms}$ SLA (measured average $< 2.0\text{ ms}$).
4. **Comprehensive ActionLog Auditing Across Audio Lifecycle (`VOX-05.4`, Rules 2, 11)**:
   - All voice synthesis preview requests, prosody adjustments, and emergency stops are audited to `ActionLog`. In strict compliance with Rule 11, raw audio PCM samples and audio bytes are never logged or persisted.


## 159. Document Spatial Layout & Bounding Box Extraction Invariants (Phase 65-01)

### 1. Invariants & Safety Guarantees
1. **Volatile RAM Spatial Extraction & Zero Disk Leakage (`SPATIAL-01.1`, Rule 4)**:
   - All geometric document bounding boxes `(x, y, w, h)` for paragraphs, headings, tables, figures, and signature blocks are calculated and stored in volatile memory buffers (`DocumentSpatialMap`).
   - Zero temporary raster or screenshot files are written to disk.
2. **Rule 8 Anti-Checkout Enforcement (`SPATIAL-01.4`, Rule 8)**:
   - Document titles, section texts, and spatial search queries are scanned against checkout, credit card, and billing patterns, triggering immediate `Rule8ViolationError`.
3. **Universal Guardian Emergency Halt SLA (Rule 3)**:
   - When Guardian kill switch is triggered, layout extraction terminates immediately within $< 25.0\text{ ms}$ SLA (measured $< 2.0\text{ ms}$), logging the rejection to `ActionLog`.
4. **ActionLog Auditing Omits Raw Document Bodies (Rule 2, Rule 11)**:
   - Layout extraction operations are logged with document format, page count, and element count metadata; raw document body text and full paragraphs are strictly omitted from `ActionLog` records.


## 160. Visual Document Annotation, Stamp & Redaction Invariants (Phase 65-02)

### 1. Invariants & Safety Guarantees
1. **Non-Destructive Atomic File Backup Invariant (`SPATIAL-02.2`, Rule 7)**:
   - Any document file modification on disk is preceded by an atomic `.bak` copy creation via `create_atomic_backup`. Permanent file deletion is strictly forbidden (Rule 7).
2. **Permanent Redaction & Metadata Wipe Guarantee (`SPATIAL-02.3`, Rule 11)**:
   - Applying a blackout redaction (`#000000`) mask over document bounding boxes permanently overwrites underlying element text to `[REDACTED]` in volatile memory, guaranteeing sensitive tokens are unrecoverable from exported spatial structures.
3. **Universal Guardian Emergency Annotation Cutoff (Rule 3)**:
   - Under Guardian emergency halt, all annotation and markup routines abort immediately within $< 25.0\text{ ms}$ SLA.
4. **Rule 8 Anti-Checkout Enforcement on Annotations (`SPATIAL-02.1`, Rule 8)**:
   - Sticky note contents, stamp texts, and callout labels are strictly scanned for payment, checkout, or billing instructions, triggering `Rule8ViolationError`.


## 161. Spatial Pointer & Dwell Gaze Context Invariants (Phase 65-03)

### 1. Invariants & Safety Guarantees
1. **Sub-20ms Coordinate Grounding SLA (`SPATIAL-03.1`)**:
   - Cursor pointer coordinates `(cursor_x, cursor_y)` are resolved to underlying document element boxes in volatile memory within $< 20.0\text{ ms}$ SLA (measured $< 1.0\text{ ms}$).
2. **Reading Dwell Dwell Time Invariant (`SPATIAL-03.2`)**:
   - Focus reading state is activated only when cursor dwell duration over a single element reaches or exceeds $1.0\text{ second}$. Navigating across elements resets dwell accumulation to $0.0\text{s}$.
3. **Ephemeral Volatile RAM Hygiene (`SPATIAL-03.4`, Rule 4)**:
   - Pointer positions and reading dwell logs are maintained exclusively in volatile RAM (`PointerDwellTracker._dwell_states`) and are purged immediately on window focus changes. Zero gaze or pointer traces are written to disk.
4. **Universal Guardian Stop Interlock (Rule 3)**:
   - If `guardian.is_halted`, pointer resolution terminates immediately within $< 25.0\text{ ms}$ SLA.


## 162. Tier 0/1 Visual Document Tools & Safety Registry Invariants (Phase 65-04)

### 1. Invariants & Safety Guarantees
1. **Tier 0 Read-Only Spatial Query Tools (`SPATIAL-04.1`, `SPATIAL-04.2`, Rule 1)**:
   - `get_document_spatial_layout` and `ground_document_element` are registered as Tier 0 informational tools with bounded read-only inspection of volatile document layout maps.
2. **Tier 1 Visual Markup & Redaction Tools (`SPATIAL-04.3`, `SPATIAL-04.4`, Rule 1)**:
   - `annotate_visual_document` and `redact_document_region` are registered as Tier 1 state-modifying tools requiring human preview prior to execution.
3. **Universal Guardian Kill Switch SLA (Rule 3)**:
   - Under Guardian emergency halt, all spatial document tools raise `RuntimeError` or return halted indicators within $< 25.0\text{ ms}$ SLA, recording rejections in `ActionLog`.
4. **ActionLog Auditing Omits Raw Document Payloads (Rule 2, Rule 11)**:
   - Document ID, page indices, annotation types, and redaction counts are audited in `ActionLog`. Full document body texts and binary streams are strictly barred.

















## 163. CyberHUD Spatial Workspace Studio & Guardian Safety Interlocks (Phase 65-05)

### 1. Invariants & Safety Guarantees
1. **Sub-50ms Telemetry Broadcast SLA (`SPATIAL-05.1`)**:
   - Layout deltas (`spatial_workspace.delta`), visual markup events (`spatial_workspace.annotation`), and pointer dwell state frames (`spatial_workspace.dwell`) are serialized and broadcast to the connected Electron CyberHUD overlay in strictly $< 50.0\text{ ms}$ SLA (measured $< 2.0\text{ ms}$).
2. **Real-Time Visual Grounding & Focus Overlay (`SPATIAL-05.2`)**:
   - CyberHUD renders normalized bounding boxes with semantic element categories (heading, paragraph, table, figure, signature block) and displays active reading focus indicators when cursor dwell exceeds $1.0\text{ second}$.
3. **50-Cycle Guardian Emergency Kill Switch SLA (`SPATIAL-05.3`, Rule 3)**:
   - Evaluated across 50 continuous stress cycles, Guardian emergency stop halts spatial workspace routing and rejects inbound WebSocket requests in strictly $< 25.0\text{ ms}$ SLA (measured average $< 2.0\text{ ms}$).
4. **ActionLog Auditing & Rule 11 Privacy Invariant (Rule 2, Rule 11)**:
   - All spatial document mutations (annotations, redactions, layout parsing) are audited to `ActionLogManager`.
   - Raw binary document streams, unencrypted images, and sensitive unredacted text bodies are strictly excluded from audit entries.
5. **Rule 8 Anti-Checkout Barrier across Workspace Entry Points (Rule 8)**:
   - All workspace queries, document headings, annotation contents, and redaction reasons are filtered for payment, checkout, and credit card keywords, raising `Rule8ViolationError`.


## 164. Sovereign 3D Holo-Workspace & Multi-Modal Camera Rig Invariants (Phase 66-01)

### 1. Invariants & Safety Guarantees
1. **Multi-Modal Camera Rig & Spatial Waypoint Safety (`HOLO-01.1`, `HOLO-01.2`)**:
   - Camera waypoint shifts and spherical orbit angles are bounded and clamped to physical camera bounds (minimum radius $4.0$, maximum radius $25.0$, polar angle $\phi \in [0.1, \pi - 0.1]$), preventing camera clipping or scene disorientation.
2. **Smart 3D Billboarding & Depth Hover Readability (`HOLO-01.3`)**:
   - Cards in the 3D WebGL scene orient toward the perspective camera on hover/focus, ensuring text labels and telemetry are rendered without severe perspective distortion.
3. **Adaptive GPU/VRAM Dynamic Throttle (`HOLO-01.4`)**:
   - WebGL render loop dynamically throttles to 15fps or suspends `requestAnimationFrame` when the window is idle ($> 8\text{ seconds}$) or when gaming mode is detected, guaranteeing minimal GPU overhead ($< 50\text{MB}$ VRAM footprint).
4. **Universal Guardian Stop Interlock (Rule 3)**:
   - When `guardian.is_halted` is asserted, all 3D canvas transitions, animations, and camera lerps halt immediately in strictly $< 25.0\text{ ms}$ SLA.
5. **Rule 8 Anti-Checkout Barrier (`HOLO-01.4`, Rule 8)**:
   - Spatial card titles, metadata, and search queries are filtered through `enforce_anti_checkout`, triggering `Rule8ViolationError` upon encountering payment or checkout directives.


## 165. OCRia-nano-1 Optical Layout Analysis & VoiceStudio Voice Runtime (Phase 66-01 Extension)

### 1. OCRia-nano-1 In-RAM Layout Parser Invariants
1. **Zero-Persistence In-RAM Parsing (Rule 4)**:
   - LiteParse with `ocria-nano-1` operates strictly in volatile CPU RAM without writing intermediate raster images or OCR coordinate dumps to disk.
2. **Rule 8 Anti-Checkout Barrier (Rule 8)**:
   - Scanned text, document titles, and OCR extraction streams are filtered for checkout, billing, credit card, and payment directives via `enforce_anti_checkout`, raising `Rule8ViolationError`.
3. **Guardian Emergency Kill Switch SLA (Rule 3)**:
   - Parsing and layout operations immediately abort when `guardian.is_halted` is set, satisfying the $< 25.0\text{ ms}$ SLA (measured $< 5.0\text{ ms}$).
4. **ActionLog Redaction & Privacy (Rule 2, Rule 11)**:
   - Only document IDs, page counts, element counts, and execution metrics are logged in `ActionLog`. Full document texts and raw byte streams are never audited.

### 2. VoiceStudio Engine & Voice Cloning Invariants
1. **Loopback-Only Local Communication (`VOX-66.1`, Rule 4)**:
   - VoiceStudio adapter communicates exclusively over `127.0.0.1:3900` without cloud authentication tokens, external gateways, or internet telemetry.
2. **Tier Classification & Biometric Consent (Rule 1)**:
   - `voicestudio_synthesize` and `voicestudio_status` are Tier 0 (read-only audio generation and diagnostics).
   - `voicestudio_clone_voice` is Tier 1 (requires user confirmation and biometric consent token before creating any new cloned voice profile).
3. **Graceful Offline Fallback (`VOX-66.2`)**:
   - If the local VoiceStudio daemon is unreachable, speech generation seamlessly routes to Phenom's internal `AdaptiveTTSEngine` and `neural_voice_cloner`.
4. **Universal Acoustic Guardian Kill Switch (Rule 3)**:
   - Any active speech synthesis or voice cloning operation terminates immediately upon Guardian halt in strictly $< 25.0\text{ ms}$ SLA.
5. **Rule 8 Anti-Checkout Protection (Rule 8)**:
   - Voice prompts and clone profile descriptions containing checkout or payment directives are intercepted and rejected with `Rule8ViolationError`.

---

## 166. Phase 7 Packaging, Credential Store, Crash Redaction & Full Tool Audit
1. **Encrypted Credential Storage (Rule 11, Phase 7-02)**:
   - `services/backend/security/credential_store.py` stores API keys in Windows Credential Manager (primary) and an AES-256-GCM `.env.enc` file (fallback) keyed by a 256-bit master key in Credential Manager. Plaintext `.env` files are never written to disk, and `/api/system/credentials/status` exposes boolean presence flags only.
2. **Confirmation-Gated Auto-Updater (Phase 7-04)**:
   - `apps/desktop/electron/autoUpdater.cjs` sets `autoDownload = false` and `autoInstallOnAppQuit = false`. Updates never download or restart without explicit user confirmation, and failed updates leave the prior installation intact.
3. **Crash Log Redaction Policy (Phase 7-05)**:
   - `CrashReporter._sanitize_crash_data()` strips NVIDIA keys, `sk-` keys, GitHub `gh*` tokens, Google OAuth `ya29.` tokens, Telegram bot tokens, Bearer tokens, and password fields before export.
4. **Full 710-Tool Safety Audit (`scripts/safety_audit_phase7.py`, Phase 7-07)**:
   - Static scan across 200 files in `services/backend/tools/`: 0 raw `os.remove`, `os.unlink`, or `shutil.rmtree` calls.
   - Live `ToolRegistry` audit: 710 registered tools (`406` Tier 0, `281` Tier 1, `14` Tier 2, `9` Tier 3, `0` OTHER), `0` missing Pydantic `args_schema`, and Guardian `trigger()` verified at `2.058 ms` (`< 25 ms` SLA).

---

## 167. Tier C Anticipatory Pre-Fetching & Ghost Cursor Preview Invariants
1. **Tier 0-Only Speculative Pre-Fetching (#25)**:
   - Speculative or anticipatory pre-fetching MUST remain strictly **Tier 0 (read-only)** (`tier == 0`). Any request or action with `tier > 0` or external side effects MUST be rejected before queueing.
   - Pre-fetched data never mutates files, databases, external APIs, or UI state outside its read-only cache.
2. **Non-Auto-Dismiss Ghost Cursor Preview (#26, AGENTS.md Rule 13)**:
   - Ghost cursor previews render the proposed click/drag path visually before execution and MUST set `auto_dismiss = False`.
   - Previews MUST NEVER auto-approve, auto-execute, or dismiss on a timer; execution requires explicit user confirmation (`confirm` / `cancel`).
3. **Biometric-Free Focus Detection (#30, #31)**:
   - Focus/cognitive-load density adaptation uses only local typing cadence and app-switch rate metadata — **zero** camera, eye-tracking, or biometric capture.
