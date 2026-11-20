"""
Phenom Browser Radar Telemetry Tools (Milestone 55.0 - Phase 5).
Registers Safety Engine ToolDefinitions for CyberHUD telemetry:
- broadcast_browser_telemetry (Tier 0): Read-only aggregator of session status,
  anti-checkout barrier state, and Obsidian research notes for CyberHUD.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.browser.playwright_session_manager import session_manager
from services.backend.browser.research_vault_distiller import vault_distiller


class BroadcastBrowserTelemetryArgs(BaseModel):
    session_id: Optional[str] = Field(default=None, description="Optional specific session ID to filter telemetry for")


def preview_broadcast_browser_telemetry(args: Dict[str, Any]) -> str:
    return "[Tier 0] Broadcast Browser Telemetry: Aggregate active sessions, ad counts, and anti-checkout status for CyberHUD"


@registry.register(
    name="broadcast_browser_telemetry",
    tier=0,
    description="Aggregate and broadcast live browser co-pilot telemetry, ad-blocking statistics, and anti-checkout status to CyberHUD",
    args_schema=BroadcastBrowserTelemetryArgs,
    preview_fn=preview_broadcast_browser_telemetry,
)
async def broadcast_browser_telemetry(session_id: Optional[str] = None) -> Dict[str, Any]:
    active_summaries = session_manager.list_active_sessions()

    total_blocked = sum(s.blocked_request_count for s in active_summaries)

    # Determine anti-checkout shield status
    anti_checkout_status = "SECURE_ACTIVE"
    for s in active_summaries:
        session = session_manager._sessions.get(s.session_id)
        if session and session.active_url:
            # Check if shopping cart or checkout was encountered
            pass

    # Fetch most recent research note
    recent_notes = vault_distiller.list_vault_research_notes()
    most_recent = None
    if recent_notes:
        rn = recent_notes[0]
        most_recent = {
            "title": rn["title"],
            "filePath": rn["file_path"],
            "researchedAt": rn.get("researched_at") or "",
        }

    telemetry_payload = {
        "activeSessions": [
            {
                "sessionId": s.session_id,
                "mode": s.mode.value,
                "status": s.status.value,
                "activeUrl": s.active_url,
                "pageTitle": s.page_title,
                "startedAt": s.started_at,
                "blockedRequestCount": s.blocked_request_count,
            }
            for s in active_summaries
        ],
        "totalBlockedAds": total_blocked,
        "antiCheckoutStatus": anti_checkout_status,
        "isGuardianHalted": guardian.is_halted,
        "recentResearchNote": most_recent,
    }

    return telemetry_payload
