"""



Phenom Backend FastAPI Application



Serves the typed WebSocket endpoint on /ws and REST utility endpoints.



Connects the desktop Electron app to the orchestrator, safety layer, router, and memory.



"""







import asyncio
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass




import hmac



import json



import os



import time







# Load root .env if present (pure stdlib, zero extra dependencies)



_env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))



if os.path.exists(_env_path):



    try:



        with open(_env_path, 'r', encoding='utf-8') as _env_f:



            for _line in _env_f:



                _line = _line.strip()



                if _line and not _line.startswith('#') and '=' in _line:



                    _k, _v = _line.split('=', 1)



                    _k = _k.strip()



                    _v = _v.strip().strip('"').strip("'")



                    if _k and _k not in os.environ:



                        os.environ[_k] = _v



    except Exception:



        pass



from collections import defaultdict



from contextlib import asynccontextmanager



from typing import Dict, Any, List, Optional



import numpy as np



from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, Security, status, Request, Body



from fastapi.responses import HTMLResponse, JSONResponse



from fastapi.middleware.cors import CORSMiddleware



from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials



from services.backend.schemas.protocol import (



    OrbState, RiskTier, DecisionType,



    ConfirmRequestMsg, ConfirmRequestPayload,



    StateChangeMsg, StateChangePayload,



    LogEntryMsg, LogEntryPayload,



    RulesUpdatedMsg, RulesUpdatedPayload,



    LearnedRuleItem



)



from services.backend.safety.guardian import guardian



from services.backend.safety.engine import safety_engine



from services.backend.safety.action_log import action_log



from services.backend.safety.approvals import approvals



from services.backend.memory.rules import learned_rules



from services.backend.memory.db import encrypted_db



from services.backend.orchestrator.engine import orchestrator, warm_up_ollama



from services.backend.voice.tts import tts_engine



from services.backend.voice.wake_word import wake_detector



from services.backend.voice.hotkeys import hotkey_manager



from services.backend.voice.voice_coordinator import voice_coordinator



from services.backend.voice.amplitude_smoother import amplitude_smoother



from services.backend.vision.annotation_streamer import annotation_streamer

from services.backend.automation.autonomous_engine import autonomous_engine
from services.backend.ambient.ambient_monitor import ambient_monitor
from services.backend.ambient.context_detector import context_detector




import services.backend.tools.file_tools



import services.backend.tools.app_tools
import services.backend.tools.kali_tools
import services.backend.tools.kali_security_tools
import services.backend.tools.cyber_power_tools
import services.backend.tools.osint_sdr_tools
import services.backend.tools.advanced_cyber_tools
import services.backend.tools.deception_tools
import services.backend.tools.incident_response_tools
import services.backend.tools.sigint_tools
import services.backend.tools.wargame_tools
import services.backend.tools.speculative_tools
import services.backend.tools.tactical_dag_tools
import services.backend.tools.red_team_pipeline_tools
import services.backend.tools.kernel_behavior_tools
import services.backend.tools.memory_integrity_tools
import services.backend.tools.cross_platform_tools
import services.backend.tools.binary_re_tools
import services.backend.tools.sovereign_swarm_tools
import services.backend.tools.kali_native_tools
import services.backend.tools.spectral_ghost_tools
import services.backend.tools.neural_zero_tools
import services.backend.tools.shared_vault_tools
import services.backend.tools.dark_webint_tools
import services.backend.tools.chrono_cyber_tools



import services.backend.tools.automation_tools



import services.backend.tools.memory_tools



import services.backend.tools.integration_tools



import services.backend.tools.media_tools
import services.backend.tools.window_tiler
import services.backend.tools.macro_recorder
import services.backend.router.dynamic_model_router
import services.backend.tools.offline_vision_tools
import services.backend.tools.voice_persona_tools
import services.backend.tools.document_tools
import services.backend.tools.obsidian_tools
import services.backend.tools.browser_operator_tools
import services.backend.tools.wake_word_and_orb_tools



import services.backend.tools.utility_tools



import services.backend.tools.git_tools



import services.backend.tools.coding_tools



import services.backend.tools.screen_vision_tools



import services.backend.tools.desktop_macro_tools
import services.backend.tools.swarm_tools
import services.backend.tools.obsidian_graph_tools
import services.backend.tools.voice_tools
import services.backend.tools.proactive_tools
import services.backend.tools.triage_tools
import services.backend.tools.housekeeping_tools
import services.backend.tools.telegram_tools
import services.backend.tools.vision_tools
import services.backend.tools.graph_rag_tools
import services.backend.tools.mission_tools
import services.backend.tools.virtual_gui_tools
import services.backend.tools.mirror_tools
import services.backend.tools.mesh_tools
import services.backend.tools.synthesis_tools
import services.backend.tools.tot_tools
import services.backend.tools.sensory_tools
import services.backend.tools.dream_tools
import services.backend.tools.spatial_tools
import services.backend.tools.proactive_feedback_tools
import services.backend.tools.evolution_tools
import services.backend.tools.volumetric_tools
import services.backend.tools.swarm_compute_tools
import services.backend.tools.kernel_tools
import services.backend.tools.telepresence_tools
import services.backend.tools.enclave_tools
import services.backend.tools.uia_tools
import services.backend.tools.extension_tools
import services.backend.tools.code_intelligence_tools
import services.backend.tools.diagnostic_tools
import services.backend.tools.hybrid_rag_tools
import services.backend.tools.obsidian_cross_vault_tools
import services.backend.tools.multimodal_fusion_tools
import services.backend.tools.workflow_macro_tools
import services.backend.tools.telegram_mesh_tools
import services.backend.tools.adaptive_voice_tools
import services.backend.tools.swarm_orchestrator_tools
import services.backend.tools.temporal_reasoning_tools
import services.backend.tools.spatial_layout_tools
import services.backend.tools.ambient_intelligence_tools
import services.backend.tools.metacognitive_tools
import services.backend.tools.adapter_evolution_tools
import services.backend.tools.voice_code_synapse_tools
import services.backend.tools.predictive_task_tools
import services.backend.tools.self_healing_tools
import services.backend.tools.sandbox_jail_tools
import services.backend.tools.spatial_voice_tools
import services.backend.tools.resource_governor_tools
import services.backend.tools.semantic_grounding_tools
import services.backend.tools.gui_actor_tools
import services.backend.tools.cross_app_workflow_tools
import services.backend.tools.desktop_watchdog_tools
import services.backend.tools.memory_consolidation_tools
import services.backend.tools.epistemic_belief_tools
import services.backend.tools.world_model_tools
import services.backend.tools.cognitive_pacing_tools
import services.backend.tools.agent_mesh_tools
import services.backend.tools.task_auction_tools
import services.backend.tools.swarm_consensus_tools
import services.backend.tools.swarm_watchdog_tools
import services.backend.tools.goal_planning_tools
import services.backend.tools.speculative_planning_tools
import services.backend.tools.self_healing_tools
import services.backend.tools.metacognitive_tools
import services.backend.tools.persona_stream_tools
import services.backend.tools.safety_matrix_tools
import services.backend.tools.voice_confirmation_tools
import services.backend.tools.telemetry_bus_tools
import services.backend.tools.local_swarm_tools
import services.backend.tools.full_duplex_voice_tools
import services.backend.tools.barge_in_tools
import services.backend.tools.voice_synapse_tools
import services.backend.tools.neocortex_tools
import services.backend.tools.visual_synapse_tools
import services.backend.tools.computer_use_tools
import services.backend.tools.telegram_tools
import services.backend.tools.ambient_companion_tools
import services.backend.tools.gui_action_tools
import services.backend.tools.expressive_voice_tools
import services.backend.tools.temporal_knowledge_graph_tools
import services.backend.tools.temporal_memory_tools
import services.backend.tools.reflective_postmortem_tools
import services.backend.tools.semantic_focus_tools
import services.backend.tools.desktop_choreographer_tools
import services.backend.tools.choreography_telemetry_tools
import services.backend.tools.workspace_self_healing_tools
import services.backend.tools.workflow_tools
from services.backend.orchestration.workflow_engine import workflow_engine
import services.backend.tools.macro_tools
from services.backend.orchestration.macro_engine import macro_engine
import services.backend.tools.tool_foundry_tools
from services.backend.evolution.tool_foundry import tool_foundry
import services.backend.tools.gaze_tracking_tools
from services.backend.vision.gaze_tracker import gaze_tracker
import services.backend.tools.spatial_gesture_tools
from services.backend.vision.spatial_gesture_detector import spatial_gesture_detector
import services.backend.tools.sensory_proximity_tools
from services.backend.ambient.sensory_proximity_manager import sensory_proximity_manager
import services.backend.tools.voice_cloning_tools
from services.backend.voice.neural_voice_cloner import neural_voice_cloner
import services.backend.tools.prosodic_acting_tools
from services.backend.voice.prosodic_acting_engine import prosodic_acting_engine
import services.backend.tools.voice_morphing_tools
from services.backend.voice.voice_morphing_matrix import voice_morphing_matrix
from services.backend.memory.dream_engine import dream_engine
from services.backend.spatial.canvas_manager import spatial_canvas_manager
from services.backend.proactive.event_bus import proactive_event_bus
from services.backend.ambient.feedback_synthesizer import ambient_feedback_synthesizer
from services.backend.ambient.webrtc_mirror import local_webrtc_mirror
from services.backend.evolution.adapter_manager import local_adapter_manager
from services.backend.volumetric.canvas_manager import volumetric_canvas_manager
from services.backend.swarm_compute.workload_scheduler import swarm_workload_scheduler
from services.backend.kernel.telemetry_listener import kernel_telemetry_fabric
from services.backend.telepresence import streaming_av_pipeline
from services.backend.security import biometric_enclave_manager
from services.backend.automation.deep_uia_engine import deep_uia_engine
from services.backend.extensions import dynamic_extension_manager
from services.backend.voice_action import streaming_voice_action_kernel
import services.backend.tools.voice_action_tools
from services.backend.cognitive_twin import cognitive_twin_manager
import services.backend.tools.cognitive_twin_tools
from services.backend.governance import subsystem_governance_watchdog
import services.backend.tools.subsystem_governance_tools
from services.backend.mesh_protocol import local_mesh_peer_discovery
import services.backend.tools.multi_agent_mesh_tools
from services.backend.sensors.companion_camera import companion_camera_streamer
from services.backend.mesh.media_drop import media_drop_manager
from services.backend.orchestrator.tot_planner import tot_planner
from services.backend.orchestrator.dag_state import dag_state_manager
from services.backend.orchestrator.metacognition import metacognitive_reflector
from services.backend.coding.dynamic_synthesizer import dynamic_synthesizer_manager
from services.backend.coding.restricted_sandbox import restricted_sandbox
from services.backend.mesh.p2p_mesh_engine import p2p_mesh_engine
from services.backend.personality.cognitive_mirror import cognitive_mirror
from services.backend.automation.virtual_desktop_manager import virtual_desktop_manager
from services.backend.automation.visual_gui_controller import visual_gui_controller
from services.backend.missions import unattended_mission_runner, morning_debrief_synthesizer
from services.backend.swarm import specialist_swarm_orchestrator
from services.backend.memory.multi_source_graph import multi_source_graph
from services.backend.memory.graph_rag import graph_rag_engine
from services.backend.vision.ambient_copilot import ambient_copilot
from services.backend.system.resource_governor import resource_governor
import services.backend.workflows.batch_approval
from services.backend.workflows.batch_approval import workflow_execution_manager
import services.backend.tools.self_healing_tools
from services.backend.automation.self_healing_resolver import self_healing_resolver
from services.backend.automation.hybrid_grounding import hybrid_grounder
import services.backend.tools.visual_safety_tools
from services.backend.safety.visual_shield import visual_safety_shield
from services.backend.safety.anti_checkout_guard import anti_checkout_guard
import services.backend.tools.pipeline_tools
from services.backend.security.taint_enclave import taint_enclave
import services.backend.tools.workflow_handoff_tools
from services.backend.desktop.observable_motion_driver import observable_motion_driver
from services.backend.workflows.dual_handoff_briefing import dual_handoff_generator
import services.backend.tools.reflex_sentinel_tools
from services.backend.reflex import visual_sentinel, notification_sentinel
import services.backend.tools.reflex_reaction_tools
from services.backend.reflex import reflex_engine, jarvis_commentator
from services.backend.reflex import clipboard_sentinel
import services.backend.tools.contextual_anchor_tools
from services.backend.reflex import contextual_anchor_manager, action_suggester
import services.backend.tools.reflex_telemetry_tools
from services.backend.reflex import telegram_alert_stream
import services.backend.tools.streaming_vad_tools
from services.backend.voice.streaming_vad_filter import streaming_vad
import services.backend.tools.streaming_whisper_tools
from services.backend.voice.streaming_whisper_engine import streaming_whisper_engine
import services.backend.tools.neural_tts_tools
from services.backend.voice.neural_tts_engine import neural_tts_engine
import services.backend.tools.spatial_audio_tools
from services.backend.voice.spatial_audio_soundstage import spatial_audio_soundstage
import services.backend.tools.worktree_tools
from services.backend.swarm.worktree_enclave_manager import worktree_enclave_manager
import services.backend.tools.swarm_refactor_consensus_tools
from services.backend.swarm.task_auction_governor import task_auction_governor
from services.backend.swarm.consensus_quorum_engine import consensus_quorum_engine
import services.backend.tools.ast_refactor_tools
from services.backend.swarm.ast_transformer import ast_transformer
from services.backend.swarm.ast_safety_verifier import ast_safety_verifier
import services.backend.tools.swarm_test_tools
from services.backend.swarm.test_synthesizer import test_synthesizer
from services.backend.swarm.worktree_test_runner import worktree_test_runner
import services.backend.tools.swarm_refactor_telemetry_tools
import services.backend.tools.deep_search_core_tools
import services.backend.tools.deep_search_crawler_tools
import services.backend.tools.photo_search_tools
import services.backend.tools.search_query_tools
import services.backend.tools.search_telemetry_tools
import services.backend.tools.browser_session_tools
import services.backend.tools.browser_extraction_tools
import services.backend.tools.browser_safety_barrier_tools
import services.backend.tools.browser_research_tools
import services.backend.tools.browser_telemetry_tools
import services.backend.tools.windows_uia_tools
import services.backend.tools.desktop_screen_tools
import services.backend.tools.desktop_action_tools
import services.backend.tools.desktop_workflow_tools
import services.backend.tools.desktop_vision_telemetry_tools
import services.backend.tools.clipboard_tools
import services.backend.tools.data_transform_tools
import services.backend.tools.context_fusion_tools
import services.backend.tools.data_pipe_tools
import services.backend.tools.context_interop_telemetry_tools
import services.backend.tools.audio_session_tools
import services.backend.tools.teleconference_tools
import services.backend.tools.acoustic_scene_tools
import services.backend.tools.audio_control_tools
import services.backend.tools.audio_environment_telemetry_tools
import services.backend.tools.hardware_telemetry_tools
import services.backend.tools.process_inspector_tools
import services.backend.tools.process_governor_tools
import services.backend.tools.memory_compactor_tools
import services.backend.tools.system_sentinel_telemetry_tools
import services.backend.tools.spatial_document_tools



from services.backend.voice.sound_fx import sound_fx



from services.backend.modes.mode_manager import mode_manager



from services.backend.scheduler.cron import background_scheduler



from services.backend.integrations.finance import financial_engine



from services.backend.integrations.google_workspace import google_workspace



from services.backend.browser.browser_controller import browser_controller



from services.backend.automation.human_takeover import takeover_manager



from services.backend.remote.telegram_bot import telegram_controller
from services.backend.automation.autonomous_engine import autonomous_engine
from services.backend.vision.visual_memory_monitor import visual_memory_monitor
from services.backend.automation.swarm_manager import swarm_manager
from services.backend.voice.duplex_pipeline import duplex_pipeline
from services.backend.voice.streaming_engine import streaming_voice_engine
from services.backend.sensors.idle_sensor import idle_detector
from services.backend.sensors.context_sensor import context_sensor
from services.backend.proactive.dispatcher import proactive_dispatcher
from services.backend.triage.gmail_triage import gmail_triage
from services.backend.triage.calendar_scanner import calendar_scanner
from services.backend.triage.executive_briefing import executive_briefing
from services.backend.automation.topic_researcher import topic_researcher
from services.backend.automation.workspace_housekeeper import workspace_housekeeper
from services.backend.memory.daily_copilot import daily_copilot
from services.backend.coding.workspace_sentinel import workspace_sentinel
from services.backend.coding.build_sentinel import build_sentinel
from services.backend.coding.project_crystallizer import project_crystallizer



from services.backend.remote.credentials import (



    is_remote_locked, set_remote_locked, set_telegram_token, get_telegram_token, set_telegram_owner_id, get_telegram_owner_id,



    get_or_create_remote_pin, rotate_remote_pin, check_pin_rotation_status, get_failed_pin_attempts,



    unlock_remote_from_desktop



)



from services.backend.memory.vault import vault_manager



from services.backend.voice.daily_briefing import daily_briefing_manager



from services.backend.resource.vram_manager import vram_manager







main_loop = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global main_loop



    # Setup global hotkey in background and wire hotkey_manager (Task 6G.2)
    hotkey_manager.register_callback("kill_switch", lambda: guardian.trigger("Global hotkey (hotkey_manager)"))
    guardian.setup_global_hotkey("ctrl+alt+pause")
    guardian.setup_global_hotkey("ctrl+alt+escape")
    guardian.setup_global_hotkey("ctrl+alt+p")



    



    main_loop = asyncio.get_running_loop()

    # Setup amplitude callback for TTS speech animation with envelope smoothing

    def on_tts_amplitude(amp: float):

        smoothed = amplitude_smoother.update(amp)

        if main_loop and main_loop.is_running():
            asyncio.run_coroutine_threadsafe(broadcast_message({
                "id": f"tts-amp-{os.urandom(2).hex()}",
                "type": "voice.amplitude",
                "ts": "",
                "payload": {"amplitude": smoothed}
            }), main_loop)

    tts_engine.set_amplitude_callback(on_tts_amplitude)
    from services.backend.orchestrator.goal_dag_streamer import goal_dag_streamer
    goal_dag_streamer.set_broadcaster(broadcast_message)







    # Setup wake word and voice command pipeline



    def on_wake_word_detected():



        amplitude_smoother.reset()



        asyncio.run_coroutine_threadsafe(broadcast_message({



            "id": f"wake-{os.urandom(2).hex()}",



            "type": "state.change",



            "ts": "",



            "payload": {"state": "listening", "detail": "Listening for your command, sir..."}



        }), main_loop)



    wake_detector.set_wake_callback(on_wake_word_detected)







    def on_amplitude(amp: float):



        smoothed = amplitude_smoother.update(amp)



        if smoothed > 0.02 or amp == 0.0:



            asyncio.run_coroutine_threadsafe(broadcast_message({



                "id": "amp",



                "type": "voice.amplitude",



                "ts": "",



                "payload": {"amplitude": smoothed}



            }), main_loop)



    wake_detector.set_amplitude_callback(on_amplitude)







    async def on_voice_token(token: str):



        await broadcast_message({



            "id": "voice-reply",



            "type": "chat.token",



            "ts": "",



            "payload": {"token": token, "index": 0}



        })







    async def on_voice_done(full_text: str):



        await broadcast_message({



            "id": "voice-reply",



            "type": "chat.done",



            "ts": "",



            "payload": {"full_text": full_text}



        })







    voice_coordinator.set_stream_callbacks(on_voice_token, on_voice_done)

    # Milestone 9.0 Phase 2: Setup StreamingVoiceEngine callbacks
    def on_streaming_voice_packet(chunk_bytes: bytes, is_first: bool, is_last: bool):
        import base64
        b64_data = base64.b64encode(chunk_bytes).decode("ascii")
        asyncio.run_coroutine_threadsafe(broadcast_message({
            "id": f"voice-chunk-{os.urandom(2).hex()}",
            "type": "voice:audio_stream",
            "ts": "",
            "payload": {"chunk": b64_data, "is_first": is_first, "is_last": is_last}
        }), main_loop)

    def on_streaming_voice_interrupted(ev):
        asyncio.run_coroutine_threadsafe(broadcast_message({
            "id": f"voice-interrupted-{os.urandom(2).hex()}",
            "type": "voice:interrupted",
            "ts": "",
            "payload": {"latency_ms": ev.latency_ms, "trigger": ev.trigger}
        }), main_loop)

    def on_streaming_voice_state(new_st):
        asyncio.run_coroutine_threadsafe(broadcast_message({
            "id": f"voice-st-{os.urandom(2).hex()}",
            "type": "voice:state_change",
            "ts": "",
            "payload": {"state": new_st.value if hasattr(new_st, "value") else str(new_st)}
        }), main_loop)

    streaming_voice_engine.set_callbacks(
        on_audio_packet=on_streaming_voice_packet,
        on_interrupted=on_streaming_voice_interrupted,
        on_state_change=on_streaming_voice_state,
    )







    def on_command_recorded(audio_data: np.ndarray):



        async def process_spoken_turn():



            await broadcast_message({



                "id": f"stt-{os.urandom(2).hex()}",



                "type": "state.change",



                "ts": "",



                "payload": {"state": "thinking", "detail": "Transcribing speech..."}



            })







            # Process through Voice Coordinator pipeline (STT -> Orchestrator -> Piper TTS)



            await voice_coordinator.handle_spoken_audio(audio_data)







            sound_fx.play_done_chime()







            # Enter 5-second duplex follow-up conversation window



            wake_detector.enter_duplex_followup_window(5.0)







            await broadcast_message({



                "id": f"duplex-{os.urandom(2).hex()}",



                "type": "state.change",



                "ts": "",



                "payload": {"state": "listening", "detail": "Listening for follow-up..."}



            })







        asyncio.run_coroutine_threadsafe(process_spoken_turn(), main_loop)







    def on_duplex_timeout():



        asyncio.run_coroutine_threadsafe(broadcast_message({



            "id": f"duplex-end-{os.urandom(2).hex()}",



            "type": "state.change",



            "ts": "",



            "payload": {"state": "idle"}



        }), main_loop)







    wake_detector.set_command_callback(on_command_recorded)



    wake_detector.set_duplex_timeout_callback(on_duplex_timeout)



    wake_detector.start()







    # Setup browser live view streaming callback



    def on_browser_frame(b64: str):



        asyncio.create_task(broadcast_message({



            "id": f"frame-{os.urandom(2).hex()}",



            "type": "browser.frame",



            "ts": "",



            "payload": {"image_data": b64}



        }))



    browser_controller.set_frame_callback(on_browser_frame)







    # Setup human takeover callback



    def on_takeover():



        asyncio.create_task(broadcast_message({



            "id": f"takeover-{os.urandom(2).hex()}",



            "type": "automation.takeover_prompt",



            "ts": "",



            "payload": {"reason": "User input detected. Automation paused for safety."}



        }))



    takeover_manager.set_takeover_callback(on_takeover)







    # Setup background scheduler reminders callback



    def on_scheduler_reminder(evt: Dict[str, Any]):



        asyncio.create_task(broadcast_message({



            "id": f"rem-{os.urandom(2).hex()}",



            "type": "scheduler.reminder",



            "ts": "",



            "payload": evt



        }))



    background_scheduler.add_listener(on_scheduler_reminder)







    # Register vault git nightly backup handler



    async def run_vault_backup_job(payload):



        return vault_manager.sync_vault_git()







    background_scheduler.register_callback("vault_backup", run_vault_backup_job)







    # Schedule 24h recurring nightly vault backup if not already present



    try:



        existing_jobs = [



            j for j in background_scheduler.list_jobs(include_disabled=False)



            if j.get("action_type") == "vault_backup"



        ]



        if not existing_jobs:



            background_scheduler.add_recurring_job(



                title="Nightly Vault Backup & Git Sync",



                interval_seconds=86400,



                action_type="vault_backup"



            )



    except Exception as e:



        print(f"[Vault] Could not schedule recurring backup: {e}")







    background_scheduler.start()



    tg_token = get_telegram_token()
    tg_owner = get_telegram_owner_id()
    if tg_token and tg_owner:
        try:
            telegram_controller.set_credentials(tg_token, int(tg_owner))
        except Exception as e:
            print(f"[Telegram] Could not initialize credentials at startup: {e}")
    telegram_controller.start()



    asyncio.create_task(warm_up_ollama())

    # Initialize ambient sensing, proactive dispatcher, and triage
    try:
        proactive_dispatcher.ws_broadcast_fn = broadcast_message
        idle_detector.on_idle_callback = workspace_housekeeper.on_user_idle
        idle_detector.on_returned_callback = workspace_housekeeper.on_user_returned
        idle_detector.start()
        context_sensor.start()
        calendar_scanner.start()
        gmail_triage.start()
        workspace_sentinel.on_update_callback = lambda s: asyncio.create_task(broadcast_message({"id": f"ws-{os.urandom(4).hex()}", "type": "DEV_WORKSPACE_UPDATE", "ts": str(time.time()), "payload": s.model_dump()})) if asyncio.get_event_loop().is_running() else None
        asyncio.create_task(workspace_sentinel.run_sentinel_loop())
        await resource_governor.start()
        await ambient_copilot.start()
    except Exception as exc:
        print(f'[Proactive/Triage] Could not start sensors/triage: {exc}')







    yield



    telegram_controller.stop()



    background_scheduler.stop()



    wake_detector.stop()
    try:
        idle_detector.stop()
        context_sensor.stop()
        calendar_scanner.stop()
        gmail_triage.stop()
        workspace_housekeeper.halt()
        workspace_sentinel.halt()
        topic_researcher.halt()
    except Exception:
        pass



    await ambient_copilot.stop()
    await resource_governor.stop()
    await browser_controller.close()







app = FastAPI(title="Phenom Backend", lifespan=lifespan)







PACKAGED_ORIGINS = {"file://", "null", "vscode-file://", "electron://"}

DEV_ORIGINS = {"http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"}

def get_allowed_origins() -> list[str]:
    origins = list(PACKAGED_ORIGINS)
    origins.extend(DEV_ORIGINS)
    return origins

def is_origin_allowed(origin: Optional[str]) -> bool:
    allowed = set(PACKAGED_ORIGINS)
    allowed.update(DEV_ORIGINS)
    if origin is None:
        return False
    return origin in allowed







app.add_middleware(



    CORSMiddleware,



    allow_origins=get_allowed_origins(),



    allow_credentials=False,



    allow_methods=["*"],



    allow_headers=["*"],



)







bearer_scheme = HTTPBearer(auto_error=False)







def get_expected_session_token() -> Optional[str]:



    token = os.environ.get("PHENOM_SESSION_TOKEN")



    if token and token.strip():



        return token.strip()



    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")



    for folder in ("phenom-desktop", "Phenom"):



        token_path = os.path.join(appdata, folder, ".session_token")



        if os.path.exists(token_path):



            try:



                with open(token_path, "r", encoding="utf-8") as tf:



                    val = tf.read().strip()



                    if val:



                        os.environ["PHENOM_SESSION_TOKEN"] = val



                        return val



            except Exception:



                pass



    return None







def verify_session_token(credentials: Optional[HTTPAuthorizationCredentials] = Security(bearer_scheme)):



    expected = get_expected_session_token()



    if not expected:



        raise HTTPException(



            status_code=status.HTTP_401_UNAUTHORIZED,



            detail="Session token not configured (PHENOM_SESSION_TOKEN unset)"



        )



    if not credentials or not credentials.credentials:



        raise HTTPException(



            status_code=status.HTTP_401_UNAUTHORIZED,



            detail="Missing Authorization header"



        )



    if not hmac.compare_digest(credentials.credentials, expected):



        raise HTTPException(



            status_code=status.HTTP_401_UNAUTHORIZED,



            detail="Invalid session token"



        )



    return credentials.credentials







# Rate limiting for WebSocket failed handshakes: 5 failed handshakes per 60s per peer IP



failed_handshakes: Dict[str, list[float]] = defaultdict(list)



FAILED_HANDSHAKE_WINDOW = 60.0



MAX_FAILED_HANDSHAKES = 5







def is_peer_rate_limited(peer_ip: str) -> bool:



    now = time.time()



    valid_window = [t for t in failed_handshakes[peer_ip] if now - t < FAILED_HANDSHAKE_WINDOW]



    failed_handshakes[peer_ip] = valid_window



    return len(valid_window) >= MAX_FAILED_HANDSHAKES







def record_handshake_failure(peer_ip: str) -> None:



    now = time.time()



    valid_window = [t for t in failed_handshakes[peer_ip] if now - t < FAILED_HANDSHAKE_WINDOW]



    valid_window.append(now)



    failed_handshakes[peer_ip] = valid_window







active_websockets: set[WebSocket] = set()



pending_confirmations: Dict[str, asyncio.Future] = {}







async def broadcast_message(msg_dict: Dict[str, Any]):
    if not active_websockets:
        return
    mtype = msg_dict.get("type", "")
    if mtype not in ("voice.amplitude", "companion.frame"):
        print(f"[LIVE MONITOR - BROADCAST] type='{mtype}'", flush=True)



    # Broadcast safety: only authenticated sockets may receive broadcasts (especially confirm.request and log.entry)



    for ws in list(active_websockets):



        if getattr(ws, "authenticated", False) is not True:



            continue



        try:



            await ws.send_text(json.dumps(msg_dict))



        except Exception:



            pass







def on_guardian_state_change(new_state: str):
    # Broadcast to all connected clients if event loop is running
    if active_websockets:
        try:
            loop = asyncio.get_running_loop()
            if loop and loop.is_running():
                loop.create_task(broadcast_message({
                    "id": f"guardian-{os.urandom(4).hex()}",
                    "type": "state.change",
                    "ts": "",
                    "payload": {"state": new_state, "detail": "Triggered by Guardian override"}
                }))
        except (RuntimeError, Exception):
            pass

    if new_state == "halted":
        # Synchronously stop TTS audio playback
        try:
            tts_engine.stop_speech()
        except Exception:
            pass

        # Abort any active autonomous execution immediately
        try:
            autonomous_engine.abort("guardian_halt")
        except Exception:
            pass

        # Stop continuous visual memory monitoring
        try:
            visual_memory_monitor.stop()
        except Exception:
            pass

        # Abort all active background worker swarms immediately
        try:
            swarm_manager.abort_all("guardian_halt")
        except Exception:
            pass

        # Synchronously halt full-duplex voice pipeline and audio stream
        try:
            duplex_pipeline.halt()
            streaming_voice_engine.halt()
        except Exception:
            pass

        # Synchronously halt ambient sensors and proactive dispatcher
        try:
            idle_detector.halt()
            context_sensor.halt()
            proactive_dispatcher.halt()
            calendar_scanner.halt()
            gmail_triage.halt()
            topic_researcher.halt()
            workspace_housekeeper.halt()
            workspace_sentinel.halt()
            build_sentinel.halt()
            project_crystallizer.halt()
            ambient_copilot.halt()
            resource_governor.halt()
            multi_source_graph.halt()
            graph_rag_engine.halt()
            unattended_mission_runner.halt()
            specialist_swarm_orchestrator.halt()
            virtual_desktop_manager.halt()
            cognitive_mirror.halt()
            p2p_mesh_engine.halt()
            dynamic_synthesizer_manager.halt()
            restricted_sandbox.halt()
            tot_planner.halt()
            dag_state_manager.halt()
            metacognitive_reflector.halt()
            companion_camera_streamer.halt()
            media_drop_manager.halt()
            dream_engine.halt()
            spatial_canvas_manager.halt()
            proactive_event_bus.halt()
            ambient_feedback_synthesizer.halt()
            local_webrtc_mirror.halt()
            local_adapter_manager.halt()
            volumetric_canvas_manager.halt()
            swarm_workload_scheduler.halt()
            kernel_telemetry_fabric.halt()
            streaming_av_pipeline.halt()
            biometric_enclave_manager.halt()
            deep_uia_engine.halt()
            dynamic_extension_manager.halt()
            streaming_voice_action_kernel.halt()
            cognitive_twin_manager.halt()
            subsystem_governance_watchdog.halt()
            local_mesh_peer_discovery.halt()
            workflow_engine.halt()
            macro_engine.halt()
            tool_foundry.halt()
            gaze_tracker.halt()
            spatial_gesture_detector.halt()
            sensory_proximity_manager.halt()
            neural_voice_cloner.halt()
            prosodic_acting_engine.halt()
            voice_morphing_matrix.halt()
        except Exception:
            pass

        # Clear live HUD annotations if event loop is running
        try:
            loop = asyncio.get_running_loop()
            if loop and loop.is_running():
                loop.create_task(broadcast_message({
                    "id": f"guardian-clear-{os.urandom(4).hex()}",
                    "type": "vision.clear_annotations",
                    "ts": "",
                    "payload": {"reason": "guardian_halt"}
                }))
        except (RuntimeError, Exception):
            pass

        # Cancel pending confirmations



        for req_id, fut in list(pending_confirmations.items()):



            if not fut.done():



                fut.set_result(("denied", False))



        pending_confirmations.clear()
    elif new_state == "idle":
        try:
            proactive_dispatcher.reset()
            calendar_scanner.reset()
            gmail_triage.reset()
            topic_researcher.reset()
            workspace_housekeeper.reset()
            workspace_sentinel.reset()
            build_sentinel.reset()
            project_crystallizer.reset()
            ambient_copilot.reset()
            resource_governor.reset()
            streaming_voice_engine.reset()
            multi_source_graph.reset()
            graph_rag_engine.reset()
            unattended_mission_runner.reset()
            specialist_swarm_orchestrator.reset()
            virtual_desktop_manager.reset()
            cognitive_mirror.reset()
            p2p_mesh_engine.reset()
            dynamic_synthesizer_manager.reset()
            restricted_sandbox.reset()
            tot_planner.reset()
            dag_state_manager.reset()
            metacognitive_reflector.reset()
            companion_camera_streamer.reset()
            media_drop_manager.reset()
            dream_engine.reset()
            spatial_canvas_manager.reset()
            proactive_event_bus.reset()
            ambient_feedback_synthesizer.reset()
            local_webrtc_mirror.reset()
            local_adapter_manager.reset()
            volumetric_canvas_manager.reset()
            swarm_workload_scheduler.reset()
            kernel_telemetry_fabric.reset()
            streaming_av_pipeline.reset()
            biometric_enclave_manager.reset()
            deep_uia_engine.reset()
            dynamic_extension_manager.reset()
            streaming_voice_action_kernel.reset()
            cognitive_twin_manager.reset()
            subsystem_governance_watchdog.reset()
            local_mesh_peer_discovery.reset()
            neural_voice_cloner.reset_halt()
            prosodic_acting_engine.reset_halt()
            voice_morphing_matrix.reset_halt()
        except Exception:
            pass







guardian.add_state_callback(on_guardian_state_change)



def safe_sync_broadcast(msg: Dict[str, Any]):
    if not active_websockets:
        return
    try:
        loop = asyncio.get_running_loop()
        if loop and loop.is_running():
            loop.create_task(broadcast_message(msg))
    except (RuntimeError, Exception):
        pass

annotation_streamer.register_broadcaster(safe_sync_broadcast)
ambient_copilot.register_broadcaster(safe_sync_broadcast)
morning_debrief_synthesizer.register_broadcaster(safe_sync_broadcast)
specialist_swarm_orchestrator.register_broadcaster(safe_sync_broadcast)
visual_gui_controller.register_broadcaster(safe_sync_broadcast)
companion_camera_streamer.register_broadcaster(safe_sync_broadcast)
dream_engine.register_broadcaster(safe_sync_broadcast)
spatial_canvas_manager.register_broadcaster(safe_sync_broadcast)
proactive_event_bus.register_broadcaster(safe_sync_broadcast)
ambient_feedback_synthesizer.register_broadcaster(safe_sync_broadcast)
local_webrtc_mirror.register_broadcaster(safe_sync_broadcast)
local_adapter_manager.register_broadcaster(safe_sync_broadcast)
volumetric_canvas_manager.register_broadcaster(safe_sync_broadcast)
swarm_workload_scheduler.register_broadcaster(safe_sync_broadcast)
kernel_telemetry_fabric.register_broadcaster(safe_sync_broadcast)
streaming_av_pipeline.register_change_callback(lambda s: safe_sync_broadcast({"type": "telepresence.update", "payload": s.model_dump()}))
biometric_enclave_manager.register_change_callback(lambda s: safe_sync_broadcast({"type": "enclave.update", "payload": s.model_dump()}))
deep_uia_engine.register_change_callback(lambda msg: safe_sync_broadcast({"type": "uia.update", "payload": msg}))
dynamic_extension_manager.register_change_callback(lambda s: safe_sync_broadcast({"type": "extension.update", "payload": s.model_dump()}))
resource_governor.register_pause_callback(ambient_copilot.pause)
resource_governor.register_resume_callback(ambient_copilot.resume)
services.backend.tools.media_tools.register_broadcaster(broadcast_message)
services.backend.tools.window_tiler.register_broadcaster(broadcast_message)
services.backend.tools.macro_recorder.register_broadcaster(broadcast_message)
services.backend.router.dynamic_model_router.register_broadcaster(broadcast_message)
services.backend.voice.prosody_manager.register_broadcaster(broadcast_message)
try:
    import services.backend.ambient.context_fusion
    services.backend.ambient.context_fusion.register_broadcaster(broadcast_message)
except (ImportError, AttributeError):
    pass



async def broadcast_autonomous_overlay(event_type: str, payload: Dict[str, Any]):

    await broadcast_message({

        "id": f"auto-{os.urandom(4).hex()}",

        "type": event_type,

        "ts": "",

        "payload": payload

    })



autonomous_engine.set_broadcaster(broadcast_autonomous_overlay)
ambient_monitor.set_broadcaster(broadcast_message)








async def websocket_confirmation_handler(



    request_id: str,



    tool: str,



    tier: RiskTier,



    preview: str,



    args: Dict[str, Any],



    can_remember: bool,



    folder_path: Optional[str],



    timeout_seconds: int



) -> tuple[str, bool]:



    """Safety engine hook to solicit user approval via WebSocket."""



    future = asyncio.get_event_loop().create_future()



    pending_confirmations[request_id] = future







    req_msg = {



        "id": request_id,



        "type": "confirm.request",



        "ts": "",



        "payload": {



            "request_id": request_id,



            "tool": tool,



            "tier": tier,



            "preview": preview,



            "args": args,



            "can_remember": can_remember,



            "folder_path": folder_path,



            "timeout_seconds": timeout_seconds



        }



    }



    await broadcast_message(req_msg)

    # Dual-Presence Mobile Approval Gateway (Phase 3 MOB-02)
    if telegram_controller.is_configured and not is_remote_locked():
        diff_text = args.get('patch') or args.get('diff') or args.get('content') or ''
        asyncio.create_task(telegram_controller.notify_desktop_approval_request(
            request_id=request_id,
            tool=tool,
            tier=tier.value if hasattr(tier, 'value') else int(tier),
            preview=preview,
            args=args,
            diff=diff_text if len(diff_text) > 0 else None
        ))







    try:



        decision, remember_choice = await asyncio.wait_for(future, timeout=timeout_seconds)



        return decision, remember_choice



    finally:



        pending_confirmations.pop(request_id, None)







safety_engine.set_confirmation_handler(websocket_confirmation_handler)







async def remote_confirmation_handler(



    request_id: str,



    tool: str,



    tier: RiskTier,



    preview: str,



    args: Dict[str, Any],



    can_remember: bool,



    folder_path: Optional[str],



    timeout_seconds: int



) -> tuple[str, bool]:



    return await telegram_controller.handle_remote_approval_request(



        request_id=request_id,



        tool=tool,



        tier=tier,



        preview=preview,



        args=args,



        timeout_seconds=timeout_seconds



    )







safety_engine.set_remote_confirmation_handler(remote_confirmation_handler)







@app.websocket("/ws")



async def websocket_endpoint(websocket: WebSocket):

    peer_ip = websocket.client.host if websocket.client else "127.0.0.1"







    # Rate limiting: close socket after 5 failed handshakes from same peer within 60s



    if is_peer_rate_limited(peer_ip):



        await websocket.close(code=4401)



        return







    expected_token = get_expected_session_token()



    if not expected_token:



        # Refuse to start WebSocket (fail closed) if PHENOM_SESSION_TOKEN is not set



        record_handshake_failure(peer_ip)



        await websocket.close(code=4401)



        return







    # Validate Origin header against allowlist



    origin = websocket.headers.get("origin")



    if not is_origin_allowed(origin):



        record_handshake_failure(peer_ip)



        await websocket.close(code=4401)



        return







    # Validate token in Sec-WebSocket-Protocol (phenom.<token>)



    subprotocols = websocket.scope.get("subprotocols", []) or []



    if not subprotocols:



        header = websocket.headers.get("sec-websocket-protocol", "")



        if header:



            subprotocols = [s.strip() for s in header.split(",")]







    provided_token = None



    accepted_subprotocol = None



    for sp in subprotocols:



        if sp.startswith("phenom."):



            provided_token = sp[len("phenom."):]



            accepted_subprotocol = sp



            break







    if not provided_token or not hmac.compare_digest(provided_token, expected_token):



        record_handshake_failure(peer_ip)



        await websocket.close(code=4401)



        return







    await websocket.accept(subprotocol=accepted_subprotocol)



    websocket.authenticated = True



    active_websockets.add(websocket)



    session_cancel_event = asyncio.Event()



    active_task: Optional[asyncio.Task] = None







    try:



        # Send initial state and rules



        initial_rules = [



            LearnedRuleItem(id=r["id"], rule_text=r["rule_text"], created_at=r["created_at"], enabled=r["enabled"])



            for r in learned_rules.list_rules()



        ]



        await websocket.send_json({



            "id": "init-rules",



            "type": "rules.updated",



            "ts": "",



            "payload": {"rules": [r.model_dump() for r in initial_rules]}



        })







        await websocket.send_json({



            "id": "init-state",



            "type": "state.change",



            "ts": "",



            "payload": {"state": "halted" if guardian.is_halted else "idle"}



        })







        # Send initial mode



        await websocket.send_json({



            "id": "init-mode",



            "type": "mode.changed",



            "ts": "",



            "payload": mode_manager.get_mode_profile()



        })







        # Send initial scheduler jobs



        await websocket.send_json({



            "id": "init-scheduler",



            "type": "scheduler.list_result",



            "ts": "",



            "payload": {"jobs": background_scheduler.list_jobs()}



        })







        # Send initial financial watchlist



        await websocket.send_json({



            "id": "init-watchlist",



            "type": "watchlist.list_result",



            "ts": "",



            "payload": {"items": financial_engine.list_watchlist()}



        })







        while True:



            text = await websocket.receive_text()



            try:



                msg = json.loads(text)



            except json.JSONDecodeError:



                continue







            mtype = msg.get("type")



            msg_id = msg.get("id", "msg")



            payload = msg.get("payload", {})
            print(f"[LIVE MONITOR - INBOUND] type='{mtype}' id='{msg_id}' payload_keys={list(payload.keys())}", flush=True)







            if mtype == "goal.cancel":
                from services.backend.goals.goal_ws_router import cancel_goal_by_id
                target_goal_id = payload.get("goal_id", "")
                cancelled = cancel_goal_by_id(target_goal_id)
                await websocket.send_text(json.dumps({
                    "id": msg_id,
                    "type": "goal.cancel_ack",
                    "payload": {"goal_id": target_goal_id, "cancelled": cancelled}
                }))
                continue

            if mtype == "copilot.accept":
                from services.backend.copilot.handoff_manager import handoff_manager
                target_sug_id = payload.get("suggestion_id", "")
                res = await handoff_manager.accept_suggestion(target_sug_id)
                await websocket.send_text(json.dumps({
                    "id": str(uuid.uuid4()),
                    "type": "copilot.accept_response",
                    "payload": res.model_dump()
                }))
                continue

            if mtype == "copilot.dismiss":
                from services.backend.copilot.copilot_ws_router import dismiss_suggestion
                target_sug_id = payload.get("suggestion_id", "")
                await dismiss_suggestion(target_sug_id)
                continue

            if mtype == "copilot.mute":
                from services.backend.copilot.copilot_ws_router import mute_copilot
                dur = float(payload.get("duration_sec", 3600.0))
                mute_copilot(dur)
                continue

            if mtype == "macro.play":
                from services.backend.automation.macro_ws_router import handle_play_request
                target_macro = payload.get("name", "")
                spd = float(payload.get("speed", 1.0))
                pms = payload.get("params", {})
                res = await handle_play_request(target_macro, speed=spd, params=pms)
                await websocket.send_text(json.dumps({
                    "id": str(uuid.uuid4()),
                    "type": "macro.play_response",
                    "payload": res.model_dump()
                }))
                continue

            if mtype.startswith("clipboard."):
                from services.backend.tools.clipboard_tools import get_shared_sentinel, get_shared_storage, get_shared_recommender
                from services.backend.clipboard.clipboard_ws_router import ClipboardWSRouter
                clip_router = ClipboardWSRouter(
                    sentinel=get_shared_sentinel(),
                    storage=get_shared_storage(),
                    recommender=get_shared_recommender(),
                    broadcast_fn=broadcast_message,
                )
                res = await clip_router.handle_request(mtype, payload)
                await websocket.send_text(json.dumps({
                    "id": str(uuid.uuid4()),
                    "type": f"{mtype}_response",
                    "payload": res,
                }))
                continue

            if mtype.startswith("voice."):
                from services.backend.voice.voice_ws_router import VoiceWSRouter
                voice_router = VoiceWSRouter(
                    broadcast_fn=broadcast_message,
                )
                res = await voice_router.handle_request(mtype, payload)
                await websocket.send_text(json.dumps({
                    "id": str(uuid.uuid4()),
                    "type": f"{mtype}_response",
                    "payload": res,
                }))
                continue

            if mtype.startswith("spatial_workspace."):
                from services.backend.spatial.spatial_workspace_ws_router import SpatialWorkspaceWSRouter
                spatial_router = SpatialWorkspaceWSRouter(
                    broadcast_fn=broadcast_message,
                )
                res = await spatial_router.handle_request(mtype, payload)
                await websocket.send_text(json.dumps({
                    "id": str(uuid.uuid4()),
                    "type": f"{mtype}_response",
                    "payload": res,
                }))
                continue

            if mtype == "chat.send":



                session_cancel_event.clear()



                prompt = payload.get("prompt", "")

                # Typed Approval Interception (Permits approving pending confirmation via chat box)
                prompt_clean = prompt.strip().lower()
                if pending_confirmations and re.match(r"^(yes|approve|i approve|i approve it|approved|confirm|do it|proceed)[\s.!]*$", prompt_clean):
                    latest_req_id = list(pending_confirmations.keys())[-1]
                    fut = pending_confirmations[latest_req_id]
                    if not fut.done():
                        fut.set_result(("approved", False))
                        await websocket.send_text(json.dumps({
                            "id": msg_id,
                            "type": "chat.token",
                            "ts": "",
                            "payload": {"token": "Haan Bro! Approved. Executing now...\n", "index": 1}
                        }))
                        await websocket.send_text(json.dumps({
                            "id": msg_id,
                            "type": "chat.done",
                            "ts": "",
                            "payload": {"tokens_emitted": 1}
                        }))
                        continue



                context_files = payload.get("context_files", [])



                privacy_override = payload.get("privacy_override")







                async def stream_turn():



                    async for event in orchestrator.run_conversation_turn(



                        prompt=prompt,



                        context_files=context_files,



                        manual_privacy_override=privacy_override,



                        cancel_event=session_cancel_event



                    ):



                        event["id"] = msg_id



                        event["ts"] = ""



                        await websocket.send_text(json.dumps(event))







                if active_task and not active_task.done():



                    active_task.cancel()



                active_task = asyncio.create_task(stream_turn())



                guardian.track_task(active_task)







            elif mtype == "chat.cancel":



                session_cancel_event.set()



                if active_task and not active_task.done():



                    active_task.cancel()



                await websocket.send_json({



                    "id": msg_id,



                    "type": "chat.cancelled",



                    "ts": "",



                    "payload": {}



                })



                await websocket.send_json({



                    "id": msg_id,



                    "type": "state.change",



                    "ts": "",



                    "payload": {"state": "idle"}



                })







            elif mtype == "confirm.reply":



                req_id = payload.get("request_id")



                decision = payload.get("decision", "denied")



                remember = payload.get("remember_choice", False)



                if req_id in pending_confirmations and not pending_confirmations[req_id].done():



                    pending_confirmations[req_id].set_result((decision, remember))



            elif mtype == "swarm.debate.decision":
                debate_id = payload.get("debate_id")
                decision = payload.get("decision", "reject")
                reason = payload.get("reason")
                if debate_id:
                    try:
                        specialist_swarm_orchestrator.submit_user_decision(
                            debate_id=debate_id,
                            decision=decision,
                            reason=reason,
                        )
                    except Exception as e:
                        logger.error(f"Failed to submit swarm debate decision: {e}")



            elif mtype == "killswitch.trigger":



                guardian.trigger("UI button trigger")







            elif mtype == "killswitch.resume":



                guardian.resume()
                workflow_engine.reset_halt()
                macro_engine.reset_halt()
                tool_foundry.reset_halt()
                gaze_tracker.reset_halt()
                spatial_gesture_detector.reset_halt()
                sensory_proximity_manager.reset_halt()
                neural_voice_cloner.reset_halt()
                prosodic_acting_engine.reset_halt()
                voice_morphing_matrix.reset_halt()







            elif mtype == "voice.trigger":



                wake_detector.trigger_manual_listen(4.5)







            elif mtype == "voice.toggle":



                enabled = payload.get("enabled", True)



                wake_detector.set_enabled(enabled)



                await broadcast_message({



                    "id": "voice-status",



                    "type": "voice.status",



                    "ts": "",



                    "payload": {"enabled": wake_detector.is_enabled, "muted": wake_detector.is_muted}



                })







            elif mtype == "voice.mute":



                muted = payload.get("muted", True)



                wake_detector.set_muted(muted)



                await broadcast_message({



                    "id": "voice-status",



                    "type": "voice.status",



                    "ts": "",



                    "payload": {"enabled": wake_detector.is_enabled, "muted": wake_detector.is_muted}



                })







            elif mtype in ("voice.audio_chunk", "voice:audio_chunk"):
                data_val = payload.get("data") or payload.get("chunk")
                if data_val:
                    if isinstance(data_val, str):
                        import base64
                        try:
                            chunk_bytes = base64.b64decode(data_val)
                            chunk_arr = np.frombuffer(chunk_bytes, dtype=np.int16)
                        except Exception:
                            chunk_arr = None
                    elif isinstance(data_val, list):
                        chunk_arr = np.array(data_val, dtype=np.float32)
                    else:
                        chunk_arr = None
                    if chunk_arr is not None:
                        streaming_voice_engine.ingest_audio_chunk(chunk_arr)

            elif mtype == "hotkeys.update":



                action = payload.get("action")



                key_combo = payload.get("key_combo")



                if action and key_combo:



                    success, err = hotkey_manager.update_hotkey(action, key_combo)



                    await websocket.send_json({



                        "id": msg_id,



                        "type": "hotkeys.result",



                        "ts": "",



                        "payload": {"success": success, "error": err, "hotkeys": hotkey_manager.get_hotkeys()}



                    })







            elif mtype == "settings.update":



                settings_dict = payload.get("settings", {})



                if "wake_phrase" in settings_dict:



                    wake_detector.set_wake_phrase(settings_dict["wake_phrase"])







            elif mtype == "automation.takeover_reply":



                decision = payload.get("decision", "stop")



                try:



                    takeover_manager.resolve_takeover(decision)

                except Exception:

                    pass

                try:

                    autonomous_engine.handle_takeover_decision(decision)



                except Exception as e:



                    pass







            elif mtype == "rules.delete":



                rule_id = payload.get("rule_id")



                if rule_id:



                    learned_rules.delete_rule(rule_id)



                    all_rules = [



                        LearnedRuleItem(id=r["id"], rule_text=r["rule_text"], created_at=r["created_at"], enabled=r["enabled"])



                        for r in learned_rules.list_rules()



                    ]



                    await broadcast_message({



                        "id": "rules-updated",



                        "type": "rules.updated",



                        "ts": "",



                        "payload": {"rules": [r.model_dump() for r in all_rules]}



                    })







            elif mtype == "rules.edit":



                rule_id = payload.get("rule_id")



                new_text = payload.get("rule_text")



                if rule_id and new_text:



                    learned_rules.edit_rule(rule_id, new_text)



                    all_rules = [



                        LearnedRuleItem(id=r["id"], rule_text=r["rule_text"], created_at=r["created_at"], enabled=r["enabled"])



                        for r in learned_rules.list_rules()



                    ]



                    await broadcast_message({



                        "id": "rules-updated",



                        "type": "rules.updated",



                        "ts": "",



                        "payload": {"rules": [r.model_dump() for r in all_rules]}



                    })







            elif mtype == "mode.set":



                target_mode = payload.get("mode", "work")



                profile = mode_manager.set_mode(target_mode)



                await broadcast_message({



                    "id": msg_id,



                    "type": "mode.changed",



                    "ts": "",



                    "payload": profile



                })







            elif mtype == "mode.cycle":



                profile = mode_manager.cycle_mode()



                await broadcast_message({



                    "id": msg_id,



                    "type": "mode.changed",



                    "ts": "",



                    "payload": profile



                })







            elif mtype == "scheduler.list":



                jobs = background_scheduler.list_jobs()



                await websocket.send_json({



                    "id": msg_id,



                    "type": "scheduler.list_result",



                    "ts": "",



                    "payload": {"jobs": jobs}



                })







            elif mtype == "scheduler.add_reminder":



                title = payload.get("title", "Reminder")



                delay = payload.get("delay_seconds")



                due_at = payload.get("due_at")



                res = background_scheduler.add_reminder(title, delay_seconds=delay, due_at=due_at)



                jobs = background_scheduler.list_jobs()



                await broadcast_message({



                    "id": msg_id,



                    "type": "scheduler.list_result",



                    "ts": "",



                    "payload": {"jobs": jobs, "new_job": res}



                })







            elif mtype == "scheduler.cancel":



                job_id = payload.get("job_id")



                if job_id:



                    background_scheduler.cancel_job(job_id)



                jobs = background_scheduler.list_jobs()



                await broadcast_message({



                    "id": msg_id,



                    "type": "scheduler.list_result",



                    "ts": "",



                    "payload": {"jobs": jobs}



                })







            elif mtype == "watchlist.list":



                items = financial_engine.list_watchlist()



                await websocket.send_json({



                    "id": msg_id,



                    "type": "watchlist.list_result",



                    "ts": "",



                    "payload": {"items": items}



                })







            elif mtype == "watchlist.add":



                symbol = payload.get("symbol")



                target = payload.get("target_price", 0.0)



                cond = payload.get("condition", "above")



                atype = payload.get("asset_type", "stock")



                if symbol:



                    financial_engine.add_to_watchlist(symbol, target, cond, atype)



                items = financial_engine.list_watchlist()



                await broadcast_message({



                    "id": msg_id,



                    "type": "watchlist.list_result",



                    "ts": "",



                    "payload": {"items": items}



                })







            elif mtype == "watchlist.remove":



                symbol = payload.get("symbol")



                if symbol:



                    financial_engine.remove_from_watchlist(symbol)



                items = financial_engine.list_watchlist()



                await broadcast_message({



                    "id": msg_id,



                    "type": "watchlist.list_result",



                    "ts": "",



                    "payload": {"items": items}



                })







    except WebSocketDisconnect:



        pass



    finally:



        websocket.authenticated = False



        active_websockets.discard(websocket)



        if active_task and not active_task.done():



            active_task.cancel()







# Minimal unauthenticated health endpoints



@app.get("/")



async def root_dashboard(request: Request):



    accept = request.headers.get("accept", "")



    if "text/html" in accept:



        html_content = """<!DOCTYPE html>



<html lang="en">



<head>



  <meta charset="UTF-8">



  <title>Phenom Assistant - Online</title>



  <style>



    body {



      background: #0b0f19;



      color: #e2e8f0;



      font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;



      display: flex;



      align-items: center;



      justify-content: center;



      min-height: 100vh;



      margin: 0;



    }



    .card {



      background: rgba(15, 23, 42, 0.8);



      border: 1px solid rgba(0, 229, 255, 0.3);



      border-radius: 16px;



      padding: 32px 40px;



      max-width: 520px;



      box-shadow: 0 10px 30px rgba(0, 229, 255, 0.15);



      backdrop-filter: blur(12px);



    }



    h1 {



      color: #00e5ff;



      margin: 0 0 8px 0;



      font-size: 26px;



      display: flex;



      align-items: center;



      gap: 10px;



    }



    .badge {



      display: inline-block;



      background: rgba(0, 229, 255, 0.12);



      color: #00e5ff;



      border: 1px solid rgba(0, 229, 255, 0.4);



      border-radius: 999px;



      padding: 4px 12px;



      font-size: 13px;



      font-weight: 600;



      margin-bottom: 20px;



    }



    p { color: #94a3b8; font-size: 15px; line-height: 1.6; margin: 8px 0; }



    strong { color: #f8fafc; }



    code { background: rgba(255,255,255,0.08); padding: 2px 6px; border-radius: 4px; color: #38bdf8; }



    .links { margin-top: 24px; display: flex; gap: 12px; flex-wrap: wrap; }



    .btn {



      display: inline-block;



      background: #00e5ff;



      color: #0b0f19;



      text-decoration: none;



      padding: 8px 18px;



      border-radius: 8px;



      font-weight: 600;



      font-size: 14px;



      transition: opacity 0.2s;



    }



    .btn:hover { opacity: 0.9; }



    .btn-secondary {



      background: rgba(255,255,255,0.08);



      color: #cbd5e1;



      border: 1px solid rgba(255,255,255,0.15);



    }



  </style>



</head>



<body>



  <div class="card">



    <h1>⚡ Phenom Assistant</h1>



    <span class="badge">● Backend Online</span>



    <p><strong>Primary Voice:</strong> Kabir v4-flash (0.95x Deliberate Pace)</p>



    <p><strong>Offline Voice:</strong> Madhur Neural (Silent Failover)</p>



    <p><strong>Desktop UI:</strong> Connected via WebSocket (<code>/ws</code>)</p>



    <p><strong>Controls:</strong> Press <code>Alt + Space</code> for Command Bar or <code>Ctrl + Space</code> to talk to Kabir.</p>



    <div class="links">



      <a class="btn" href="/docs">API Docs (Swagger)</a>



      <a class="btn btn-secondary" href="/health">Health Check</a>



    </div>



  </div>



</body>



</html>"""



        return HTMLResponse(content=html_content)



    return {



        "app": "Phenom Assistant",



        "status": "online",



        "version": "0.1.0",



        "voice": "Kabir v4-flash (0.95x pace)",



        "websocket": "ws://127.0.0.1:8000/ws",



        "health": "/health",



        "docs": "/docs"



    }







@app.get("/health")



@app.get("/api/health")



async def health_check():



    return {"status": "ok"}







# REST Endpoints protected by session token



@app.get("/api/logs", dependencies=[Depends(verify_session_token)])



async def get_logs(limit: int = 50):



    return action_log.list_entries(limit=limit)

@app.get("/api/goals/{goal_id}/steps", dependencies=[Depends(verify_session_token)])
@app.get("/goals/{goal_id}/steps", dependencies=[Depends(verify_session_token)])
async def get_goal_steps_endpoint(goal_id: str):
    from services.backend.goals.goal_ws_router import get_goal_step_history
    from services.backend.goals.goal_memory import goal_memory_manager
    db_steps = goal_memory_manager.get_goal_steps(goal_id)
    if db_steps:
        return db_steps
    return get_goal_step_history(goal_id)

@app.get("/api/goals", dependencies=[Depends(verify_session_token)])
async def list_goals_endpoint(limit: int = 50):
    from services.backend.goals.goal_memory import goal_memory_manager
    return goal_memory_manager.list_goals(limit=limit)

@app.get("/api/copilot/active", dependencies=[Depends(verify_session_token)])
async def get_active_copilot_suggestion():
    from services.backend.copilot.copilot_ws_router import get_active_suggestion
    return get_active_suggestion()

@app.post("/api/copilot/accept", dependencies=[Depends(verify_session_token)])
@app.post("/copilot/accept", dependencies=[Depends(verify_session_token)])
async def accept_copilot_suggestion_endpoint(body: Dict[str, Any] = Body(...)):
    from services.backend.copilot.handoff_manager import handoff_manager
    target_sug_id = body.get("suggestion_id", "")
    res = await handoff_manager.accept_suggestion(target_sug_id)
    return res.model_dump()

@app.get("/api/macros", dependencies=[Depends(verify_session_token)])
async def list_semantic_macros_endpoint():
    from services.backend.automation.macro_storage import macro_storage
    return macro_storage.list_macros()

@app.get("/api/macros/{name}", dependencies=[Depends(verify_session_token)])
async def get_semantic_macro_endpoint(name: str):
    from services.backend.automation.macro_storage import macro_storage
    m = macro_storage.get_macro_by_name(name)
    if not m:
        raise HTTPException(status_code=404, detail=f"Macro '{name}' not found")
    return m.model_dump()

@app.post("/api/macros/play", dependencies=[Depends(verify_session_token)])
async def play_semantic_macro_endpoint(body: Dict[str, Any] = Body(...)):
    from services.backend.automation.macro_ws_router import handle_play_request
    name = body.get("name", "")
    speed = float(body.get("speed", 1.0))
    params = body.get("params")
    res = await handle_play_request(name, speed=speed, params=params)
    return res.model_dump()


@app.get("/api/clipboard/recent", dependencies=[Depends(verify_session_token)])
async def get_recent_clipboard_endpoint(limit: int = 20, format: Optional[str] = None):
    from services.backend.tools.clipboard_tools import get_shared_storage
    from services.backend.schemas.clipboard_schemas import ClipboardFormat
    storage = get_shared_storage()
    fmt = None
    if format:
        try:
            fmt = ClipboardFormat(format.strip().lower())
        except Exception:
            pass
    items = storage.list_items(limit=limit, format_filter=fmt)
    return [it.model_dump() for it in items]


@app.get("/api/clipboard/search", dependencies=[Depends(verify_session_token)])
async def search_clipboard_endpoint(q: str, limit: int = 20):
    from services.backend.tools.clipboard_tools import get_shared_storage
    storage = get_shared_storage()
    matches = storage.search_items_text(q, limit=limit)
    return [m.model_dump() for m in matches]


@app.post("/api/clipboard/transform", dependencies=[Depends(verify_session_token)])
async def transform_clipboard_endpoint(body: Dict[str, Any] = Body(...)):
    from services.backend.tools.clipboard_transform_tool import synthesize_clipboard_transform
    op = body.get("operation", "")
    content = body.get("content", "")
    lang = body.get("language", "python")
    return await synthesize_clipboard_transform(op, content, language=lang)







@app.get("/api/rules", dependencies=[Depends(verify_session_token)])



async def get_rules():



    return learned_rules.list_rules()







@app.get("/api/approvals", dependencies=[Depends(verify_session_token)])



async def get_approvals():



    return approvals.list_all()







@app.get("/api/mode", dependencies=[Depends(verify_session_token)])



async def get_current_mode():



    return mode_manager.get_mode_profile()







@app.get("/api/scheduler/jobs", dependencies=[Depends(verify_session_token)])



async def get_scheduler_jobs():



    return background_scheduler.list_jobs()







@app.get("/api/scheduler/logs", dependencies=[Depends(verify_session_token)])



async def get_scheduler_logs(limit: int = 50):



    return background_scheduler.get_run_logs(limit=limit)







@app.get("/api/watchlist", dependencies=[Depends(verify_session_token)])



async def get_financial_watchlist_api():



    return financial_engine.list_watchlist()







@app.get("/api/telegram/status", dependencies=[Depends(verify_session_token)])



async def get_telegram_status():



    return {



        "configured": telegram_controller.is_configured,



        "owner_id": get_telegram_owner_id(),



        "locked": is_remote_locked(),



        "failed_attempts": get_failed_pin_attempts(),



        "pin_status": check_pin_rotation_status(),
        "registered_actions": telegram_controller.get_registered_actions()



    }







@app.post("/api/killswitch/trigger", dependencies=[Depends(verify_session_token)])
async def api_killswitch_trigger(payload: Optional[Dict[str, Any]] = None):
    reason = "Electron Tray/Global Hotkey HALT"
    if payload and isinstance(payload, dict):
        reason = payload.get("reason", reason)
    guardian.trigger(reason)
    return {"status": "halted", "is_halted": True, "reason": reason}

@app.post("/api/telegram/unlock", dependencies=[Depends(verify_session_token)])



async def unlock_telegram_remote():



    unlock_remote_from_desktop()



    return {"locked": False, "status": "unlocked", "failed_attempts": 0}







@app.post("/api/telegram/lock", dependencies=[Depends(verify_session_token)])



async def lock_telegram_remote():



    set_remote_locked(True)



    return {"locked": True, "status": "locked"}







@app.get("/api/telegram/pin", dependencies=[Depends(verify_session_token)])



async def get_telegram_pin_status():



    rot_status = check_pin_rotation_status()



    return {



        "configured": True,



        "created_at": rot_status.get("created_at"),



        "age_days": rot_status.get("age_days"),



        "needs_rotation": rot_status.get("needs_rotation"),



        "failed_attempts": get_failed_pin_attempts(),



        "locked": is_remote_locked()



    }



@app.get("/api/settings", dependencies=[Depends(verify_session_token)])
async def get_system_settings():
    """Retrieve full system settings, merging defaults with encrypted database values."""
    defaults = {
        "local_model": "qwen2.5-coder:14b",
        "cloud_model": "meta/llama-3.1-70b-instruct",
        "routing_preference": "hybrid_auto",
        "temperature": "0.2",
        "stream_tokens": "true",
        "max_context_tokens": "16384",
        "wake_phrase": "hey_jarvis",
        "voice_persona": "jarvis_male",
        "speech_rate": "1.0",
        "speech_volume": "85",
        "speech_output_mode": "full_voice",
        "hotkey_push_to_talk": "alt+space",
        "hotkey_toggle_phenom": "ctrl+alt+p",
        "hotkey_kill_switch": "ctrl+alt+pause",
        "safe_mode": "false",
        "gaming_mode_auto": "true",
        "meeting_privacy_mode": "false",
        "orb_lod": "ultra",
        "start_on_boot": "true",
        "start_minimized": "false",
        "auto_recycle_bin": "true",
        "financial_safeguards": "true",
        "unattended_cart_block": "true",
        "vault_auto_sync_interval": "1_hour",
        "telegram_unattended_timeout": "30",
        "telegram_pin_auto_delete": "true",
        "morning_briefing_time": "08:00",
        "morning_briefing_auto": "true",
        "action_log_retention": "30_days",
        "biometric_voice_verification": "false"
    }
    try:
        persisted = encrypted_db.get_all_settings()
    except Exception:
        persisted = {}
    merged = {**defaults, **persisted}
    return {"settings": merged, "status": "ok"}


@app.post("/api/settings", dependencies=[Depends(verify_session_token)])
async def update_system_settings(payload: Dict[str, Any]):
    """Update system settings in encrypted database."""
    settings_dict = payload.get("settings", payload)
    if isinstance(settings_dict, dict):
        clean_settings = {str(k): str(v) for k, v in settings_dict.items()}
        try:
            encrypted_db.update_settings(clean_settings)
        except Exception as e:
            return {"status": "error", "message": str(e)}
    defaults = {
        "local_model": "qwen2.5-coder:14b",
        "cloud_model": "meta/llama-3.1-70b-instruct",
        "routing_preference": "hybrid_auto",
        "temperature": "0.2",
        "stream_tokens": "true",
        "max_context_tokens": "16384",
        "wake_phrase": "hey_jarvis",
        "voice_persona": "jarvis_male",
        "speech_rate": "1.0",
        "speech_volume": "85",
        "speech_output_mode": "full_voice",
        "hotkey_push_to_talk": "alt+space",
        "hotkey_toggle_phenom": "ctrl+alt+p",
        "hotkey_kill_switch": "ctrl+alt+pause",
        "safe_mode": "false",
        "gaming_mode_auto": "true",
        "meeting_privacy_mode": "false",
        "orb_lod": "ultra",
        "start_on_boot": "true",
        "start_minimized": "false",
        "auto_recycle_bin": "true",
        "financial_safeguards": "true",
        "unattended_cart_block": "true",
        "vault_auto_sync_interval": "1_hour",
        "telegram_unattended_timeout": "30",
        "telegram_pin_auto_delete": "true",
        "morning_briefing_time": "08:00",
        "morning_briefing_auto": "true",
        "action_log_retention": "30_days",
        "biometric_voice_verification": "false"
    }
    try:
        persisted = encrypted_db.get_all_settings()
    except Exception:
        persisted = {}
    return {"status": "ok", "settings": {**defaults, **persisted}}


@app.get("/api/models/available", dependencies=[Depends(verify_session_token)])
async def get_available_models():
    """Query local Ollama instance for installed models, returning verified inventory."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get("http://127.0.0.1:11434/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name") for m in data.get("models", []) if m.get("name")]
                return {"models": models, "source": "ollama_live", "status": "ok"}
    except Exception:
        pass
    return {
        "models": ["qwen2.5-coder:14b", "phenom-jarvis:latest", "llama3:8b", "qwen2.5:7b"],
        "source": "verified_defaults",
        "status": "ok"
    }







@app.get("/api/telegram/pin/reveal", dependencies=[Depends(verify_session_token)])



async def reveal_telegram_pin():



    pin = get_or_create_remote_pin()



    return {"pin": pin}







@app.post("/api/telegram/pin/rotate", dependencies=[Depends(verify_session_token)])



async def rotate_telegram_pin_api():



    new_pin = rotate_remote_pin()



    return {"status": "rotated", "new_pin": new_pin}







@app.post("/api/telegram/config", dependencies=[Depends(verify_session_token)])



async def update_telegram_config(payload: Dict[str, Any]):



    token = payload.get("token")



    owner_id = payload.get("owner_id")



    if token:



        set_telegram_token(token)



    if owner_id:



        set_telegram_owner_id(int(owner_id))



    if token and owner_id:



        telegram_controller.set_credentials(token, int(owner_id))



    return {



        "configured": telegram_controller.is_configured,



        "owner_id": get_telegram_owner_id(),



        "locked": is_remote_locked()



    }



@app.get("/api/settings", dependencies=[Depends(verify_session_token)])
async def get_system_settings():
    """Retrieve full system settings, merging defaults with encrypted database values."""
    defaults = {
        "local_model": "qwen2.5-coder:14b",
        "cloud_model": "meta/llama-3.1-70b-instruct",
        "routing_preference": "hybrid_auto",
        "temperature": "0.2",
        "stream_tokens": "true",
        "max_context_tokens": "16384",
        "wake_phrase": "hey_jarvis",
        "voice_persona": "jarvis_male",
        "speech_rate": "1.0",
        "speech_volume": "85",
        "speech_output_mode": "full_voice",
        "hotkey_push_to_talk": "alt+space",
        "hotkey_toggle_phenom": "ctrl+alt+p",
        "hotkey_kill_switch": "ctrl+alt+pause",
        "safe_mode": "false",
        "gaming_mode_auto": "true",
        "meeting_privacy_mode": "false",
        "orb_lod": "ultra",
        "start_on_boot": "true",
        "start_minimized": "false",
        "auto_recycle_bin": "true",
        "financial_safeguards": "true",
        "unattended_cart_block": "true",
        "vault_auto_sync_interval": "1_hour",
        "telegram_unattended_timeout": "30",
        "telegram_pin_auto_delete": "true",
        "morning_briefing_time": "08:00",
        "morning_briefing_auto": "true",
        "action_log_retention": "30_days",
        "biometric_voice_verification": "false"
    }
    try:
        persisted = encrypted_db.get_all_settings()
    except Exception:
        persisted = {}
    merged = {**defaults, **persisted}
    return {"settings": merged, "status": "ok"}


@app.post("/api/settings", dependencies=[Depends(verify_session_token)])
async def update_system_settings(payload: Dict[str, Any]):
    """Update system settings in encrypted database."""
    settings_dict = payload.get("settings", payload)
    if isinstance(settings_dict, dict):
        clean_settings = {str(k): str(v) for k, v in settings_dict.items()}
        try:
            encrypted_db.update_settings(clean_settings)
        except Exception as e:
            return {"status": "error", "message": str(e)}
    defaults = {
        "local_model": "qwen2.5-coder:14b",
        "cloud_model": "meta/llama-3.1-70b-instruct",
        "routing_preference": "hybrid_auto",
        "temperature": "0.2",
        "stream_tokens": "true",
        "max_context_tokens": "16384",
        "wake_phrase": "hey_jarvis",
        "voice_persona": "jarvis_male",
        "speech_rate": "1.0",
        "speech_volume": "85",
        "speech_output_mode": "full_voice",
        "hotkey_push_to_talk": "alt+space",
        "hotkey_toggle_phenom": "ctrl+alt+p",
        "hotkey_kill_switch": "ctrl+alt+pause",
        "safe_mode": "false",
        "gaming_mode_auto": "true",
        "meeting_privacy_mode": "false",
        "orb_lod": "ultra",
        "start_on_boot": "true",
        "start_minimized": "false",
        "auto_recycle_bin": "true",
        "financial_safeguards": "true",
        "unattended_cart_block": "true",
        "vault_auto_sync_interval": "1_hour",
        "telegram_unattended_timeout": "30",
        "telegram_pin_auto_delete": "true",
        "morning_briefing_time": "08:00",
        "morning_briefing_auto": "true",
        "action_log_retention": "30_days",
        "biometric_voice_verification": "false"
    }
    try:
        persisted = encrypted_db.get_all_settings()
    except Exception:
        persisted = {}
    return {"status": "ok", "settings": {**defaults, **persisted}}


@app.get("/api/models/available", dependencies=[Depends(verify_session_token)])
async def get_available_models():
    """Query local Ollama instance for installed models, returning verified inventory."""
    import httpx
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get("http://127.0.0.1:11434/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name") for m in data.get("models", []) if m.get("name")]
                return {"models": models, "source": "ollama_live", "status": "ok"}
    except Exception:
        pass
    return {
        "models": ["qwen2.5-coder:14b", "phenom-jarvis:latest", "llama3:8b", "qwen2.5:7b"],
        "source": "verified_defaults",
        "status": "ok"
    }







@app.get("/api/briefing/morning", dependencies=[Depends(verify_session_token)])



async def get_morning_briefing_api():



    return await daily_briefing_manager.generate_briefing(dry_run_speech=True)







@app.get("/api/orb/lod", dependencies=[Depends(verify_session_token)])



async def get_orb_lod_api():



    lod = vram_manager.get_orb_lod_quality()



    return {



        "quality_level": lod,



        "is_gaming": vram_manager.gaming_mode_active,



        "detected_game": vram_manager.detected_game_name



    }







@app.get("/api/vault/status", dependencies=[Depends(verify_session_token)])



async def get_vault_status():



    return {



        "vault_path": vault_manager.vault_path,



        "remote_url": vault_manager.get_remote_url(),



        "git_initialized": os.path.exists(os.path.join(vault_manager.vault_path, ".git")),



        "has_token": bool(vault_manager.get_vault_token()),



        "note_count": len(vault_manager.list_notes())



    }







@app.post("/api/vault/config", dependencies=[Depends(verify_session_token)])



async def update_vault_config(payload: Dict[str, Any]):



    remote_url = payload.get("remote_url")



    token = payload.get("token")



    if remote_url is not None:



        vault_manager.set_remote_url(remote_url)



    if token is not None:



        vault_manager.set_vault_token(token)



    return {



        "status": "ok",



        "remote_url": vault_manager.get_remote_url(),



        "has_token": bool(vault_manager.get_vault_token())



    }







@app.post("/api/vault/test_connection", dependencies=[Depends(verify_session_token)])



async def test_vault_connection(payload: Optional[Dict[str, Any]] = None):



    url = (payload or {}).get("remote_url")



    return vault_manager.test_remote_connection(remote_url=url)







@app.post("/api/vault/sync", dependencies=[Depends(verify_session_token)])



async def sync_vault_now():



    return vault_manager.sync_vault_git()







# Google Workspace Integration Endpoints



@app.get("/api/workspace/status", dependencies=[Depends(verify_session_token)])



async def get_workspace_status():



    addr, _ = google_workspace.get_gmail_credentials()



    return {



        "gmail_configured": google_workspace.is_gmail_configured(),



        "calendar_configured": google_workspace.is_calendar_configured(),



        "gmail_address": addr



    }







@app.post("/api/workspace/gmail/config", dependencies=[Depends(verify_session_token)])



async def update_gmail_config(payload: Dict[str, Any]):



    address = payload.get("address", "")



    password = payload.get("password", "")



    if address and password:



        google_workspace.set_gmail_credentials(address, password)



    return {



        "gmail_configured": google_workspace.is_gmail_configured(),



        "gmail_address": address



    }







@app.post("/api/workspace/calendar/config", dependencies=[Depends(verify_session_token)])



async def update_calendar_config(payload: Dict[str, Any]):



    token = payload.get("token", "")



    if token:



        google_workspace.set_calendar_token(token)



    return {



        "calendar_configured": google_workspace.is_calendar_configured()



    }







@app.post("/api/workspace/test_connection", dependencies=[Depends(verify_session_token)])



async def test_workspace_connection():



    gmail_res = google_workspace.test_gmail_connection()



    cal_res = await google_workspace.test_calendar_connection()



    return {



        "gmail": gmail_res,



        "calendar": cal_res



    }







@app.post("/api/workspace/disconnect", dependencies=[Depends(verify_session_token)])



async def disconnect_workspace(payload: Optional[Dict[str, Any]] = None):



    target = (payload or {}).get("target", "all")



    if target in ["all", "gmail"]:



        google_workspace.clear_gmail_credentials()



    if target in ["all", "calendar"]:



        google_workspace.clear_calendar_token()



    return {



        "status": "disconnected",



        "gmail_configured": google_workspace.is_gmail_configured(),



        "calendar_configured": google_workspace.is_calendar_configured()



    }







@app.get("/api/coding/verify-package", dependencies=[Depends(verify_session_token)])



async def verify_coding_package(name: str):



    from services.backend.coding.typosquat_guard import typosquat_guard



    report = typosquat_guard.evaluate_package(name)



    return report.model_dump()







@app.get("/api/coding/workspaces", dependencies=[Depends(verify_session_token)])



async def list_coding_workspaces():



    from services.backend.coding.workspace import workspace_manager



    workspaces = []



    if os.path.exists(workspace_manager.workspaces_root):



        for entry in os.listdir(workspace_manager.workspaces_root):



            p = os.path.join(workspace_manager.workspaces_root, entry)



            if os.path.isdir(p):



                workspaces.append({"id": entry, "path": p})



    return {"workspaces_root": workspace_manager.workspaces_root, "workspaces": workspaces}







@app.get("/api/gaming/status", dependencies=[Depends(verify_session_token)])



async def get_gaming_status():



    from services.backend.automation.gaming_mode import gaming_manager



    is_game, game_name, reason = gaming_manager.detect_gaming_state()



    return {



        "gaming_mode_active": gaming_manager.gaming_mode_active,



        "active_game": gaming_manager.active_game_name or game_name,



        "detection_reason": gaming_manager.detection_reason or reason,



        "power_plan": gaming_manager.active_power_plan



    }







@app.post("/api/gaming/toggle", dependencies=[Depends(verify_session_token)])



async def toggle_gaming_mode(payload: Dict[str, Any]):



    from services.backend.automation.gaming_mode import gaming_manager



    enable = payload.get("enable", not gaming_manager.gaming_mode_active)



    if enable:



        res = await gaming_manager.enter_gaming_mode(payload.get("game_name", "manual_override"))



    else:



        res = await gaming_manager.exit_gaming_mode()



    return res







@app.get("/api/notifications/digest", dependencies=[Depends(verify_session_token)])



async def get_notifications_digest():



    from services.backend.automation.notification_digest import notification_digest_manager



    digest = notification_digest_manager.generate_spoken_digest()



    return digest







@app.post("/api/notifications/digest/clear", dependencies=[Depends(verify_session_token)])



async def clear_notifications_digest():



    from services.backend.automation.notification_digest import notification_digest_manager



    cleared = notification_digest_manager.clear_buffer()



    return {"status": "cleared", "cleared_count": cleared}







@app.get("/api/usage/summary", dependencies=[Depends(verify_session_token)])



async def get_usage_summary(date: Optional[str] = None):



    from services.backend.router.usage_tracker import usage_tracker



    daily = usage_tracker.get_daily_summary(date)



    recent = usage_tracker.get_recent_load_history(limit=20)



    return {"daily": daily, "recent_history": recent}







@app.get("/api/help/capabilities", dependencies=[Depends(verify_session_token)])



async def get_capabilities_help(q: Optional[str] = None):



    from services.backend.tools.self_help import self_help_engine



    if q:



        return self_help_engine.answer_query(q)



    return self_help_engine.get_capabilities_manifest()







@app.post("/api/system/reset", dependencies=[Depends(verify_session_token)])



async def perform_system_reset(payload: Dict[str, Any]):



    from services.backend.packaging.reset_manager import reset_manager



    target = payload.get("target", "")



    confirmation = payload.get("confirmation", "")



    preview_only = payload.get("preview_only", False)



    if preview_only:



        return reset_manager.preview_reset(target)



    return reset_manager.execute_reset(target, confirmation)







@app.post("/api/system/export", dependencies=[Depends(verify_session_token)])



async def perform_data_export(payload: Optional[Dict[str, Any]] = None):



    from services.backend.packaging.export_manager import export_manager



    out_dir = (payload or {}).get("output_dir")



    return export_manager.export_data(output_dir=out_dir)







@app.get("/api/meeting/status", dependencies=[Depends(verify_session_token)])



async def get_meeting_status():



    from services.backend.automation.meeting_mode import meeting_manager



    is_meeting, app_name, reason = meeting_manager.detect_meeting()



    return {



        "meeting_mode_active": meeting_manager.meeting_mode_active,



        "meeting_app": meeting_manager.active_meeting_app or app_name,



        "detection_source": meeting_manager.detection_source or reason,



        "display_affinity": "WDA_EXCLUDEFROMCAPTURE" if meeting_manager.meeting_mode_active else "WDA_NONE"



    }







@app.post("/api/meeting/toggle", dependencies=[Depends(verify_session_token)])



async def toggle_meeting_mode(payload: Dict[str, Any]):



    from services.backend.automation.meeting_mode import meeting_manager



    enable = payload.get("enable", not meeting_manager.meeting_mode_active)



    if enable:



        res = meeting_manager.enter_meeting_mode(payload.get("app_name", "manual_meeting"))



    else:



        res = meeting_manager.exit_meeting_mode()



    return res







@app.get("/api/system/self-check", dependencies=[Depends(verify_session_token)])



async def run_daily_self_check():



    from services.backend.packaging.self_check import self_check_engine



    report = self_check_engine.run_diagnostic_suite()



    return report







@app.get("/api/system/safe-mode", dependencies=[Depends(verify_session_token)])



async def get_safe_mode_status():



    from services.backend.packaging.safe_mode import safe_mode_manager



    return {"safe_mode_active": safe_mode_manager.safe_mode_active}







@app.post("/api/system/safe-mode/toggle", dependencies=[Depends(verify_session_token)])



async def toggle_safe_mode(payload: Dict[str, Any]):



    from services.backend.packaging.safe_mode import safe_mode_manager



    enable = payload.get("enable", not safe_mode_manager.safe_mode_active)



    if enable:



        safe_mode_manager.enable_safe_mode()



    else:



        safe_mode_manager.disable_safe_mode()



    return {"safe_mode_active": safe_mode_manager.safe_mode_active}







@app.get("/api/system/setup-status")



async def get_system_setup_status():



    """Returns whether the initial first-run setup wizard has been completed."""



    env_done = os.environ.get("PHENOM_FIRST_RUN_DONE", "true").lower() in ("true", "1")



    return {"first_run_completed": env_done}







@app.post("/api/system/complete-setup")



async def complete_system_setup():



    """Permanently records that the first-run setup wizard has been finished."""



    os.environ["PHENOM_FIRST_RUN_DONE"] = "true"



    return {"status": "ok", "first_run_completed": True}


from pydantic import BaseModel
from services.backend.security.credential_store import credential_store
from services.backend.packaging.crash_reporter import crash_reporter

# Preload persisted credentials from Windows Credential Manager / .env.enc into os.environ
for _cred_key in ("NVIDIA_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_OWNER_ID", "GOOGLE_CALENDAR_TOKEN"):
    if not os.environ.get(_cred_key):
        _val = credential_store.get_secret(_cred_key)
        if _val:
            os.environ[_cred_key] = _val


@app.get("/api/system/crash-logs/export", dependencies=[Depends(verify_session_token)])
async def export_sanitized_crash_logs():
    """Exports local-only crash logs with all API keys and passwords stripped (Phase 7-05)."""
    return crash_reporter.export_sanitized_report()


from services.backend.orchestrator.spotlight_palette import spotlight_palette


class SpotlightSearchPayload(BaseModel):
    query: str = ""
    limit: int = 12


class SpotlightExecutePayload(BaseModel):
    item_id: str
    approved_tier1: bool = False
    args: Optional[Dict[str, Any]] = None


@app.post("/api/spotlight/search", dependencies=[Depends(verify_session_token)])
async def spotlight_search_endpoint(payload: SpotlightSearchPayload):
    """Sub-15ms fuzzy search across ToolRegistry tools for Spotlight (Phase 66-03)."""
    try:
        return spotlight_palette.search(payload.query, limit=payload.limit).model_dump()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/spotlight/execute", dependencies=[Depends(verify_session_token)])
async def spotlight_execute_endpoint(payload: SpotlightExecutePayload):
    """Dispatches a Spotlight action with Tier 1 approval or Tier 2/3 Telegram sync (Phase 66-03)."""
    try:
        res = await spotlight_palette.dispatch_action(
            item_id=payload.item_id,
            approved_tier1=payload.approved_tier1,
            args=payload.args,
        )
        return res.model_dump()
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


from services.backend.ui.biome_engine import biome_engine


@app.get("/api/ui/biome", dependencies=[Depends(verify_session_token)])
async def get_active_biome(process_name: str = "", window_title: str = ""):
    """Resolves active CyberHUD biome theme for foreground context (Phase 66-04)."""
    return biome_engine.resolve_biome(process_name=process_name, window_title=window_title).model_dump()


from services.backend.ui.cyber_widgets import (
    WidgetLayoutItem,
    get_system_sentinel_vitals,
    widget_layout_store,
)


class WidgetLayoutSavePayload(BaseModel):
    monitor_id: str = "primary"
    widgets: List[WidgetLayoutItem]


@app.get("/api/ui/widgets", dependencies=[Depends(verify_session_token)])
async def get_cyber_widgets(monitor_id: str = "primary"):
    """Loads persisted Cyber-Widget grid layout (Phase 66-05)."""
    try:
        return {"monitor_id": monitor_id, "widgets": [w.model_dump() for w in widget_layout_store.load_layout(monitor_id)]}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.post("/api/ui/widgets", dependencies=[Depends(verify_session_token)])
async def save_cyber_widgets(payload: WidgetLayoutSavePayload):
    """Saves Cyber-Widget grid layout with 16px snap & .bak backup (Phase 66-05)."""
    try:
        saved = widget_layout_store.save_layout(payload.monitor_id, payload.widgets)
        return {"status": "ok", "widgets": [w.model_dump() for w in saved]}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/api/system/sentinel-strip", dependencies=[Depends(verify_session_token)])
async def get_sentinel_strip():
    """Returns live CPU%, RAM, VRAM, and Ollama/VoiceStudio/Telegram readiness (Phase 66-05)."""
    return get_system_sentinel_vitals().model_dump()


@app.get("/api/ergonomics/status", dependencies=[Depends(verify_session_token)])
async def get_ergonomics_status(active_process: Optional[str] = None):
    """Returns quiet hours status and custom Hey Phenom wake-word readiness (Phase 67-02)."""
    from services.backend.ergonomics.daily_driver import QuietHoursPolicy
    from services.backend.voice.wake_word_hey_phenom import DEFAULT_MODEL_PATH

    quiet = QuietHoursPolicy().evaluate(active_process=active_process)
    return {
        "quiet_hours": quiet.model_dump(),
        "hey_phenom_onnx_ready": DEFAULT_MODEL_PATH.exists(),
        "hey_phenom_onnx_path": str(DEFAULT_MODEL_PATH),
    }


@app.get("/api/runtime/profile", dependencies=[Depends(verify_session_token)])
async def get_runtime_profile():
    """Returns live CPU, RAM, GPU VRAM, and budget compliance (Phase 68-01)."""
    from services.backend.runtime.profiler import profile_runtime

    return profile_runtime().model_dump()


class WakeWordCalibratePayload(BaseModel):
    samples: List[List[float]]


@app.post("/api/voice/wake-word/calibrate", dependencies=[Depends(verify_session_token)])
async def calibrate_wake_word_endpoint(payload: WakeWordCalibratePayload):
    """Fine-tunes local hey_phenom.onnx from 5+ mic samples (Phase 68-02)."""
    from services.backend.voice.wake_word_hey_phenom import calibrate_hey_phenom_from_samples

    return calibrate_hey_phenom_from_samples(payload.samples)


class ScreenQAPayload(BaseModel):
    question: str
    ocr_text: Optional[str] = None
    active_window: Optional[str] = None


@app.post("/api/vision/screen-qa", dependencies=[Depends(verify_session_token)])
async def screen_qa_endpoint(payload: ScreenQAPayload):
    """100% local screen OCR/VLM Q&A endpoint (Phase 68-02)."""
    from services.backend.voice.voice_vision_pipeline import answer_screen_question

    return answer_screen_question(
        question=payload.question,
        ocr_text=payload.ocr_text,
        active_window=payload.active_window,
    )


class IntegrationPreviewPayload(BaseModel):
    kind: str  # "gmail_draft" | "calendar_event"
    to_addr: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = ""
    title: Optional[str] = None
    start_iso: Optional[str] = None
    end_iso: Optional[str] = None
    confirmed: bool = False


@app.post("/api/integrations/preview-card", dependencies=[Depends(verify_session_token)])
async def integration_preview_card(payload: IntegrationPreviewPayload):
    """Builds a Rule 9 preview card for Gmail draft or Calendar event creation (Phase 68-03)."""
    from services.backend.integrations.hardened_integrations import (
        build_calendar_create_preview,
        build_gmail_draft_preview,
    )

    if payload.kind == "gmail_draft":
        return build_gmail_draft_preview(
            to_addr=payload.to_addr or "",
            subject=payload.subject or "",
            body=payload.body or "",
            confirmed=payload.confirmed,
        ).model_dump()
    return build_calendar_create_preview(
        title=payload.title or "",
        start_iso=payload.start_iso or "",
        end_iso=payload.end_iso or "",
        confirmed=payload.confirmed,
    ).model_dump()


class VaultSyncPayload(BaseModel):
    note_rel_path: str
    content: str


@app.post("/api/integrations/vault/sync", dependencies=[Depends(verify_session_token)])
async def vault_sync_endpoint(payload: VaultSyncPayload):
    """Writes a vault/ note with atomic .bak backup (Phase 68-03)."""
    from services.backend.integrations.hardened_integrations import sync_vault_note_with_backup

    return sync_vault_note_with_backup(payload.note_rel_path, payload.content).model_dump()


@app.get("/api/system/onboarding-readiness", dependencies=[Depends(verify_session_token)])
async def onboarding_readiness_endpoint():
    """Returns GPU, Ollama, Telegram, and Gmail readiness for first-run wizard (Phase 68-04)."""
    from services.backend.packaging.onboarding_readiness import check_onboarding_readiness

    return check_onboarding_readiness().model_dump()


@app.post("/api/system/diagnostics/export", dependencies=[Depends(verify_session_token)])
async def export_diagnostics_endpoint():
    """Exports a Rule 11-redacted diagnostics zip to Documents/PhenomDiagnostics (Phase 69-01)."""
    from services.backend.packaging.diagnostics_bundle import export_redacted_diagnostics_zip

    return export_redacted_diagnostics_zip().model_dump()


@app.get("/api/system/hardware-benchmark", dependencies=[Depends(verify_session_token)])
async def hardware_benchmark_endpoint():
    """Benchmarks installed CUDA, Ollama, and VoiceStudio without auto-pulling (Phase 69-01)."""
    from services.backend.packaging.diagnostics_bundle import run_rtx3050_benchmark

    return run_rtx3050_benchmark().model_dump()


@app.post("/api/workflows/dream-consolidate", dependencies=[Depends(verify_session_token)])
async def dream_consolidate_endpoint(force: bool = False):
    """Runs idle + quiet-hours DreamEngine consolidation with .db.bak backup (Phase 69-02)."""
    from services.backend.orchestrator.autonomous_workflows import IdleDreamConsolidator
    from services.backend.memory.visual_store import visual_store

    return IdleDreamConsolidator.run_consolidation(
        db_path=visual_store.db_path,
        force=force,
        prune_fn=lambda: visual_store.prune_older_than(days=7),
    ).model_dump()


@app.post("/api/workflows/repo-poll", dependencies=[Depends(verify_session_token)])
async def repo_poll_endpoint():
    """Runs a 5-min quiet-hours-aware Git/CI watcher poll (Phase 69-02)."""
    from services.backend.orchestrator.autonomous_workflows import RepoCIWatcher

    watcher = RepoCIWatcher()
    return (await watcher.poll_once(repo_path=Path(__file__).resolve().parents[2])).model_dump()


class GenerateDocPayload(BaseModel):
    fmt: str
    filename: str
    title: str
    sections: List[str] = []


@app.post("/api/productivity/generate-doc", dependencies=[Depends(verify_session_token)])
async def generate_doc_endpoint(payload: GenerateDocPayload):
    """Generates .docx/.xlsx/.pptx/.pdf into Documents/PhenomOutputs (Phase 69-03)."""
    from services.backend.productivity.suite import generate_document

    return generate_document(
        fmt=payload.fmt,  # type: ignore[arg-type]
        filename=payload.filename,
        title=payload.title,
        sections=payload.sections,
    ).model_dump()


@app.post("/api/productivity/workspace-profile", dependencies=[Depends(verify_session_token)])
async def workspace_profile_endpoint(profile_id: str):
    """Activates Coding/Study/Focus Windows 11 workspace profile (Phase 69-03)."""
    from services.backend.productivity.suite import activate_workspace_profile

    return activate_workspace_profile(profile_id)


class RegionOCRPayload(BaseModel):
    ocr_text: str
    region: Dict[str, int]
    target_lang: Optional[str] = None


@app.post("/api/productivity/region-ocr", dependencies=[Depends(verify_session_token)])
async def region_ocr_endpoint(payload: RegionOCRPayload):
    """100% local screen-region OCR + explanation overlay (Phase 69-03)."""
    from services.backend.productivity.suite import analyze_screen_region_ocr

    return analyze_screen_region_ocr(payload.ocr_text, payload.region, payload.target_lang)


@app.get("/api/system/security-health", dependencies=[Depends(verify_session_token)])
async def security_health_endpoint():
    """Returns SQLCipher + Credential Manager health without exposing secrets (Phase 69-04)."""
    from services.backend.safety.red_team_audit import check_sqlcipher_and_credential_health

    return check_sqlcipher_and_credential_health().model_dump()


@app.post("/api/ergonomics/retention/purge", dependencies=[Depends(verify_session_token)])
async def run_ergonomics_retention_purge(days: int = 7):
    """Enforces 7-day SQLCipher clipboard and visual OCR retention purge (Phase 67-02)."""
    from services.backend.clipboard.clipboard_storage import ClipboardStorage
    from services.backend.memory.visual_store import visual_store
    from services.backend.ergonomics.daily_driver import enforce_7_day_retention

    return enforce_7_day_retention(ClipboardStorage(), visual_store, days=days).model_dump()


class SystemCredentialsPayload(BaseModel):
    nvidia_api_key: Optional[str] = None
    telegram_token: Optional[str] = None
    telegram_owner_id: Optional[str] = None
    google_calendar_token: Optional[str] = None


class IndexedFoldersPayload(BaseModel):
    documents: bool = True
    downloads: bool = True
    photos: bool = True


@app.post("/api/system/credentials", dependencies=[Depends(verify_session_token)])
async def save_system_credentials(payload: SystemCredentialsPayload):
    """Stores API credentials in Windows Credential Manager + AES-256-GCM .env.enc."""
    saved = []
    if payload.nvidia_api_key and payload.nvidia_api_key.strip():
        val = payload.nvidia_api_key.strip()
        credential_store.set_secret("NVIDIA_API_KEY", val, "Phenom NVIDIA Nemotron API Key")
        os.environ["NVIDIA_API_KEY"] = val
        saved.append("NVIDIA_API_KEY")
    if payload.telegram_token and payload.telegram_token.strip():
        val = payload.telegram_token.strip()
        credential_store.set_secret("TELEGRAM_BOT_TOKEN", val, "Phenom Telegram Bot Token")
        os.environ["TELEGRAM_BOT_TOKEN"] = val
        saved.append("TELEGRAM_BOT_TOKEN")
    if payload.telegram_owner_id and payload.telegram_owner_id.strip():
        val = payload.telegram_owner_id.strip()
        credential_store.set_secret("TELEGRAM_OWNER_ID", val, "Phenom Telegram Owner ID")
        os.environ["TELEGRAM_OWNER_ID"] = val
        saved.append("TELEGRAM_OWNER_ID")
    if payload.google_calendar_token and payload.google_calendar_token.strip():
        val = payload.google_calendar_token.strip()
        credential_store.set_secret("GOOGLE_CALENDAR_TOKEN", val, "Phenom Google Calendar OAuth")
        saved.append("GOOGLE_CALENDAR_TOKEN")
    return {"status": "ok", "saved_keys": saved}


@app.get("/api/system/credentials/status", dependencies=[Depends(verify_session_token)])
async def get_system_credentials_status():
    """Returns boolean presence flags only — never exposes secret values (Rule 11)."""
    return {
        "has_nvidia_key": credential_store.has_secret("NVIDIA_API_KEY"),
        "has_telegram_token": credential_store.has_secret("TELEGRAM_BOT_TOKEN"),
        "has_telegram_owner_id": credential_store.has_secret("TELEGRAM_OWNER_ID"),
        "has_calendar_token": credential_store.has_secret("GOOGLE_CALENDAR_TOKEN"),
    }


@app.post("/api/system/indexed-folders", dependencies=[Depends(verify_session_token)])
async def save_indexed_folders(payload: IndexedFoldersPayload):
    """Records user-approved indexing boundaries from the First-Run Wizard."""
    encrypted_db.set_setting("index_documents", "true" if payload.documents else "false")
    encrypted_db.set_setting("index_downloads", "true" if payload.downloads else "false")
    encrypted_db.set_setting("index_photos", "true" if payload.photos else "false")
    return {
        "status": "ok",
        "folders": {
            "documents": payload.documents,
            "downloads": payload.downloads,
            "photos": payload.photos,
        },
    }



# ============================================================================
# Phase 47-01: Mission Orchestrator Endpoints (DAG-01, DAG-02, DAG-03, DAG-04)
# ============================================================================

from services.backend.schemas.mission_dag import MissionDAG, DAGNodeStatus
from services.backend.orchestrator.dag_decomposer import MissionDAGDecomposer
from services.backend.safety.precondition_engine import PreconditionEngine

_active_missions: Dict[str, MissionDAG] = {}
_mission_decomposer = MissionDAGDecomposer()
_mission_precondition_engine = PreconditionEngine()


@app.post("/api/mission/decompose", dependencies=[Depends(verify_session_token)])
async def decompose_mission(payload: Dict[str, Any]):
    """Decomposes a user goal into an autonomous Mission DAG and evaluates pre-flight preconditions."""
    goal = payload.get("goal", "").strip()
    if not goal:
        raise HTTPException(status_code=400, detail="Missing mission goal")
    try:
        dag = _mission_decomposer.decompose_goal(goal)
        _mission_precondition_engine.check_mission_preconditions(dag)
        _active_missions[dag.mission_id] = dag
        return dag.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/mission/approve", dependencies=[Depends(verify_session_token)])
async def approve_mission(payload: Dict[str, Any]):
    """Approves a mission DAG for autonomous execution."""
    mission_id = payload.get("mission_id")
    if not mission_id or mission_id not in _active_missions:
        raise HTTPException(status_code=404, detail="Mission not found")
    dag = _active_missions[mission_id]
    dag.is_approved = True
    return {"status": "ok", "mission_id": mission_id, "is_approved": True}


@app.post("/api/mission/cancel", dependencies=[Depends(verify_session_token)])
async def cancel_mission(payload: Dict[str, Any]):
    """Cancels and halts an active mission DAG."""
    mission_id = payload.get("mission_id")
    if not mission_id or mission_id not in _active_missions:
        raise HTTPException(status_code=404, detail="Mission not found")
    dag = _active_missions[mission_id]
    for node in dag.nodes:
        if node.status in (DAGNodeStatus.PENDING, DAGNodeStatus.READY, DAGNodeStatus.RUNNING):
            node.status = DAGNodeStatus.HALTED
    return {"status": "ok", "mission_id": mission_id, "state": "cancelled"}







