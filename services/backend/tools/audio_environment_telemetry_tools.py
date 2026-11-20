"""
Phenom Audio Environment Telemetry Tools (Milestone 58.0 - Phase 5).
Registers Safety Engine ToolDefinition for broadcasting real-time acoustic environment telemetry:
- broadcast_audio_environment_telemetry (Tier 0): Aggregates teleconference status, acoustic scene, endpoints, and ducking state for CyberHUD.
"""

from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.acoustic.teleconference_detector import TeleconferenceDetector
from services.backend.acoustic.acoustic_scene_classifier import AcousticSceneClassifier
from services.backend.acoustic.audio_session_resolver import AudioSessionResolver
from services.backend.acoustic.dynamic_audio_ducker import DynamicAudioDucker


class BroadcastAudioEnvironmentTelemetryArgs(BaseModel):
    pass


def preview_broadcast_audio_environment_telemetry(args: Dict[str, Any]) -> str:
    return "[Tier 0] Broadcast Audio Environment Telemetry: Update CyberHUD with acoustic scene and call telemetry"


@registry.register(
    name="broadcast_audio_environment_telemetry",
    tier=0,
    description="Aggregate teleconference state, classified acoustic scene, audio endpoints, and ducking status for CyberHUD",
    args_schema=BroadcastAudioEnvironmentTelemetryArgs,
    preview_fn=preview_broadcast_audio_environment_telemetry,
)
async def broadcast_audio_environment_telemetry() -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    # 1. Teleconference status
    tele_res = TeleconferenceDetector.detect_active_call()

    # 2. Acoustic scene classification
    scene_snap = AcousticSceneClassifier.classify_ambient_environment()

    # 3. Audio hardware endpoints
    endpoints_res = AudioSessionResolver.enumerate_endpoints()

    # 4. Active application audio sessions
    sessions_res = AudioSessionResolver.enumerate_sessions()

    # 5. Dynamic ducking state
    is_ducked = DynamicAudioDucker.is_ducked()
    curr_attenuation = DynamicAudioDucker.current_attenuation()

    telemetry_payload = {
        "teleconference": {
            "isInCall": tele_res.is_in_call,
            "callState": tele_res.call_state.value,
            "appName": tele_res.app_name,
            "meetingTitle": tele_res.meeting_title,
            "micActive": tele_res.mic_active,
            "interruptionSafe": tele_res.interruption_safe,
        },
        "acousticScene": {
            "scene": scene_snap.scene.value,
            "interruptionRiskScore": scene_snap.interruption_risk_score,
            "rmsEnergy": scene_snap.rms_energy,
            "zeroCrossingRate": scene_snap.zero_crossing_rate,
            "spectralCentroidHz": scene_snap.spectral_centroid_hz,
        },
        "endpoints": {
            "defaultOutputName": endpoints_res.default_output.name if endpoints_res.default_output else None,
            "defaultInputName": endpoints_res.default_input.name if endpoints_res.default_input else None,
            "totalDevices": endpoints_res.total_devices,
        },
        "duckingState": {
            "isDucked": is_ducked,
            "currentAttenuation": curr_attenuation,
        },
        "activeSessions": [
            {
                "sessionId": s.session_id,
                "processName": s.process_name,
                "displayName": s.display_name,
                "volumeLevel": s.volume_level,
                "isMuted": s.is_muted,
                "isActive": s.is_active,
            }
            for s in sessions_res.sessions
        ],
        "isGuardianHalted": guardian.is_halted,
    }

    return {
        "status": "success",
        "telemetry": telemetry_payload,
    }
