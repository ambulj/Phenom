"""
Phenom Browser Session Tools (Milestone 55.0 - Phase 1).
Registers Safety Engine ToolDefinitions for sovereign Playwright session lifecycle:
- launch_browser_session (Tier 1): Launch isolated headless/headful browser session.
- navigate_browser_session (Tier 1): Navigate active session to URL.
- close_browser_session (Tier 1): Close session and shred ephemeral data directory.
- inspect_browser_session_state (Tier 0): Read-only session telemetry and metrics.
"""

from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field

from services.backend.safety.registry import registry
from services.backend.safety.guardian import guardian
from services.backend.schemas.browser_copilot import (
    BrowserLaunchMode,
    BrowserConfig,
    BrowserSessionSummary,
    NavigationResult,
)
from services.backend.browser.playwright_session_manager import session_manager


# ---------------- 1. LAUNCH BROWSER SESSION ----------------

class LaunchBrowserSessionArgs(BaseModel):
    mode: str = Field(default="HEADLESS", description="Launch mode: 'HEADLESS' or 'HEADFUL'")
    viewport_width: int = Field(default=1280, ge=640, le=3840, description="Viewport width")
    viewport_height: int = Field(default=800, ge=480, le=2160, description="Viewport height")
    block_ads: bool = Field(default=True, description="Block known ad and tracking networks")
    block_heavy_media: bool = Field(default=False, description="Block audio/video media streams")


def preview_launch_browser_session(args: Dict[str, Any]) -> str:
    mode = args.get("mode", "HEADLESS")
    ads = "with ad-blocking" if args.get("block_ads", True) else "without ad-blocking"
    return f"[Tier 1] Launch Browser Session: Start isolated Chromium instance ({mode}, {ads})"


@registry.register(
    name="launch_browser_session",
    tier=1,
    description="Launch an isolated Playwright Chromium browser session with ephemeral storage and ad/tracker blocking",
    args_schema=LaunchBrowserSessionArgs,
    preview_fn=preview_launch_browser_session,
)
async def launch_browser_session(
    mode: str = "HEADLESS",
    viewport_width: int = 1280,
    viewport_height: int = 800,
    block_ads: bool = True,
    block_heavy_media: bool = False,
) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    launch_mode = BrowserLaunchMode.HEADFUL if mode.upper() == "HEADFUL" else BrowserLaunchMode.HEADLESS
    config = BrowserConfig(
        mode=launch_mode,
        viewport_width=viewport_width,
        viewport_height=viewport_height,
        block_ads_and_trackers=block_ads,
        block_heavy_media=block_heavy_media,
    )
    summary = await session_manager.launch_session(config)
    return summary.model_dump()


# ---------------- 2. NAVIGATE BROWSER SESSION ----------------

class NavigateBrowserSessionArgs(BaseModel):
    session_id: str = Field(description="ID of the active browser session")
    url: str = Field(description="Destination URL to load")


def preview_navigate_browser_session(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    url = args.get("url", "unknown")
    return f"[Tier 1] Navigate Browser: Navigate session '{session_id}' to '{url}'"


@registry.register(
    name="navigate_browser_session",
    tier=1,
    description="Navigate an active browser session to the target URL and retrieve page title, status, and telemetry",
    args_schema=NavigateBrowserSessionArgs,
    preview_fn=preview_navigate_browser_session,
)
async def navigate_browser_session(session_id: str, url: str) -> Dict[str, Any]:
    if guardian.is_halted:
        raise RuntimeError("Operation halted by Guardian Kill Switch")

    result = await session_manager.navigate(session_id=session_id, url=url)
    return result.model_dump()


# ---------------- 3. CLOSE BROWSER SESSION ----------------

class CloseBrowserSessionArgs(BaseModel):
    session_id: str = Field(description="ID of the browser session to terminate")


def preview_close_browser_session(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id", "unknown")
    return f"[Tier 1] Close Browser Session: Terminate session '{session_id}' and shred ephemeral storage"


@registry.register(
    name="close_browser_session",
    tier=1,
    description="Close an active browser session, terminate underlying processes, and shred ephemeral temp storage",
    args_schema=CloseBrowserSessionArgs,
    preview_fn=preview_close_browser_session,
)
async def close_browser_session(session_id: str) -> Dict[str, Any]:
    closed = await session_manager.close_session(session_id=session_id)
    return {"session_id": session_id, "closed": closed}


# ---------------- 4. INSPECT BROWSER SESSION STATE ----------------

class InspectBrowserSessionStateArgs(BaseModel):
    session_id: Optional[str] = Field(default=None, description="Optional specific session ID to inspect")


def preview_inspect_browser_session_state(args: Dict[str, Any]) -> str:
    session_id = args.get("session_id")
    if session_id:
        return f"[Tier 0] Inspect Browser Session: Check telemetry for session '{session_id}'"
    return "[Tier 0] Inspect Browser Sessions: List all active browser sessions"


@registry.register(
    name="inspect_browser_session_state",
    tier=0,
    description="Inspect active Playwright browser sessions, open URLs, and ad-blocking telemetry (read-only)",
    args_schema=InspectBrowserSessionStateArgs,
    preview_fn=preview_inspect_browser_session_state,
)
async def inspect_browser_session_state(session_id: Optional[str] = None) -> Dict[str, Any]:
    if session_id:
        summary = session_manager.get_session_summary(session_id)
        return {
            "session": summary.model_dump() if summary else None,
            "found": summary is not None,
        }
    active_sessions = session_manager.list_active_sessions()
    return {
        "active_count": len(active_sessions),
        "sessions": [s.model_dump() for s in active_sessions],
    }
