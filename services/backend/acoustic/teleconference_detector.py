"""
Teleconference & Active Call Detector (Milestone 58.0 - Phase 2).
Performs real-time, non-invasive detection of active teleconference communication sessions:
- Microsoft Teams (Desktop & Work)
- Zoom Meetings & Webinars
- Discord Voice Channels & Calls
- Slack Huddles
- Cisco Webex Meetings
- Browser-based calls (Google Meet)
Determines CallState (IDLE, IN_CALL, MUTED_IN_CALL) and interruption safety in sub-100ms.
"""

import re
import time
from typing import Optional, Dict, Any, List
import win32gui
import psutil

from services.backend.schemas.audio_environment import (
    CallState,
    TeleconferenceStatus,
)
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log
from services.backend.vision.windows_uia_resolver import WindowsUIAResolver


# Signatures for meeting applications
TELECONFERENCE_PROCESS_MAP = {
    "teams.exe": "Microsoft Teams",
    "ms-teams.exe": "Microsoft Teams",
    "zoom.exe": "Zoom",
    "discord.exe": "Discord",
    "slack.exe": "Slack",
    "ciscocollabhost.exe": "Cisco Webex",
    "webex.exe": "Cisco Webex",
}

# Meeting window title patterns
MEETING_TITLE_PATTERNS = [
    (r"(?i)\bmeet\.google\.com\b", "Google Meet"),
    (r"(?i)\bmeet\s*-\s*[a-z0-9\-]+", "Google Meet"),
    (r"(?i)\bzoom\s+meeting\b", "Zoom"),
    (r"(?i)\bzoom\s+webinar\b", "Zoom"),
    (r"(?i)\bteams\s+meeting\b", "Microsoft Teams"),
    (r"(?i)\bmeeting\s*\|\s*microsoft\s+teams\b", "Microsoft Teams"),
    (r"(?i)\bcall\s+with\b", "Teleconference"),
    (r"(?i)\bhuddle\b", "Slack Huddle"),
    (r"(?i)\bvoice\s+connected\b", "Discord Voice"),
    (r"(?i)\brtc\s+connecting\b", "Discord Voice"),
    (r"(?i)\bwebex\s+meeting\b", "Cisco Webex"),
]

# Mute indicators
MUTE_INDICATORS = [
    r"(?i)\[muted\]",
    r"(?i)\(muted\)",
    r"(?i)\bmicrophone\s+muted\b",
    r"(?i)\bmic\s+muted\b",
    r"(?i)\byou're\s+muted\b",
]


class TeleconferenceDetector:
    """Detects active voice/video calls across desktop and browser applications."""

    _simulated_status: Optional[TeleconferenceStatus] = None

    @classmethod
    def detect_active_call(cls) -> TeleconferenceStatus:
        """
        Scan desktop windows and communication processes to identify active teleconference sessions.
        Returns TeleconferenceStatus in sub-100ms.
        """
        if guardian.is_halted:
            raise RuntimeError("Operation halted by Guardian Kill Switch")

        t0 = time.perf_counter()

        # Check simulated test state first
        if cls._simulated_status is not None:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return cls._simulated_status

        open_windows = WindowsUIAResolver.list_open_windows(include_hidden=True)
        detected_app = None
        detected_title = None
        is_muted = False
        is_in_call = False

        for win in open_windows:
            title = win.title.strip()
            proc = win.process_name.lower().strip()

            if not title:
                continue

            # Check known meeting title patterns
            for pat, app_name in MEETING_TITLE_PATTERNS:
                if re.search(pat, title):
                    is_in_call = True
                    detected_app = app_name
                    detected_title = title
                    break

            if is_in_call:
                # Check for mute indicators
                for mute_pat in MUTE_INDICATORS:
                    if re.search(mute_pat, title):
                        is_muted = True
                        break
                break

            # Check known communication processes with non-idle window titles
            if proc in TELECONFERENCE_PROCESS_MAP:
                clean_proc_name = TELECONFERENCE_PROCESS_MAP[proc]
                # Discord with voice connected or specific channel
                if proc == "discord.exe" and any(k in title.lower() for k in ["voice", "rtc", "#"]):
                    is_in_call = True
                    detected_app = "Discord"
                    detected_title = title
                    break
                # Zoom meeting window
                elif proc == "zoom.exe" and ("meeting" in title.lower() or "zoom" in title.lower() and len(title) > 6):
                    is_in_call = True
                    detected_app = "Zoom"
                    detected_title = title
                    break
                # Teams call/meeting
                elif "teams" in proc and any(k in title.lower() for k in ["meeting", "call", "|"]):
                    is_in_call = True
                    detected_app = "Microsoft Teams"
                    detected_title = title
                    break

        call_state = CallState.IDLE
        interruption_safe = True

        if is_in_call:
            call_state = CallState.MUTED_IN_CALL if is_muted else CallState.IN_CALL
            # Assistant should NOT interrupt during an active call (protect operator privacy)
            interruption_safe = False

        status = TeleconferenceStatus(
            is_in_call=is_in_call,
            call_state=call_state,
            app_name=detected_app,
            meeting_title=detected_title,
            mic_active=is_in_call and not is_muted,
            duration_seconds=0.0,
            interruption_safe=interruption_safe,
        )

        duration_ms = (time.perf_counter() - t0) * 1000.0
        try:
            action_log.log_action(
                tool="detect_teleconference_activity",
                tier=0,
                arguments_redacted={"is_in_call": is_in_call, "state": call_state.value, "duration_ms": round(duration_ms, 2)},
                result_status="success",
            )
        except Exception:
            pass

        return status

    @classmethod
    def set_test_meeting(
        cls,
        is_in_call: bool,
        call_state: CallState,
        app_name: Optional[str] = None,
        meeting_title: Optional[str] = None,
        mic_active: bool = False,
    ) -> None:
        """Inject synthetic meeting state for deterministic unit testing."""
        cls._simulated_status = TeleconferenceStatus(
            is_in_call=is_in_call,
            call_state=call_state,
            app_name=app_name,
            meeting_title=meeting_title,
            mic_active=mic_active,
            duration_seconds=120.0,
            interruption_safe=(call_state == CallState.IDLE),
        )

    @classmethod
    def clear_test_meeting(cls) -> None:
        """Reset synthetic test state."""
        cls._simulated_status = None
